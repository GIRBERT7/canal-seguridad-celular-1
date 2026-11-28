"""Subida a YouTube (siempre como PRIVADO) y publicación tras tu aprobación."""
import os

SCOPES = ["https://www.googleapis.com/auth/youtube"]


def configured():
    return all(os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"))


def _service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"],
                        token_uri="https://oauth2.googleapis.com/token",
                        client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                        scopes=SCOPES)
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload_private(path, title, description, tags, synthetic=True):
    from googleapiclient.http import MediaFileUpload
    yt = _service()
    body = {
        "snippet": {"title": title[:100], "description": description[:4900], "tags": tags[:15],
                    "categoryId": "27", "defaultLanguage": "es", "defaultAudioLanguage": "es"},
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": bool(synthetic)},
    }
    media = MediaFileUpload(str(path), mimetype="video/mp4", resumable=True)
    try:
        req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
    except Exception:
        # por si la API aún no acepta el campo de contenido sintético
        body["status"].pop("containsSyntheticMedia", None)
        media = MediaFileUpload(str(path), mimetype="video/mp4", resumable=True)
        req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
    return resp["id"]


def set_public(video_id):
    yt = _service()
    cur = yt.videos().list(part="status", id=video_id).execute()["items"][0]["status"]
    cur["privacyStatus"] = "public"
    yt.videos().update(part="status", body={"id": video_id, "status": cur}).execute()


def delete(video_id):
    _service().videos().delete(id=video_id).execute()
