"""Orquestador: guion -> verificación -> voz -> animación -> subida privada."""
import datetime, os, shutil, sys
from . import ideas_script, tts, anim, sfx, youtube
from .common import ROOT, DATA, load_config, load_json, save_json


def main():
    cfg = load_config()
    hist_path = DATA / "history.json"
    history = load_json(hist_path, [])

    script, ok, problems = None, None, []
    for attempt in range(3):
        script = ideas_script.generate(cfg, history, attempt)
        ok, problems = ideas_script.factcheck(script)
        if script.get("origen") == "cola" or ok:
            break
    verdict = {True: "aprobado", False: "REVISAR", None: "sin verificar"}[ok]

    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M")
    out = ROOT / "output" / stamp
    out.mkdir(parents=True, exist_ok=True)

    segments = anim.build_segments(script)
    voice, durs = tts.synthesize([{"texto": anim.plain(s["texto"])} for s in segments], cfg, out)
    segs_t, t = [], 0.0
    for r, d in zip(segments, durs):
        segs_t.append(anim.Segment(r, t, d))
        t += d
    audio = sfx.mix(segs_t, voice, out / "audio_final.wav", cfg.get("musica", True))
    final = anim.render(segments, durs, audio, out / "final.mp4", cfg, script.get("etiqueta", "SEGURIDAD"))

    tags = [h.lstrip("#") for h in (script.get("hashtags", []) + cfg["hashtags_fijos"])]
    hashtags = " ".join("#" + t for t in tags[:6])
    description = f"{script.get('descripcion', '')}\n\n{hashtags}\n\n{cfg['creditos_en_descripcion']}"

    video_id = None
    if os.environ.get("DRY_RUN"):
        print("DRY_RUN: no se sube a YouTube")
    elif youtube.configured():
        video_id = youtube.upload_private(final, script["titulo"], description, tags,
                                          cfg["declarar_contenido_sintetico"])

    meta = {"stamp": stamp, "titulo": script["titulo"], "tema": script.get("tema", ""),
            "descripcion": description, "frases": [anim.plain(s["texto"]) for s in segments],
            "fuentes": script.get("fuentes", []), "verificacion": verdict, "problemas": problems,
            "video_id": video_id, "origen": script.get("origen"), "duracion": round(sum(durs), 1)}
    save_json(out / "meta.json", meta)
    latest = ROOT / "output" / "latest"
    if latest.exists():
        shutil.rmtree(latest)
    latest.mkdir(parents=True)
    for name in ("final.mp4", "meta.json"):
        shutil.copy(out / name, latest / name)
    (latest / "stamp.txt").write_text(stamp)

    history.append({"fecha": stamp, "titulo": script["titulo"], "tema": script.get("tema", "")})
    save_json(hist_path, history[-300:])
    print(f"OK {stamp} ({meta['duracion']} s) verificación: {verdict}")


if __name__ == "__main__":
    sys.exit(main())
