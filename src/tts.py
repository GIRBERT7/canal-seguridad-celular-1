"""Voz gratuita con Edge TTS, una frase a la vez (así cada frase tiene su duración exacta)."""
import asyncio, os
from pathlib import Path
from .common import sh, duration

PAUSE = 0.18


async def _speak(text, voice, rate, path):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate).save(str(path))


def synthesize(frases, cfg, outdir):
    outdir = Path(outdir)
    wavs, durs = [], []
    for i, f in enumerate(frases):
        raw, wav = outdir / f"s{i}.mp3", outdir / f"s{i}.wav"
        if os.environ.get("FAKE_TTS"):  # solo para pruebas sin red
            sh(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                "-t", str(max(1.2, len(f["texto"]) * 0.062)), str(wav)])
        else:
            for intento in range(3):
                try:
                    asyncio.run(_speak(f["texto"], cfg["voz"], cfg["velocidad"], raw))
                    break
                except Exception:
                    if intento == 2:
                        raise
            sh(["ffmpeg", "-y", "-i", str(raw), "-af", f"apad=pad_dur={PAUSE}",
                "-ar", "44100", "-ac", "1", str(wav)])
        wavs.append(wav)
        durs.append(duration(wav))
    lst = outdir / "voz.txt"
    lst.write_text("".join(f"file '{w.name}'\n" for w in wavs))
    voice = outdir / "voz.wav"
    sh(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(voice)])
    return voice, durs
