"""Motor de animación 2D (Pillow + ffmpeg): formato 'problema -> solución' sobre un celular dibujado."""
import math, re, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
GREEN, RED, WHITE = (74, 222, 128), (239, 68, 68), (255, 255, 255)
GRAY, YELLOW, BLUE = (148, 156, 180), (250, 204, 21), (96, 165, 250)
CYAN, MAGENTA = (34, 211, 238), (244, 114, 182)
DARK = (20, 24, 38)
PH = (270, 520, 810, 1440)
SC = (300, 590, 780, 1370)
_fonts, _bg = {}, None


def font(sz, bold=True):
    k = (sz, bold)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(FB if bold else FR, sz)
    return _fonts[k]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    return 1 - (1 - clamp(x)) ** 3


def easeback(x):
    x = clamp(x)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def background():
    global _bg
    if _bg is None:
        im = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(im)
        for y in range(H):
            d.line((0, y, W, y), fill=mix((11, 15, 30), (26, 33, 58), y / H))
        _bg = im
    return _bg.copy()


def paste(base, layer, x, y, alpha=1.0):
    if alpha <= 0:
        return
    a = layer.getchannel("A")
    if alpha < 1:
        a = a.point(lambda v: int(v * alpha))
    base.paste(layer.convert("RGB"), (int(x), int(y)), a)


