"""Agente 1 (guionista) y Agente 2 (verificador) para el canal de seguridad digital y trucos de celular."""
import datetime
from .common import DATA, load_json, save_json
from .llm import gemini_json

BASE = """Eres guionista de un canal de YouTube Shorts en español neutro sobre SEGURIDAD DIGITAL Y TRUCOS DE CELULAR.
Formato del video de hoy: {nombre}. Subtema: "{categoria}".

REGLAS GENERALES
- Consejos prácticos, verdaderos y seguros, válidos para cualquier celular. Si no estás seguro de un paso exacto,
  di "en los ajustes de tu celular". No inventes cifras, estudios ni estadísticas. Nada que enseñe a estafar o hackear.
- Gancho de máximo 12 palabras. Cada narración de máximo 24 palabras. Cierre de máximo 14 palabras que invite a guardar o comentar.
- En gancho, narraciones y cierre marca 1 palabra o frase clave entre asteriscos, por ejemplo: Esto es *estafa*.
- "problema" y "solucion" son etiquetas cortas de máximo 26 caracteres cada una.
{formato}
- Evita estos temas ya publicados: {historial}

Responde SOLO con este JSON:
{{"titulo": "máx 70 caracteres, claro y sin clickbait falso",
  "tema": "de qué trata en una frase",
  "etiqueta": "{etiqueta}",
  "gancho": "...",
  "pasos": [{{"narracion": "...", "problema": "...", "solucion": "...", "visual": "...", "datos": {{}}}}],
  "cierre": "...",
  "descripcion": "2 frases para la descripción del video",
  "hashtags": ["#..", "#.."],
  "fuentes": ["organismo o guía oficial donde comprobar el consejo, 2 o 3"]}}"""

FORMATOS = {
    "tutorial": ("tutorial de problema y solución", "SEGURIDAD o CELULAR", """- Exactamente 5 pasos. Cada paso: un PROBLEMA concreto y una SOLUCIÓN accionable.
- "visual" uno de: chat_link, toggles, meter, lock, notif (chat_link = mensaje o enlace sospechoso; toggles = permisos o ajustes;
  meter = batería, memoria o almacenamiento; lock = cuentas y contraseñas; notif = notificaciones molestas).
- "datos" según el visual:
  chat_link: {"mensaje": "máx 60 caracteres", "enlace": "dominio falso de ejemplo", "sello": "ESTAFA"}
  toggles: {"items": ["3 o 4 permisos o ajustes"], "malo": índice (desde 0) del riesgoso}
  meter: {"etiqueta": "máx 30 caracteres", "antes": número, "despues": número, "unidad": "%"}  (cifras solo ilustrativas)
  lock: {"etiqueta": "máx 30 caracteres"}
  notif: {"items": ["3 avisos molestos, máx 22 caracteres cada uno"]}"""),
    "mito": ("mito vs realidad", "MITOS", """- Exactamente 4 pasos; cada paso desmiente un mito muy extendido sobre celulares o seguridad. Solo mitos que de verdad sean falsos o engañosos.
- "problema" empieza con "Mito:" y "solucion" empieza con "Realidad:".
- "visual" siempre "mito". "datos": {"mito": "la creencia, máx 60 caracteres", "realidad": "la verdad, máx 60 caracteres"}"""),
    "quiz": ("¿estafa o legítimo? (quiz)", "¿ESTAFA?", """- Exactamente 4 pasos; cada paso muestra un mensaje y el espectador adivina. Mezcla: 3 estafas y 1 legítimo, o 2 y 2.
- La narración plantea el caso y revela el veredicto, explicando la pista clave.
- "problema" siempre "¿Estafa o legítimo?"; "solucion" es el veredicto y la pista (ej: "Estafa: enlace raro", "Legítimo si tú lo pediste").
- "visual" siempre "chat_link". "datos": {"mensaje": "máx 70 caracteres", "enlace": "dominio de ejemplo o vacío", "quiz": true, "veredicto": "estafa" o "legitimo"}
- Si un mensaje es legítimo, aclara en la narración cuándo dejaría de serlo (por ejemplo, si no lo pediste)."""),
    "antes_despues": ("antes y después", "ANTES Y DESPUÉS", """- Exactamente 4 pasos; cada paso compara un mal hábito (antes) con su arreglo (después).
- "problema": "Antes: ..." y "solucion": "Después: ..." (máx 26 caracteres cada uno).
- "visual" siempre "versus". "datos": {"antes": "máx 50 caracteres", "despues": "máx 50 caracteres"}"""),
    "historia": ("historia corta ilustrativa", "HISTORIA ILUSTRATIVA", """- Cuenta un caso inventado y cotidiano de estafa o riesgo (sin nombres reales ni marcas), con 5 pasos: situación, trampa,
  presión, reacción correcta y lección. Deja claro que es un caso ilustrativo, no un hecho real.
- "problema" describe la trampa de ese momento y "solucion" la defensa o lección (el primer paso puede dejar "solucion" como "Mantén la calma").
- "visual": "chat_story" en los pasos 1 a 4 y "lock" en el paso 5.
- chat_story "datos": {"mensajes": [{"de": "ellos", "texto": "máx 45 caracteres"}, {"de": "tu", "texto": "..."}]} (1 a 3 mensajes; "ellos" es el estafador).
- lock "datos": {"etiqueta": "la lección en máx 30 caracteres"}"""),
}

CHECK = """Eres verificador riguroso de consejos de seguridad digital y de celulares. Revisa este guion.
Rechaza si algún consejo es falso, peligroso, engañoso, dependiente de un modelo concreto sin decirlo, o si
presenta cifras inventadas como hechos. Las cifras de medidores son solo ilustrativas: no las rechaces por eso.

GUION:
{guion}

Responde SOLO con JSON: {{"aprobado": true/false, "problemas": ["lista breve; vacía si aprobado"]}}"""


def _strings(x):
    if isinstance(x, str):
        return [x]
    if isinstance(x, dict):
        return [t for v in x.values() for t in _strings(v)]
    if isinstance(x, list):
        return [t for v in x for t in _strings(v)]
    return []


def script_text(s):
    parts = [s.get("gancho", "")]
    for p in s.get("pasos", []):
        extra = " | ".join(_strings(p.get("datos")))
        parts.append(f"{p.get('narracion','')} (Problema: {p.get('problema','')}. Solución: {p.get('solucion','')}. En pantalla: {extra})")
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
    formatos = [f for f in cfg.get("formatos", ["tutorial"]) if f in FORMATOS] or ["tutorial"]
    dia = datetime.date.today().toordinal() + attempt
    cat, fmt = cats[dia % len(cats)], formatos[dia % len(formatos)]
    nombre, etiqueta, reglas = FORMATOS[fmt]
    titulos = "; ".join(h["titulo"] for h in history[-60:]) or "ninguno"
    s = gemini_json(BASE.format(nombre=nombre, categoria=cat, formato=reglas, etiqueta=etiqueta, historial=titulos))
    if not _valid(s):
        raise RuntimeError("El guion generado no tiene el formato esperado.")
    s["origen"] = f"gemini:{fmt}:{cat}"
    return s


def factcheck(script):
    try:
        r = gemini_json(CHECK.format(guion=script_text(script)), temperature=0.1)
        return bool(r.get("aprobado")), list(r.get("problemas", []))
    except Exception as e:  # sin clave o sin red: se marca para revisión humana
        return None, [f"No se pudo verificar automáticamente ({e}). Revisa los datos tú."]
