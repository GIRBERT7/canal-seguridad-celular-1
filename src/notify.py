"""Abre un issue en tu repo con el video para que lo apruebes desde el celular."""
import os
import requests
from .common import ROOT, load_json


def main():
    meta = load_json(ROOT / "output" / "latest" / "meta.json", None)
    if not meta:
        raise SystemExit("No hay meta.json")
    repo, token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER", repo.split("/")[0])
    release = os.environ.get("RELEASE_URL", "")
    vid = meta.get("video_id")
    icon = {"aprobado": "✅", "REVISAR": "⚠️", "sin verificar": "❓"}.get(meta["verificacion"], "")
    lines = [f"## {meta['titulo']}", "",
             f"**Duración:** {meta['duracion']} s · **Verificación automática:** {icon} {meta['verificacion']}", ""]
    if release:
        lines.append(f"🎬 **Ver / descargar el video:** {release}")
    if vid:
        lines.append(f"📺 **Ya está subido como privado:** https://studio.youtube.com/video/{vid}/edit")
    else:
        lines.append("ℹ️ YouTube aún no está conectado: descarga el video del enlace y súbelo tú.")
    lines += ["", "### Guion", ""] + [f"- {t}" for t in meta["frases"]]
    if meta["problemas"]:
        lines += ["", "### Avisos del verificador", ""] + [f"- {p}" for p in meta["problemas"]]
    if meta["fuentes"]:
        lines += ["", "### Dónde comprobar los datos", ""] + [f"- {s}" for s in meta["fuentes"]]
    lines += ["", "---", "**Comenta `aprobado` para publicar o `rechazar` para descartarlo.**",
              f"<!-- video_id:{vid or ''} -->", f"<!-- stamp:{meta['stamp']} -->"]
    r = requests.post(f"https://api.github.com/repos/{repo}/issues",
                      headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                      json={"title": f"Aprobar: {meta['titulo']}", "body": "\n".join(lines),
                            "labels": ["video-pendiente"], "assignees": [owner]}, timeout=30)
    if r.status_code >= 300:  # reintento sin asignar ni etiquetar
        r = requests.post(f"https://api.github.com/repos/{repo}/issues",
                          headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                          json={"title": f"Aprobar: {meta['titulo']}", "body": "\n".join(lines)}, timeout=30)
    r.raise_for_status()
    print("Issue:", r.json()["html_url"])


if __name__ == "__main__":
    main()
