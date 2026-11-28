"""Efectos de sonido y música de fondo generados por código (gratis, sin descargar nada)."""
import wave
import numpy as np

SR = 44100
_rng = np.random.default_rng(7)
_cache = {}


def _n(dur):
    return int(SR * dur)


def _decay(n, tau):
    return np.exp(-np.arange(n) / SR / tau)


def _tone(f0, f1, dur, harm=(1.0,)):
    n = _n(dur)
    f = np.geomspace(f0, f1, n)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return sum(np.sin(ph * (i + 1)) / (i + 1) ** 0.8 * h for i, h in enumerate(harm))


def _ma(x, w):
    c = np.cumsum(np.insert(x, 0, 0.0))
    y = (c[w:] - c[:-w]) / w
    return np.concatenate([np.full(w - 1, y[0]), y])


def _noise_lp(n, w):
    return _ma(_rng.standard_normal(n + 400), w)[400:]


def _fade(x, a=0.004, r=0.01):
    n = len(x)
    na, nr = max(1, int(SR * a)), max(1, int(SR * r))
    x = x.copy()
    x[:na] *= np.linspace(0, 1, na)
    x[-nr:] *= np.linspace(1, 0, nr)
    return x


def _bell(f, dur=0.5):
    n = _n(dur)
    t = np.arange(n) / SR
    y = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.01 * t) + 0.25 * np.sin(2 * np.pi * f * 3.02 * t))
    return _fade(y * _decay(n, dur / 4), 0.002, 0.02)


def _place(buf, x, at):
    i = int(at * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(x))
    buf[i:j] += x[: j - i]


def make(kind):
    if kind in _cache:
        return _cache[kind]
    if kind == "whoosh":
        n = _n(0.5)
        lo, mid, hi = _noise_lp(n, 120), _noise_lp(n, 30), _noise_lp(n, 6)
        u = np.linspace(0, 1, n)
        w1, w2, w3 = np.clip(1 - u * 2, 0, 1), 1 - np.abs(u - 0.5) * 2, np.clip(u * 2 - 1, 0, 1)
        y = (lo * w1 * 4 + mid * w2 * 2.4 + hi * w3 * 1.2) * np.sin(np.pi * u) ** 1.5
        y = _fade(y / (np.abs(y).max() + 1e-9) * 0.55)
    elif kind == "whoosh_s":
        y = make("whoosh")[: _n(0.28)] * 0.7
        y = _fade(y)
    elif kind == "pop":
        n = _n(0.12)
        y = _tone(760, 230, 0.12) * _decay(n, 0.035) * 0.7
    elif kind == "pop_s":
        n = _n(0.08)
        y = _tone(1000, 420, 0.08) * _decay(n, 0.02) * 0.35
    elif kind == "bad":
        a = np.sign(_tone(300, 210, 0.16)) * 0.35 + _tone(300, 210, 0.16) * 0.4
        b = np.sign(_tone(215, 150, 0.22)) * 0.35 + _tone(215, 150, 0.22) * 0.4
        y = np.zeros(_n(0.4))
        _place(y, _fade(a * _decay(len(a), 0.12)), 0.0)
        _place(y, _fade(b * _decay(len(b), 0.16)), 0.14)
        y *= 0.55
    elif kind == "good":
        y = np.zeros(_n(0.8))
        _place(y, _bell(784, 0.5), 0.0)
        _place(y, _bell(1175, 0.6), 0.09)
        y *= 0.5
    elif kind == "stamp":
        n = _n(0.35)
        th = _tone(150, 42, 0.35) * _decay(n, 0.09)
        nz = _noise_lp(n, 14) * _decay(n, 0.03) * 3
        y = _fade((th + nz) * 0.9)
    elif kind == "click":
        n = _n(0.03)
        y = (_rng.standard_normal(n) * _decay(n, 0.004) * 0.5 + _tone(2400, 1800, 0.03) * _decay(n, 0.006) * 0.5)
        y = _fade(y, 0.0005, 0.004)
    elif kind == "rise":
        n = _n(0.45)
        u = np.linspace(0, 1, n)
        y = _tone(280, 1500, 0.45, (1.0, 0.3)) * (0.2 + 0.8 * u) * (0.8 + 0.2 * np.sin(2 * np.pi * 22 * u))
        y = _fade(y * 0.45, 0.01, 0.05)
    elif kind == "lock":
        n = _n(0.2)
        a = (_tone(210, 90, 0.2) * _decay(n, 0.05) + _noise_lp(n, 10) * _decay(n, 0.02) * 2) * 0.8
        y = np.zeros(_n(0.5))
        _place(y, _fade(a), 0.0)
        _place(y, make("click") * 1.4, 0.16)
    elif kind == "impact":
        n = _n(0.9)
        y = _tone(75, 34, 0.9) * _decay(n, 0.25) + _noise_lp(n, 20) * _decay(n, 0.12) * 2.5
        y = _fade(y * 0.85, 0.002, 0.05)
    elif kind == "sparkle":
        y = np.zeros(_n(0.9))
        for i, f in enumerate([1568, 1976, 2349, 2637, 3136]):
            _place(y, _bell(f, 0.3) * 0.5, i * 0.07)
    else:
        y = np.zeros(10)
    peak = {"stamp": 0.85, "impact": 0.9, "lock": 0.7, "click": 0.45, "good": 0.55, "sparkle": 0.5,
            "bad": 0.55, "pop": 0.6, "pop_s": 0.3, "whoosh": 0.55, "whoosh_s": 0.4, "rise": 0.45}.get(kind, 0.6)
    y = y / (np.abs(y).max() + 1e-9) * peak
    _cache[kind] = y.astype(np.float64)
    return _cache[kind]


