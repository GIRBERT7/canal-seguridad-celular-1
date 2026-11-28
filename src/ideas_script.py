"""Agente 1 (guionista) y Agente 2 (verificador) para el canal de seguridad digital y trucos de celular."""
import datetime
from .common import DATA, load_json, save_json
from .llm import gemini_json

PROMPT = """Eres guionista de un canal de YouTube Shorts en español neutro sobre SEGURIDAD DIGITAL Y TRUCOS DE CELULAR.
Formato: tutorial animado de "problema -> solución", 5 pasos, sobre el subtema: "{categoria}".

REGLAS ESTRICTAS
- Consejos prácticos, verdaderos y seguros, válidos para cualquier celular. No des pasos exactos de menús si no estás
  seguro: di "en los ajustes de tu celular". No inventes cifras, estudios ni estadísticas.
- Nada que enseñe a estafar o hackear. Solo cómo reconocer riesgos y cómo defenderse.
- Cada paso: un PROBLEMA concreto y una SOLUCIÓN concreta y accionable.
- Gancho de máximo 12 palabras. Cada narración de máximo 20 palabras. Cierre de máximo 14 palabras que invite a guardar o comentar.
- En gancho, narraciones y cierre marca 1 palabra o frase clave entre asteriscos, por ejemplo: Esto es *estafa*.
- "problema" y "solucion": máximo 26 caracteres cada uno.
- "visual" debe ser uno de: chat_link, toggles, meter, lock, notif. Usa el que mejor ilustre el paso:
  chat_link = mensaje o enlace sospechoso; toggles = permisos o ajustes; meter = batería, memoria o almacenamiento;
  lock = cuentas, contraseñas, verificación; notif = notificaciones o avisos molestos.
- "datos" según el visual:
  chat_link: {{"mensaje": "máx 60 caracteres", "enlace": "dominio falso de ejemplo", "sello": "ESTAFA"}}
  toggles: {{"items": ["3 o 4 permisos o ajustes"], "malo": índice (empezando en 0) del que es riesgoso}}
  meter: {{"etiqueta": "máx 30 caracteres", "antes": número, "despues": número, "unidad": "%"}}  (cifras solo ilustrativas)
  lock: {{"etiqueta": "máx 30 caracteres"}}
  notif: {{"items": ["3 avisos molestos, máx 22 caracteres cada uno"]}}
- Evita estos temas ya publicados: {historial}

Responde SOLO con este JSON:
{{"titulo": "máx 70 caracteres, claro y sin clickbait falso",
  "tema": "de qué trata en una frase",
  "etiqueta": "SEGURIDAD o CELULAR",
  "gancho": "...",
  "pasos": [{{"narracion": "...", "problema": "...", "solucion": "...", "visual": "...", "datos": {{}}}}],
  "cierre": "...",
  "descripcion": "2 frases para la descripción del video",
  "hashtags": ["#..", "#.."],
  "fuentes": ["organismo o guía oficial donde comprobar el consejo, 2 o 3"]}}"""

CHECK = """Eres verificador riguroso de consejos de seguridad digital y de celulares. Revisa este guion.
Rechaza si algún consejo es falso, peligroso, engañoso, dependiente de un modelo concreto sin decirlo, o si
presenta cifras inventadas como hechos. Las cifras de medidores son solo ilustrativas: no las rechaces por eso.

GUION:
{guion}

Responde SOLO con JSON: {{"aprobado": true/false, "problemas": ["lista breve; vacía si aprobado"]}}"""


def script_text(s):
    parts = [s.get("gancho", "")]
    for p in s.get("pasos", []):
        parts.append(f"{p.get('narracion','')} (Problema: {p.get('problema','')}. Solución: {p.get('solucion','')})")
    parts.append(s.get("cierre", ""))
    return "\n".join(parts)


def _valid(s):
    return (isinstance(s, dict) and s.get("titulo") and s.get("gancho") and s.get("cierre")
            and isinstance(s.get("pasos"), list) and len(s["pasos"]) >= 3
            and all(p.get("narracion") and p.get("problema") and p.get("solucion") for p in s["pasos"]))


def from_queue():
    cola_path = DATA / "cola.json"
    cola = load_json(cola_path, [])
    while cola:
        item = cola.pop(0)
        save_json(cola_path, cola)
        if _valid(item):
            item["origen"] = "cola"
            return item
    return None


def generate(cfg, history, attempt=0):
    queued = from_queue()
    if queued:
        return queued
    cats = cfg["categorias"]
    cat = cats[(datetime.date.today().toordinal() + attempt) % len(cats)]
    titulos = "; ".join(h["titulo"] for h in history[-60:]) or "ninguno"
    s = gemini_json(PROMPT.format(categoria=cat, historial=titulos))
    if not _valid(s):
        raise RuntimeError("El guion generado no tiene el formato esperado.")
    s["origen"] = f"gemini:{cat}"
    return s


def factcheck(script):
    try:
        r = gemini_json(CHECK.format(guion=script_text(script)), temperature=0.1)
        return bool(r.get("aprobado")), list(r.get("problemas", []))
    except Exception as e:  # sin clave o sin red: se marca para revisión humana
        return None, [f"No se pudo verificar automáticamente ({e}). Revisa los datos tú."]
