"""Motor de animación 2D (Pillow + ffmpeg): formato 'problema -> solución' sobre un celular dibujado."""
import math, re, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
GREEN, RED, WHITE = (74, 222, 128), (239, 68, 68), (255, 255, 255)
GRAY, YELLOW, BLUE = (148, 156, 180), (250, 204, 21), (96, 165, 250)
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
    lay = Image.new("RGBA", (w + 4, h + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    fill, fg = {"bad": (RED, WHITE), "good": ((245, 245, 247), DARK), "tip": (YELLOW, DARK)}[kind]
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
    d.text((330, 650), "Mensajes", font=font(30), fill=GRAY, anchor="lm")
    d.ellipse((330, 700, 380, 750), fill=(70, 78, 110))
    if a < 0.03:
        return
    msg = dt.get("mensaje", "Tu cuenta será bloqueada. Confirma tus datos ahora")
    link = dt.get("enlace", "cuenta-segura.xyz")
    f = font(30, False)
    lines = wrap(msg, f, 360)[:4]
    h = len(lines) * 40 + 90
    ox = (1 - a) * -80
    x0, y0 = 395 + ox, 700
    col = mix((60, 66, 94), RED, s)
    d.rounded_rectangle((x0, y0, x0 + 385, y0 + h), radius=26, fill=(48, 54, 82), outline=col, width=3 + int(3 * s))
    for i, ln in enumerate(lines):
        d.text((x0 + 22, y0 + 36 + i * 40), ln, font=f, fill=WHITE, anchor="lm")
    ly = y0 + h - 34
    d.text((x0 + 22, ly), link, font=font(28, False), fill=BLUE, anchor="lm")
    d.line((x0 + 22, ly + 17, x0 + 22 + font(28, False).getlength(link), ly + 17), fill=BLUE, width=2)
    if s > 0.02:
        sello = dt.get("sello", "ESTAFA")
        fs = font(70)
        tw = int(fs.getlength(sello)) + 70
        st = Image.new("RGBA", (tw, 130), (0, 0, 0, 0))
        sd = ImageDraw.Draw(st)
        sd.rounded_rectangle((0, 0, tw - 1, 129), radius=24, outline=RED, width=9)
        sd.text((tw // 2, 65), sello, font=fs, fill=RED, anchor="mm")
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


VISUALS = {"apps": v_apps, "chat_link": v_chat_link, "toggles": v_toggles,
           "meter": v_meter, "lock": v_lock, "notif": v_notif}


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


def draw_frame(seg, local_t, global_p, cfg, tag):
    base = background()
    d = ImageDraw.Draw(base)
    p = clamp(local_t / seg.dur)
    # cabecera
    ft = font(30)
    tw = int(ft.getlength(tag.upper())) + 44
    d.rounded_rectangle((60, 80, 60 + tw, 134), radius=18, fill=(34, 41, 66))
    d.text((82, 107), tag.upper(), font=ft, fill=GREEN, anchor="lm")
    if seg.kind == "paso":
        d.text((1020, 107), f"{seg.raw['n']}/{seg.raw['total']}", font=font(34), fill=GRAY, anchor="rm")
    # pieza superior
    if seg.kind == "gancho":
        a = ease(local_t / 0.35)
        f, lines = title_lines(seg.raw["texto"], 88)
        for i, ln in enumerate(lines[:4]):
            draw_word_line(d, 540, 250 + i * 104 + (1 - a) * 30, ln, f)
    else:
        for i, chip in enumerate(seg.chips):
            start = 0.0 if i == 0 else 0.45 * seg.dur if seg.kind == "paso" else 0.0
            a = ease((local_t - start) / 0.35)
            if a > 0:
                x = (W - chip.width) / 2
                paste(base, chip, x, 215 + i * 118 + (1 - a) * -26, a)
    # celular
    draw_phone(d)
    visual = seg.raw.get("visual", "apps") if seg.kind == "paso" else "apps"
    VISUALS.get(visual, v_apps)(base, d, p, seg.raw.get("datos") or {})
    # subtítulos
    cur = None
    for t0, t1, c in seg.chunks:
        if t0 <= local_t < t1 + 0.02:
            cur = c
    if cur is None and seg.chunks:
        cur = seg.chunks[-1][2] if local_t > 0.1 else seg.chunks[0][2]
    if cur:
        f = font(80)
        while sum(f.getlength(w) for w, _ in cur) + f.getlength(" ") * (len(cur) - 1) > 900 and f.size > 50:
            f = font(f.size - 6)
        total = sum(f.getlength(w) for w, _ in cur) + f.getlength(" ") * (len(cur) - 1)
        lay = Image.new("RGBA", (int(total) + 70, 130), (0, 0, 0, 0))
        ImageDraw.Draw(lay).rounded_rectangle((0, 0, lay.width - 1, 129), radius=30, fill=(0, 0, 0, 185))
        paste(base, lay, 540 - lay.width / 2, 1515, 1)
        draw_word_line(d, 540, 1580, cur, f)
    # pie
    d.text((60, 1815), cfg.get("usuario", "@tucanal"), font=font(34), fill=GRAY, anchor="lm")
    d.line((60, 1760, 1020, 1760), fill=(52, 60, 90), width=5)
    xe = 60 + 960 * global_p
    d.line((60, 1760, xe, 1760), fill=GREEN, width=5)
    d.ellipse((xe - 10, 1750, xe + 10, 1770), fill=GREEN)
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