def music(total, bpm=92):
    n = _n(total) + SR
    t = np.arange(n) / SR
    out = np.zeros(n)
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    bar = 4 * 60 / bpm
    for b in range(int(total / bar) + 2):
        s, e = int(b * bar * SR), min(n, int((b + 1) * bar * SR + 0.3 * SR))
        if s >= n:
            break
        tt = t[s:e] - b * bar
        env = np.clip(tt / 0.25, 0, 1) * np.clip((bar + 0.3 - tt) / 0.4, 0, 1)
        pad = sum(np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 1.004 * tt) for f in chords[b % 4])
        out[s:e] += pad * env * 0.07
    beat = 60 / bpm
    for k in range(int(total / beat) + 1):
        kick = _tone(120, 48, 0.18) * _decay(_n(0.18), 0.05) * 0.5
        if k % 2 == 0:
            _place(out, kick, k * beat)
        hat = _noise_lp(_n(0.04), 2) * _decay(_n(0.04), 0.01) * -1.0 * 0.5
        _place(out, hat * 0.35, k * beat + beat / 2)
    return out[: _n(total)]


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        ch, sw, n = w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x


def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def events(segs):
    """segs: lista de anim.Segment. Devuelve [(tiempo, tipo)] sincronizado con la animación."""
    ev = []
    for s in segs:
        t0, d, kind = s.t0, s.dur, s.kind
        ev.append((max(0, t0 - 0.03), "whoosh"))
        for c0, _, chunk in s.chunks:
            if any(h for _, h in chunk):
                ev.append((t0 + c0, "pop_s"))
        if kind == "gancho":
            ev.append((t0, "impact"))
        elif kind == "cierre":
            ev.append((t0 + 0.15, "sparkle"))
        else:
            ev.append((t0 + 0.05, "bad"))
            ev.append((t0 + 0.45 * d, "good"))
            v = s.raw.get("visual", "apps")
            dat = s.raw.get("datos") or {}
            if v == "chat_link":
                if dat.get("quiz"):
                    ev.append((t0 + 0.3 * d, "rise"))
                ev.append((t0 + 0.53 * d, "good" if dat.get("veredicto") == "legitimo" else "stamp"))
            elif v == "mito":
                ev.append((t0 + 0.53 * d, "stamp"))
            elif v == "versus":
                ev.append((t0 + 0.5 * d, "rise"))
            elif v == "chat_story":
                for i in range(min(3, len(dat.get("mensajes") or [1]))):
                    ev.append((t0 + (0.03 + 0.16 * i) * d, "pop"))
            elif v == "toggles":
                ev.append((t0 + 0.52 * d, "click"))
            elif v == "meter":
                ev.append((t0 + 0.5 * d, "rise"))
            elif v == "lock":
                ev.append((t0 + 0.5 * d, "rise"))
                ev.append((t0 + 0.74 * d, "lock"))
            elif v == "notif":
                items = len((s.raw.get("datos") or {}).get("items") or [1, 2, 3])
                for i in range(min(items, 4)):
                    ev.append((t0 + 0.06 + 0.07 * i, "pop"))
                    ev.append((t0 + 0.5 * d + 0.05 * i, "whoosh_s"))
    return ev


def mix(segs, voice_path, out_path, musica=True):
    voice = read_wav(voice_path)
    total = len(voice) / SR
    fx = np.zeros(len(voice) + SR)
    for at, kind in events(segs):
        _place(fx, make(kind), at)
    fx = fx[: len(voice)]
    bed = np.zeros(len(voice))
    if musica:
        bed = music(total)
        bed = np.pad(bed, (0, max(0, len(voice) - len(bed))))[: len(voice)]
        env = _ma(np.abs(voice), int(0.08 * SR))
        duck = 1 - 0.65 * np.clip(env * 5, 0, 1)
        fade = np.minimum(1, np.minimum(np.arange(len(bed)) / (1.0 * SR), (len(bed) - np.arange(len(bed))) / (1.2 * SR)))
        bed = bed * duck * fade
    y = voice * 1.0 + fx * 0.6 + bed * 0.35
    y = y / max(1.0, np.abs(y).max() / 0.89)
    write_wav(out_path, y)
    return out_path
