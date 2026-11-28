"""Voz: Gemini TTS (más humana, usa tu misma clave gratis) y, si falla, Edge TTS como respaldo."""
import asyncio, base64, os, time
from pathlib import Path
import requests
from .common import sh, duration

PAUSE = 0.18
MODELOS = ["gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]
ESTILO = ("Di el siguiente texto en español latinoamericano, con voz natural, cálida y cercana, con energía, "
          "como un creador de contenido joven que explica algo útil a un amigo. Con pausas naturales, sin sonar a robot: ")


async def _edge(text, voice, rate, path):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate).save(str(path))


def _gemini_pcm(text, voz, key):
    modelos = ([os.environ["GEMINI_TTS_MODEL"]] if os.environ.get("GEMINI_TTS_MODEL") else []) + MODELOS
    ultimo = None
    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        body = {"contents": [{"parts": [{"text": ESTILO + text}]}],
                "generationConfig": {"responseModalities": ["AUDIO"],
                                     "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voz}}}}}
        for intento in range(4):
            r = requests.post(url, params={"key": key}, json=body, timeout=180)
            if r.status_code == 429:  # cuota gratuita por minuto: esperar y reintentar
                ultimo = "429"
                time.sleep(35)
                continue
            if r.status_code == 404:
                ultimo = f"{modelo} no existe"
                break
            if r.status_code >= 400:
                ultimo = f"{r.status_code} {r.text[:150]}"
                break
            parts = r.json()["candidates"][0]["content"]["parts"]
            for part in parts:
                if "inlineData" in part:
                    return base64.b64decode(part["inlineData"]["data"])
            ultimo = "sin audio"
            break
    raise RuntimeError(f"Gemini TTS falló: {ultimo}")


def _to_wav(src, wav, raw_pcm=False):
    pre = ["-f", "s16le", "-ar", "24000", "-ac", "1"] if raw_pcm else []
    sh(["ffmpeg", "-y", *pre, "-i", str(src), "-af", f"apad=pad_dur={PAUSE}", "-ar", "44100", "-ac", "1", str(wav)])


def synthesize(frases, cfg, outdir):
    outdir = Path(outdir)
    key = os.environ.get("GEMINI_API_KEY")
    motor = "fake" if os.environ.get("FAKE_TTS") else ("gemini" if key and cfg.get("motor_voz", "gemini") == "gemini" else "edge")
    while True:
        wavs, durs = [], []
        try:
            for i, f in enumerate(frases):
                wav = outdir / f"s{i}.wav"
                if motor == "fake":  # solo para pruebas sin red
                    sh(["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=f=170:r=44100", "-af", "volume=0.15",
                        "-t", str(max(1.2, len(f["texto"]) * 0.062)), str(wav)])
                elif motor == "gemini":
                    pcm = _gemini_pcm(f["texto"], cfg.get("voz_gemini", "Puck"), key)
                    raw = outdir / f"s{i}.pcm"
                    raw.write_bytes(pcm)
                    _to_wav(raw, wav, raw_pcm=True)
                    if i < len(frases) - 1:
                        time.sleep(3)
                else:
                    mp3 = outdir / f"s{i}.mp3"
                    for intento in range(3):
                        try:
                            asyncio.run(_edge(f["texto"], cfg["voz"], cfg["velocidad"], mp3))
                            break
                        except Exception:
                            if intento == 2:
                                raise
                    _to_wav(mp3, wav)
                wavs.append(wav)
                durs.append(duration(wav))
            break
        except Exception as e:
            if motor != "gemini":
                raise
            print(f"Aviso: {e}. Cambio a la voz de respaldo (Edge TTS).")
            motor = "edge"
    lst = outdir / "voz.txt"
    lst.write_text("".join(f"file '{w.name}'\n" for w in wavs))
    voice = outdir / "voz.wav"
    sh(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(voice)])
    return voice, durs