def wrap(text, f, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if f.getlength(t) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def tokens(text):
    out, inside = [], False
    for w in text.split():
        if w.startswith("*"):
            inside = True
        ends = w.rstrip(".,;:!?)»”").endswith("*")
        out.append((w.replace("*", ""), inside))
        if ends:
            inside = False
    return out


def plain(text):
    return text.replace("*", "")


# ---------- piezas reutilizables ----------
def make_chip(text, kind):
    sz = 46
    f = font(sz)
    while f.getlength(text) + 160 > 960 and sz > 30:
        sz -= 4
        f = font(sz)
    w, h = int(f.getlength(text) + 150), 96
    lay = Image.new("RGBA", (w + 16, h + 18), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    fill, fg = {"bad": (RED, WHITE), "good": ((245, 245, 247), DARK), "tip": (YELLOW, DARK)}[kind]
    d.rounded_rectangle((6, 12, w + 6, h + 12), radius=30, fill=(0, 0, 0, 110))
    d.rounded_rectangle((0, 0, w, h), radius=30, fill=fill)
    cx, cy = 48, h // 2
    if kind == "bad":
        d.ellipse((cx - 22, cy - 22, cx + 22, cy + 22), outline=WHITE, width=5)
        d.line((cx - 9, cy - 9, cx + 9, cy + 9), fill=WHITE, width=5)
        d.line((cx - 9, cy + 9, cx + 9, cy - 9), fill=WHITE, width=5)
    elif kind == "good":
        d.line((cx - 15, cy, cx + 15, cy), fill=(22, 163, 74), width=8)
        d.line((cx, cy - 15, cx, cy + 15), fill=(22, 163, 74), width=8)
    else:
        d.polygon([(cx, cy - 22), (cx + 7, cy - 7), (cx + 23, cy - 5), (cx + 11, cy + 6),
                   (cx + 14, cy + 22), (cx, cy + 14), (cx - 14, cy + 22), (cx - 11, cy + 6),
                   (cx - 23, cy - 5), (cx - 7, cy - 7)], fill=DARK)
    d.text((92, cy), text, font=f, fill=fg, anchor="lm")
    return lay


def draw_phone(d):
    d.rounded_rectangle(PH, radius=70, fill=(30, 36, 58), outline=(78, 90, 128), width=6)
    d.rounded_rectangle(SC, radius=44, fill=(10, 14, 26))
    d.rounded_rectangle((470, 604, 610, 626), radius=11, fill=(30, 36, 58))


def title_lines(text, size=88, maxw=940):
    f = font(size)
    toks = tokens(text)
    lines, cur, w = [], [], 0
    sp = f.getlength(" ")
    for word, hi in toks:
        ww = f.getlength(word)
        if cur and w + sp + ww > maxw:
            lines.append(cur)
            cur, w = [], 0
        w += (sp if cur else 0) + ww
        cur.append((word, hi))
    if cur:
        lines.append(cur)
    return f, lines


def draw_word_line(d, cx, cy, line, f, base_color=WHITE):
    sp = f.getlength(" ")
    total = sum(f.getlength(w) for w, _ in line) + sp * (len(line) - 1)
    x = cx - total / 2
    for w, hi in line:
        d.text((x + 3, cy + 4), w, font=f, fill=(0, 0, 0), anchor="lm")
        d.text((x, cy), w, font=f, fill=GREEN if hi else base_color, anchor="lm")
        x += f.getlength(w) + sp


# ---------- pantallas del celular ----------
def v_apps(base, d, p, dt):
    cols = [(239, 68, 68), (250, 204, 21), (74, 222, 128), (96, 165, 250), (167, 139, 250), (251, 146, 60)]
    k = 0
    for r in range(5):
        for c in range(4):
            a = ease(p * 3 - k * 0.07)
            s = int(90 * a)
            x, y = 327 + c * 112 + (90 - s) // 2, 650 + r * 112 + (90 - s) // 2
            if s > 4:
                d.rounded_rectangle((x, y, x + s, y + s), radius=22, fill=cols[(r * 4 + c) % 6])
            k += 1


def v_chat_link(base, d, p, dt):
    a, s = ease(p / 0.2), ease((p - 0.5) / 0.25)
    legit = dt.get("veredicto") == "legitimo"
    vcol = GREEN if legit else RED
    d.text((330, 650), "Mensajes", font=font(30), fill=GRAY, anchor="lm")
    d.ellipse((330, 700, 380, 750), fill=(70, 78, 110))
    if a < 0.03:
        return
    msg = dt.get("mensaje", "Tu cuenta será bloqueada. Confirma tus datos ahora")
    link = dt.get("enlace", "")
    f = font(30, False)
    lines = wrap(msg, f, 360)[:5]
    h = len(lines) * 40 + (90 if link else 56)
    ox = (1 - a) * -80
    x0, y0 = 395 + ox, 700
    col = mix((60, 66, 94), vcol, s)
    d.rounded_rectangle((x0, y0, x0 + 385, y0 + h), radius=26, fill=(48, 54, 82), outline=col, width=3 + int(3 * s))
    for i, ln in enumerate(lines):
        d.text((x0 + 22, y0 + 36 + i * 40), ln, font=f, fill=WHITE, anchor="lm")
    if link:
        ly = y0 + h - 34
        d.text((x0 + 22, ly), link, font=font(28, False), fill=BLUE, anchor="lm")
        d.line((x0 + 22, ly + 17, x0 + 22 + font(28, False).getlength(link), ly + 17), fill=BLUE, width=2)
    if dt.get("quiz") and s < 0.02:
        bob = math.sin(p * 40) * 8
        d.text((540, 1180 + bob), "?", font=font(190), fill=YELLOW, anchor="mm")
        d.text((540, 1300), "¿Estafa o legítimo?", font=font(34), fill=GRAY, anchor="mm")
    if s > 0.02:
        sello = dt.get("sello") or ("LEGÍTIMO" if legit else "ESTAFA")
        fs = font(64 if len(sello) > 7 else 70)
        tw = int(fs.getlength(sello)) + 70
        st = Image.new("RGBA", (tw, 130), (0, 0, 0, 0))
        sd = ImageDraw.Draw(st)
        sd.rounded_rectangle((0, 0, tw - 1, 129), radius=24, outline=vcol, width=9)
        sd.text((tw // 2, 65), sello, font=fs, fill=vcol, anchor="mm")
        st = st.rotate(12, expand=True, resample=Image.BICUBIC)
        sc = 0.6 + 0.4 * s
        st = st.resize((int(st.width * sc), int(st.height * sc)))
        paste(base, st, 540 - st.width // 2, 1060, s)


def v_toggles(base, d, p, dt):
    items = (dt.get("items") or ["Cámara", "Ubicación", "Micrófono", "Contactos"])[:4]
    malo = int(dt.get("malo", 1)) % len(items)
    a, s = ease(p / 0.25), ease((p - 0.5) / 0.25)
    for i, it in enumerate(items):
        if a * 1.6 < i * 0.3:
            continue
        y = 660 + i * 150
        risky = i == malo
        bg = mix((70, 26, 36), (20, 64, 42), s) if risky else (30, 36, 58)
        d.rounded_rectangle((318, y, 762, y + 120), radius=28, fill=bg)
        d.text((345, y + 60), it, font=font(34), fill=WHITE, anchor="lm")
        on = (1 - s) if risky else 1.0
        track = mix((70, 78, 104), RED if risky else GREEN, clamp(on * 1.2))
        tx0, ty = 650, y + 36
        d.rounded_rectangle((tx0, ty, tx0 + 92, ty + 48), radius=24, fill=track)
        kx = tx0 + 6 + 44 * on
        d.ellipse((kx, ty + 6, kx + 36, ty + 42), fill=WHITE)


def v_meter(base, d, p, dt):
    a, s = ease(p / 0.25), ease((p - 0.5) / 0.3)
    antes, despues = float(dt.get("antes", 20)), float(dt.get("despues", 70))
    unidad = dt.get("unidad", "%")
    val = lerp(antes, despues, s) * a if s == 0 else lerp(antes, despues, s)
    col = mix(RED, GREEN, s)
    for i, ln in enumerate(wrap(dt.get("etiqueta", "Batería"), font(38, False), 420)[:2]):
        d.text((540, 690 + i * 46), ln, font=font(38, False), fill=GRAY, anchor="mm")
    d.text((540, 930), f"{int(round(val))}{unidad}", font=font(150), fill=col, anchor="mm")
    d.rounded_rectangle((340, 1060, 740, 1104), radius=22, fill=(40, 46, 70))
    fw = int(400 * clamp(val / 100))
    if fw > 8:
        d.rounded_rectangle((340, 1060, 340 + fw, 1104), radius=22, fill=col)
    d.text((540, 1190), "ejemplo ilustrativo", font=font(26, False), fill=(110, 118, 142), anchor="mm")


def v_lock(base, d, p, dt):
    a, s = ease(p / 0.2), ease((p - 0.5) / 0.25)
    col = mix(RED, GREEN, s)
    oy = (1 - a) * 50
    lift = (1 - s) * 55
    d.arc((470, 790 - lift + oy, 610, 960 - lift + oy), 180, 360, fill=col, width=24)
    d.line((470, 875 - lift + oy, 470, 955 + oy), fill=col, width=24)
    d.line((610, 875 - lift + oy if s < 1 else 875 + oy, 610, 955 + oy), fill=col, width=24)
    d.rounded_rectangle((430, 950 + oy, 650, 1130 + oy), radius=30, fill=col)
    d.ellipse((520, 1010 + oy, 560, 1050 + oy), fill=(10, 14, 26))
    d.rectangle((533, 1040 + oy, 547, 1090 + oy), fill=(10, 14, 26))
    for i, ln in enumerate(wrap(dt.get("etiqueta", "Cuenta protegida"), font(36), 430)[:2]):
        d.text((540, 1210 + i * 46), ln, font=font(36), fill=WHITE, anchor="mm")


def v_notif(base, d, p, dt):
    items = (dt.get("items") or ["Oferta increíble", "Nuevo mensaje", "Alerta de app"])[:4]
    a, s = ease(p / 0.25), ease((p - 0.5) / 0.3)
    lay = Image.new("RGBA", (480, 780), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for i, it in enumerate(items):
        if a * 1.6 < i * 0.3:
            continue
        sl = ease(s * 1.6 - i * 0.25)
        x = 18 + sl * 520
        y = 80 + i * 150
        ld.rounded_rectangle((x, y, x + 444, y + 120), radius=26, fill=(42, 50, 78, 255))
        ld.ellipse((x + 24, y + 38, x + 68, y + 82), fill=[RED, YELLOW, BLUE, GREEN][i % 4] + (255,))
        ld.text((x + 90, y + 60), it[:22], font=font(30, False), fill=WHITE + (255,), anchor="lm")
    paste(base, lay, 300, 590, 1)
    if s > 0.5:
        k = ease((s - 0.5) * 2)
        d.line((470, 960, 520, 1010), fill=GREEN, width=18)
        d.line((520, 1010, 620, 890), fill=GREEN, width=18)
        d.text((540, 1100), "Silencio", font=font(48), fill=mix((10, 14, 26), GREEN, k), anchor="mm")


def v_mito(base, d, p, dt):
    a, s = ease(p / 0.2), ease((p - 0.5) / 0.25)
    f = font(34)
    mito = wrap(dt.get("mito", "Cerrar las apps ahorra batería"), f, 380)[:4]
    real = wrap(dt.get("realidad", "Casi siempre no ayuda"), f, 380)[:4]
    if a > 0.03:
        oy = (1 - a) * -50
        h = 90 + len(mito) * 44
        d.rounded_rectangle((318, 650 + oy, 762, 650 + h + oy), radius=28, fill=(62, 28, 40), outline=RED, width=3)
        d.text((345, 690 + oy), "MITO", font=font(28), fill=RED, anchor="lm")
        for i, ln in enumerate(mito):
            d.text((345, 745 + i * 44 + oy), ln, font=f, fill=mix(WHITE, GRAY, s), anchor="lm")
        if s > 0.02:
            x1, y1 = 318 + 444 * s, 650 + h * s + oy
            d.line((318, 650 + oy, x1, y1), fill=RED, width=9)
    if s > 0.03:
        oy = (1 - s) * 60
        y0 = 650 + 90 + len(mito) * 44 + 60
        h = 90 + len(real) * 44
        d.rounded_rectangle((318, y0 + oy, 762, y0 + h + oy), radius=28, fill=(20, 64, 42), outline=GREEN, width=3)
        d.text((345, y0 + 40 + oy), "REALIDAD", font=font(28), fill=GREEN, anchor="lm")
        for i, ln in enumerate(real):
            d.text((345, y0 + 95 + i * 44 + oy), ln, font=f, fill=WHITE, anchor="lm")


def v_versus(base, d, p, dt):
    a, s = ease(p / 0.2), ease((p - 0.5) / 0.25)
    f = font(34)
    antes = wrap(dt.get("antes", "Sin protección"), f, 380)[:4]
    desp = wrap(dt.get("despues", "Protegido"), f, 380)[:4]
    h1 = 100 + len(antes) * 44
    if a > 0.03:
        oy = (1 - a) * -50
        d.rounded_rectangle((318, 650 + oy, 762, 650 + h1 + oy), radius=28, fill=(62, 28, 40), outline=RED, width=3)
        d.text((345, 692 + oy), "ANTES", font=font(30), fill=RED, anchor="lm")
        for i, ln in enumerate(antes):
            d.text((345, 748 + i * 44 + oy), ln, font=f, fill=WHITE, anchor="lm")
    if s > 0.03:
        ay = 650 + h1 + 14
        d.polygon([(540 - 26, ay + 6), (540 + 26, ay + 6), (540, ay + 46)], fill=mix((10, 14, 26), GREEN, s))
        oy = (1 - s) * 70
        y0 = 650 + h1 + 62
        h2 = 100 + len(desp) * 44
        d.rounded_rectangle((318, y0 + oy, 762, y0 + h2 + oy), radius=28, fill=(20, 64, 42), outline=GREEN, width=3)
        d.text((345, y0 + 42 + oy), "DESPUÉS", font=font(30), fill=GREEN, anchor="lm")
        for i, ln in enumerate(desp):
            d.text((345, y0 + 98 + i * 44 + oy), ln, font=f, fill=WHITE, anchor="lm")


def v_chat_story(base, d, p, dt):
    msgs = (dt.get("mensajes") or [{"de": "ellos", "texto": "Hola, soy del banco"}])[:3]
    f = font(30, False)
    y = 665
    for i, m in enumerate(msgs):
        t = ease((p - (0.03 + 0.16 * i)) / 0.12)
        txt = wrap(m.get("texto", ""), f, 330)[:4]
        h = len(txt) * 38 + 44
        if t > 0.03:
            mine = m.get("de") == "tu"
            x0 = 392 if mine else 318
            off = (1 - t) * (60 if mine else -60)
            fill = (37, 99, 235) if mine else (48, 54, 82)
            d.rounded_rectangle((x0 + off, y, x0 + 370 + off, y + h), radius=26, fill=fill)
            for k, ln in enumerate(txt):
                d.text((x0 + 22 + off, y + 34 + k * 38), ln, font=f, fill=WHITE, anchor="lm")
        y += h + 22


VISUALS = {"apps": v_apps, "chat_link": v_chat_link, "toggles": v_toggles,
           "meter": v_meter, "lock": v_lock, "notif": v_notif,
           "mito": v_mito, "versus": v_versus, "chat_story": v_chat_story}


# ---------- composición ----------
class Segment:
    def __init__(self, raw, t0, dur):
        self.raw, self.t0, self.dur = raw, t0, dur
        self.kind = raw["kind"]
        self.tokens = tokens(raw["texto"])
        self.chips = []
        if self.kind == "paso":
            self.chips = [make_chip(raw.get("problema", "")[:34], "bad"), make_chip(raw.get("solucion", "")[:34], "good")]
        elif self.kind == "cierre":
            self.chips = [make_chip("Guárdalo para después", "tip")]
        self.chunks = self._chunks()

    def _chunks(self, max_words=3, max_chars=22):
        out, cur = [], []
        for t in self.tokens:
            if cur and (len(cur) >= max_words or len(" ".join(w for w, _ in cur + [t])) > max_chars):
                out.append(cur)
                cur = []
            cur.append(t)
        if cur:
            out.append(cur)
        wts = [sum(len(w) + 1 for w, _ in c) for c in out]
        tot, span, t, res = sum(wts), max(self.dur - 0.15, 0.4), 0.0, []
        for c, w in zip(out, wts):
            seg = span * w / tot
            res.append((t, t + seg, c))
            t += seg
        return res


_white = None
_particles = [((i * 197 + 53) % 1000 / 1000.0, (i * 89 + 17) % 1000 / 1000.0, 0.4 + (i % 5) * 0.25, 4 + (i % 4) * 2) for i in range(18)]


def animated_bg(T):
    base = background()
    d = ImageDraw.Draw(base)
    for k in range(-1, 23):
        y = k * 90 - (T * 45) % 90
        d.line((0, y, W, y), fill=(24, 31, 54), width=2)
    for k in range(0, 13):
        d.line((k * 90, 0, k * 90, H), fill=(22, 29, 50), width=2)
    for i, (fx, fy, sp, r) in enumerate(_particles):
        x = fx * W + math.sin(T * sp + i) * 30
        y = H - ((fy * H + T * 70 * sp) % (H + 60)) + 30
        col = mix((20, 26, 46), GREEN if i % 2 else CYAN, 0.35)
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)
    return base, d


def icon_warning(d, cx, cy, sz, col):
    d.polygon([(cx, cy - sz), (cx + sz * 1.1, cy + sz * 0.8), (cx - sz * 1.1, cy + sz * 0.8)], fill=col)
    d.rectangle((cx - sz * 0.1, cy - sz * 0.35, cx + sz * 0.1, cy + sz * 0.25), fill=DARK)
    d.ellipse((cx - sz * 0.12, cy + sz * 0.35, cx + sz * 0.12, cy + sz * 0.59), fill=DARK)


def icon_shield(d, cx, cy, sz, col):
    pts = [(cx - sz, cy - sz * 0.8), (cx, cy - sz), (cx + sz, cy - sz * 0.8), (cx + sz * 0.9, cy + sz * 0.2),
           (cx, cy + sz * 1.1), (cx - sz * 0.9, cy + sz * 0.2)]
    d.polygon(pts, fill=col)
    w = max(4, int(sz * 0.18))
    d.line((cx - sz * 0.4, cy + sz * 0.05, cx - sz * 0.1, cy + sz * 0.35), fill=DARK, width=w)
    d.line((cx - sz * 0.1, cy + sz * 0.35, cx + sz * 0.45, cy - sz * 0.3), fill=DARK, width=w)


def icon_star(d, cx, cy, r, col):
    d.polygon([(cx, cy - r), (cx + r * .25, cy - r * .25), (cx + r, cy), (cx + r * .25, cy + r * .25), (cx, cy + r),
               (cx - r * .25, cy + r * .25), (cx - r, cy), (cx - r * .25, cy - r * .25)], fill=col)


def phone_layer(seg, local_t, p, visual):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    draw_phone(ld)
    VISUALS.get(visual, v_apps)(lay, ld, p, seg.raw.get("datos") or {})
    crop = lay.crop((190, 440, 890, 1520))
    sc = 0.86 + 0.14 * easeback(local_t / 0.5)
    decay = max(0.0, 1 - local_t / 0.45)
    angle = 3.2 * math.sin(local_t * 38) * decay if seg.kind == "paso" else 0.0
    ox = 9 * math.sin(local_t * 75) * decay if seg.kind == "paso" else 0.0
    if abs(sc - 1) > 0.004 or abs(angle) > 0.05:
        if abs(sc - 1) > 0.004:
            crop = crop.resize((int(crop.width * sc), int(crop.height * sc)), Image.BILINEAR)
        if abs(angle) > 0.05:
            crop = crop.rotate(angle, expand=True, resample=Image.BILINEAR)
    cx, cy = 190 + 350 + ox, 440 + 540
    return crop, int(cx - crop.width / 2), int(cy - crop.height / 2)


def draw_frame(seg, local_t, global_p, cfg, tag):
    global _white
    T = seg.t0 + local_t
    base, d = animated_bg(T)
    p = clamp(local_t / seg.dur)
    s_solved = ease((p - 0.5) / 0.25) if seg.kind == "paso" else 1.0
    # brillo de neón detrás del celular (rojo = problema, verde = solución)
    pulse = 0.5 + 0.5 * math.sin(T * 3.2)
    gcol = mix(RED, GREEN, s_solved) if seg.kind == "paso" else GREEN
    for k in range(9):
        e = 8 + k * 14
        c = mix((12, 16, 32), gcol, (0.30 + 0.18 * pulse) * (1 - k / 9))
        d.rounded_rectangle((PH[0] - e, PH[1] - e, PH[2] + e, PH[3] + e), radius=70 + e, outline=c, width=14)
    # iconos laterales
    bob = math.sin(T * 2.4) * 10
    if seg.kind == "paso":
        if s_solved < 0.5:
            icon_warning(d, 120, 990 + bob, 62 + 6 * pulse, YELLOW)
        else:
            icon_shield(d, 120, 990 + bob, 64 + 8 * ease((s_solved - 0.5) * 2), GREEN)
    else:
        icon_shield(d, 120, 990 + bob, 62, GREEN)
    for j, (sx, sy, sr) in enumerate([(950, 880, 34), (985, 1060, 22), (925, 1190, 28)]):
        tw = 0.55 + 0.45 * math.sin(T * 4 + j * 2)
        icon_star(d, sx, sy + bob * (0.6 if j % 2 else -0.6), sr * tw + 6, mix((26, 33, 58), CYAN if j % 2 else YELLOW, 0.4 + 0.6 * tw))
    # cabecera
    ft = font(30)
    tw_ = int(ft.getlength(tag.upper())) + 44
    d.rounded_rectangle((60, 80, 60 + tw_, 134), radius=18, fill=(34, 41, 66), outline=GREEN, width=2)
    d.text((82, 107), tag.upper(), font=ft, fill=GREEN, anchor="lm")
    if seg.kind == "paso":
        n, tot = seg.raw["n"], seg.raw["total"]
        for i in range(tot):
            cx = 1020 - (tot - 1 - i) * 34
            d.ellipse((cx - 11, 96, cx + 11, 118), fill=GREEN if i < n else (52, 60, 90))
    # pieza superior
    if seg.kind == "gancho":
        a = easeback(local_t / 0.45)
        f, lines = title_lines(seg.raw["texto"], 88)
        for i, ln in enumerate(lines[:4]):
            draw_word_line(d, 540, 250 + i * 104 + (1 - a) * 90, ln, f)
    else:
        for i, chip in enumerate(seg.chips):
            start = 0.0 if i == 0 else (0.45 * seg.dur if seg.kind == "paso" else 0.0)
            age = local_t - start
            a = easeback(age / 0.4)
            if age > 0:
                ch = chip
                if a < 0.98:
                    k = 0.55 + 0.45 * a
                    ch = chip.resize((max(2, int(chip.width * k)), max(2, int(chip.height * k))), Image.BILINEAR)
                shake = 10 * math.sin(age * 60) * max(0, 1 - age / 0.35) if (i == 0 and seg.kind == "paso") else 0
                paste(base, ch, (W - ch.width) / 2 + shake, 205 + i * 118 + (1 - a) * -40, clamp(age / 0.12))
    # celular (con golpe de zoom y sacudida)
    visual = seg.raw.get("visual", "apps") if seg.kind == "paso" else "apps"
    crop, px, py = phone_layer(seg, local_t, p, visual)
    paste(base, crop, px, py, 1)
    d = ImageDraw.Draw(base)
    # subtítulos con efecto pop
    cur, c0 = None, 0.0
    for t0, t1, c in seg.chunks:
        if t0 <= local_t < t1 + 0.02:
            cur, c0 = c, t0
    if cur is None and seg.chunks:
        cur, c0 = (seg.chunks[-1][2], seg.chunks[-1][0]) if local_t > 0.1 else (seg.chunks[0][2], 0.0)
    if cur:
        f = font(80)
        while sum(f.getlength(w) for w, _ in cur) + f.getlength(" ") * (len(cur) - 1) > 900 and f.size > 50:
            f = font(f.size - 6)
        total = sum(f.getlength(w) for w, _ in cur) + f.getlength(" ") * (len(cur) - 1)
        lay = Image.new("RGBA", (int(total) + 90, 150), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle((0, 8, lay.width - 1, 138), radius=32, fill=(0, 0, 0, 195), outline=(60, 70, 100, 255), width=2)
        draw_word_line(ld, lay.width / 2, 74, cur, f)
        k = 0.8 + 0.2 * easeback((local_t - c0) / 0.16)
        if k < 0.995:
            lay = lay.resize((int(lay.width * k), int(lay.height * k)), Image.BILINEAR)
        paste(base, lay, 540 - lay.width / 2, 1595 - lay.height / 2, 1)
        d = ImageDraw.Draw(base)
    # pie
    d.text((60, 1830), cfg.get("usuario", "@tucanal"), font=font(34), fill=GRAY, anchor="lm")
    d.line((60, 1775, 1020, 1775), fill=(52, 60, 90), width=6)
    xe = 60 + 960 * global_p
    d.line((60, 1775, xe, 1775), fill=GREEN, width=6)
    d.ellipse((xe - 11, 1764, xe + 11, 1786), fill=GREEN)
    # destello al cambiar de escena
    fa = max(0.0, 1 - local_t / 0.16) * 0.45
    if fa > 0.01:
        if _white is None:
            _white = Image.new("RGB", (W, H), (255, 255, 255))
        base = Image.blend(base, _white, fa)
    return base


def build_segments(script):
    segs = [{"kind": "gancho", "texto": script["gancho"]}]
    pasos = script["pasos"]
    for i, p in enumerate(pasos):
        segs.append({"kind": "paso", "texto": p["narracion"], "problema": p.get("problema", ""),
                     "solucion": p.get("solucion", ""), "visual": p.get("visual", "apps"),
                     "datos": p.get("datos") or {}, "n": i + 1, "total": len(pasos)})
    segs.append({"kind": "cierre", "texto": script["cierre"]})
    return segs


def render(raw_segments, durs, voice, out, cfg, tag):
    out = Path(out)
    total = sum(durs)
    segs, t = [], 0.0
    for r, d in zip(raw_segments, durs):
        segs.append(Segment(r, t, d))
        t += d
    n = round(total * FPS)
    log = open(out.parent / "ffmpeg.log", "w")
    ff = subprocess.Popen(["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-i", str(voice), "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
                           "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE, stderr=log)
    si = 0
    for i in range(n):
        ti = i / FPS
        while si < len(segs) - 1 and ti >= segs[si].t0 + segs[si].dur:
            si += 1
        s = segs[si]
        img = draw_frame(s, ti - s.t0, i / max(n - 1, 1), cfg, tag)
        ff.stdin.write(img.tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg falló al renderizar la animación; mira ffmpeg.log")
    return out
