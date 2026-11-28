"""Cliente mínimo de Gemini (capa gratuita de Google AI Studio)."""
import json, os, re, time
import requests


def gemini_json(prompt, temperature=0.9):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("Falta GEMINI_API_KEY (y la cola data/cola.json está vacía).")
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
    }
    last = None
    for i in range(4):
        r = requests.post(url, params={"key": key}, json=body, timeout=120)
        if r.status_code in (429, 500, 503):
            last = r.text[:200]
            time.sleep(8 * (i + 1))
            continue
        r.raise_for_status()
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
        return json.loads(text)
    raise RuntimeError(f"Gemini no respondió: {last}")
