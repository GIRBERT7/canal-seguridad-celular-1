# Canal automático de seguridad digital y trucos de celular (gratis, en GitHub)

Cada día GitHub Actions hace esto solo:
1. **Guionista** (Gemini, capa gratis) escribe un tutorial de 5 pasos "problema -> solución". Si hay guiones en `data/cola.json`, usa esos primero.
2. **Verificador** (otra llamada a Gemini) revisa los consejos y te avisa si algo es dudoso.
3. **Voz** gratis con Edge TTS y **animación dibujada por código** (celular, etiquetas rojas y blancas, subtítulos grandes). No usa videos de stock, así que no necesita más claves.
4. Te abre un **issue** en tu repo con el video, el guion y las fuentes. Te llega al correo o a la app de GitHub.
5. Tú comentas **`aprobado`** o **`rechazar`**. Eso es todo lo que haces.

## Puesta en marcha (una sola vez, ~15 min)

**Paso 1. Repositorio.** En github.com crea un repo **privado** (por ejemplo `canal-seguridad-celular`) y sube todo el contenido de esta carpeta (botón "Add file → Upload files"; sube también la carpeta `.github`, que puede estar oculta).

**Paso 2. Clave gratis de Gemini.** https://aistudio.google.com/apikey → "Create API key".

**Paso 3. Guardarla.** En el repo: Settings → Secrets and variables → Actions → New repository secret → nombre exacto `GEMINI_API_KEY`.

**Paso 4. Permisos.** Settings → Actions → General → "Workflow permissions" → **Read and write permissions** → Save.

**Paso 5. Primera prueba.** Pestaña Actions → "Generar video" → Run workflow. En unos 5 minutos aparece un issue con tu primer video. Míralo y comenta `aprobado`.

Con eso el canal ya funciona: descargas el video del enlace y lo subes a YouTube (2 minutos). Para que se suba solo, sigue el Paso 6.

**Paso 6 (opcional). Conectar YouTube.**
1. https://console.cloud.google.com → proyecto nuevo → "APIs y servicios" → habilita **YouTube Data API v3**.
2. "Pantalla de consentimiento OAuth" → Externo → completa lo básico → **publícala en "En producción"** (si la dejas en "Pruebas", el permiso caduca a los 7 días). Aparecerá el aviso "app no verificada": es tu propia app, acepta.
3. "Credenciales" → Crear → ID de cliente OAuth → **Aplicación de escritorio** → descarga el JSON.
4. En tu computadora: `pip install google-auth-oauthlib` y luego `python tools/get_refresh_token.py client_secret.json`. Inicia sesión con la cuenta de tu canal.
5. Guarda como secrets `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.

Desde ahí los videos se suben **privados** al canal y tu comentario `aprobado` intenta ponerlos en público.

## Cosas que conviene saber
- **Publicación:** YouTube suele dejar en privado los videos subidos por proyectos de API nuevos hasta una auditoría. Si pasa, el bot te lo dice y solo tienes que ponerlo en "Público" en YouTube Studio (un toque).
- **El verificador no es infalible.** Una IA revisando a otra reduce errores, no los elimina. En seguridad un consejo malo puede hacer daño: lee siempre el guion del issue antes de aprobar.
- **Contenido repetitivo:** YouTube penaliza lo masivo y sin valor propio. Aprueba solo lo bueno, varía los temas (`config.json`) y no subas más de uno al día.
- **Contenido sintético:** `config.json` marca los videos como "contenido alterado o sintético" (voz generada). Puedes cambiarlo, pero revisa la política vigente de YouTube.
- **Límites gratis:** Gemini tiene cuota gratuita que puede cambiar; un video al día queda muy por debajo. Un repo privado tiene 2.000 min/mes de Actions y cada video usa pocos.
- **Voz:** Edge TTS es un servicio no oficial de Microsoft; si algún día falla desde GitHub, se cambia por otra voz gratuita tocando solo `src/tts.py`.
- Si GitHub pausa el calendario por inactividad, reactívalo en la pestaña Actions.

## Personalizar
- Tu @ que sale en el video, voz, subtemas y hashtags: `config.json`.
- Hora del video: `cron` en `.github/workflows/generar.yml`.
- Guiones propios: agrégalos a `data/cola.json` con el mismo formato de los de ejemplo (puedes pedirle a Claude que te escriba 30 de una vez).
- Nuevos dibujos de pantalla: `src/anim.py` (visuales: chat_link, toggles, meter, lock, notif).
