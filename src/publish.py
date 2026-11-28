"""Se ejecuta cuando comentas 'aprobado' o 'rechazar' en el issue."""
import os, re
import requests
from . import youtube

API = "https://api.github.com"


def gh(method, path, **kw):
    h = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"}
    return requests.request(method, f"{API}{path}", headers=h, timeout=30, **kw)


def main():
    repo, num = os.environ["GITHUB_REPOSITORY"], os.environ["ISSUE_NUMBER"]
    comment = os.environ.get("COMMENT_BODY", "").strip().lower()
    issue = gh("GET", f"/repos/{repo}/issues/{num}").json()
    labels = [l["name"] for l in issue.get("labels", [])]
    if "video-pendiente" not in labels:
        return
    m = re.search(r"<!-- video_id:([\w-]*) -->", issue.get("body", ""))
    vid = m.group(1) if m else ""
    approve = comment.startswith("aprobado")
    reject = comment.startswith("rechazar")
    if not (approve or reject):
        return
    msg = ""
    if approve:
        if vid and youtube.configured():
            try:
                youtube.set_public(vid)
                msg = f"✅ Publicado: https://youtu.be/{vid}"
            except Exception as e:
                msg = (f"⚠️ No pude publicarlo automáticamente ({e}). Pasa a menudo con proyectos de API sin "
                       f"auditar: ábrelo en https://studio.youtube.com/video/{vid}/edit y cámbialo a Público.")
        else:
            msg = "👍 Aprobado. Sube el video tú mismo desde el enlace de la release."
        new = "video-aprobado"
    else:
        if vid and youtube.configured():
            try:
                youtube.delete(vid)
                msg = "🗑️ Rechazado y borrado de YouTube."
            except Exception as e:
                msg = f"Rechazado. No pude borrarlo de YouTube ({e}); bórralo en Studio."
        else:
            msg = "🗑️ Rechazado."
        new = "video-rechazado"
    gh("POST", f"/repos/{repo}/issues/{num}/comments", json={"body": msg})
    gh("PATCH", f"/repos/{repo}/issues/{num}",
       json={"labels": [new], "state": "closed"})


if __name__ == "__main__":
    main()
