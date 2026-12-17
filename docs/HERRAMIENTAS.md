# Herramientas de XaIA

XaIA ya no solo habla: también **usa herramientas**. Tú le pides algo normal
("búscame fotos de playa", "¿qué tengo mañana en la agenda?", "apaga la luz del salón")
y el **CEO** decide qué herramienta usar.

## Las reglas de permiso

| Tipo de acción | Ejemplos | ¿Te pregunta? |
|---|---|---|
| **Leer** | buscar fotos, leer la agenda, buscar en Drive, mirar correos | No, lo hace solo |
| **Cambiar** | enviar un correo, crear un evento, guardar en Drive o Notion, encender una luz, programar con OpenCode, mandarte un Telegram | **Sí, siempre**, con botones Sí / No |

- Las herramientas con datos tuyos (Gmail, Calendar, Drive, Notion, Fillout) **solo se
  pasan a IAs que no guardan datos** (Groq, Mistral, OpenAI…). Gemini y OpenRouter gratis no los ven.
- Para decidir qué herramienta usar, el CEO usa **solo IAs gratuitas**.
- Una herramienta sin clave simplemente no se usa. Puedes ir añadiéndolas poco a poco.

Todas las claves van en `backend/.env` (nunca en el código ni en GitHub).
Después de cambiar `.env`, reinicia XaIA (widget Parar → Arrancar, o Ctrl+C y `python backend/server.py`).

Abre `.env` con: `nano ~/mi_app/backend/.env` (guardar: Ctrl+O, Enter; salir: Ctrl+X).

---

## Recomendado empezar por estas (gratis y 5 minutos cada una)

### Pexels (fotos y vídeos gratis)
1. Entra en https://www.pexels.com/api/ y pulsa **Get Started** (crea cuenta gratis).
2. Copia tu clave en `PEXELS_API_KEY=`.
3. Prueba: "búscame fotos de un atardecer en la playa".

### Unsplash (fotos gratis)
1. https://unsplash.com/developers → **New Application**.
2. Copia la **Access Key** en `UNSPLASH_ACCESS_KEY=`.

### Pixabay (fotos, ilustraciones y vídeos gratis)
1. Crea cuenta en https://pixabay.com y entra en https://pixabay.com/api/docs/.
2. Tu clave aparece en verde en la página. Cópiala en `PIXABAY_API_KEY=`.

### ElevenLabs (voz realista)
1. https://elevenlabs.io → crea cuenta (plan gratis con créditos cada mes).
2. Abajo a la izquierda → **Developers / API Keys** → crea una clave.
3. Cópiala en `ELEVENLABS_API_KEY=`.
4. En la app: Herramientas → marca **"Responder con voz de ElevenLabs"**.
   También puedes decir "léelo con voz de ElevenLabs: …".
5. Para otra voz: pide "lista las voces de ElevenLabs" y copia el id en `ELEVENLABS_VOICE_ID=`.

> Gasta créditos de ElevenLabs con cada respuesta. Si se acaban, vuelve la voz normal del móvil.

### Groq Whisper (voz a texto gratis)
Usa la misma `GROQ_API_KEY` que ya tienes para las IAs. Se usa en las **notas de voz de Telegram**.

### Tavily (buscar en internet)
1. https://app.tavily.com → crea cuenta (1.000 búsquedas gratis al mes).
2. Copia la clave en `TAVILY_API_KEY=`.
3. Prueba: "busca en internet las noticias de hoy sobre IA".

### Brave Search (otro buscador)
1. https://api-dashboard.search.brave.com → crea cuenta.
2. Brave ahora da un crédito gratis de unos 5 $ al mes y pide tarjeta. Si no quieres poner tarjeta, usa solo Tavily.
3. Clave en `BRAVE_API_KEY=`.

---

## Google: Drive, Calendar y Gmail {#google}

Una sola conexión sirve para las tres. Se hace una vez y tarda unos 15 minutos.

1. Entra en https://console.cloud.google.com con tu cuenta de Google y crea un proyecto llamado **XaIA**.
2. Menú → **APIs y servicios → Biblioteca**. Activa: **Google Drive API**, **Google Calendar API** y **Gmail API**.
3. **APIs y servicios → Pantalla de consentimiento de OAuth** (o "Google Auth Platform"):
   - Tipo: **Externo**. Nombre: XaIA. Tu correo como soporte y contacto.
   - En **Público / Usuarios de prueba**, añade tu propio Gmail.
   - Importante: pulsa **Publicar aplicación** (pasar a "En producción").
     Si la dejas en "Prueba", Google corta la conexión cada 7 días.
     Como no la vas a verificar, al conectar verás "Google no ha verificado esta aplicación":
     pulsa **Configuración avanzada → Ir a XaIA**. Es normal porque la app es tuya.
4. **Credenciales → Crear credenciales → ID de cliente de OAuth** → tipo **Aplicación de escritorio**.
5. Copia el **ID de cliente** en `GOOGLE_CLIENT_ID=` y el **secreto** en `GOOGLE_CLIENT_SECRET=`.
6. En Termux:
   ```
   python ~/mi_app/termux/google_login.py
   ```
   Se abre Chrome, eliges tu cuenta, aceptas, y el script guarda `GOOGLE_REFRESH_TOKEN` solo.
7. Reinicia XaIA. Prueba: "¿qué tengo mañana en la agenda?", "busca en mi Drive el contrato",
   "¿tengo correos sin leer?".

Qué puede hacer:
- **Drive:** buscar archivos, leer Docs/Sheets/textos, guardar un texto nuevo (con permiso).
- **Calendar:** leer tu agenda, crear eventos (con permiso).
- **Gmail:** buscar y leer correos, dejar borradores (con permiso), enviar (con permiso, y te enseña el texto antes).

---

## Notion
1. https://www.notion.so/my-integrations → **Nueva integración** (interna) → copia el secreto en `NOTION_API_KEY=`.
2. En Notion crea una página "XaIA". Menú **··· → Conexiones → añade tu integración**.
   XaIA solo verá las páginas que conectes así.
3. Copia el código largo del final del enlace de esa página en `NOTION_PARENT_PAGE_ID=`.
4. Prueba: "apunta en Notion una nota: comprar pilas".

## Fillout (formularios)
1. https://build.fillout.com → **Settings → Developer → Create API key**. Cópiala en `FILLOUT_API_KEY=`.
2. XaIA puede **listar tus formularios y leerte las respuestas** ("¿cuántas respuestas tiene mi encuesta?").
3. Ojo: la API de Fillout **no permite crear formularios**. Si le pides crear uno, XaIA te abre el editor de Fillout.

## Telegram {#telegram}
Para hablar con XaIA desde Telegram, aunque estés fuera de casa (el móvil con Termux tiene que tener internet).
1. En Telegram habla con **@BotFather** → `/newbot` → ponle nombre → copia el token en `TELEGRAM_BOT_TOKEN=`.
2. Escríbele "hola" a tu bot. En Termux: `python ~/mi_app/termux/telegram_bot.py --id`
   y copia el número en `TELEGRAM_CHAT_ID=`.
3. Con XaIA arrancada, en otra sesión de Termux: `python ~/mi_app/termux/telegram_bot.py`
4. Ya puedes escribirle o mandarle **notas de voz**. Si necesita permiso, te pone botones Sí / No.
   El bot **solo responde a tu chat**.

## Home Assistant (casa inteligente) {#home-assistant}
Solo si tienes Home Assistant en casa.
1. `HA_URL=` la dirección de tu Home Assistant, p. ej. `http://192.168.1.50:8123`.
2. En Home Assistant: tu **Perfil → Seguridad → Tokens de acceso de larga duración → Crear**. Cópialo en `HA_TOKEN=`.
3. Prueba: "¿cómo están las luces?" y "enciende la luz del salón" (esta pide permiso).

## OpenCode (programar desde el móvil)
1. `bash ~/mi_app/termux/instalar_opencode.sh`
2. Ejecuta `opencode` una vez y conecta un modelo con `/connect` (vale tu clave gratis de Groq u OpenRouter).
3. En `.env`: `OPENCODE_DIR=~/proyectos` (la única carpeta donde podrá escribir).
4. Prueba: "programa un script que ordene mis fotos por fecha". Te pedirá permiso antes.

> Si OpenCode no arranca en tu Termux, el script te explica el plan B (Debian dentro de Termux).

## Claude Code (programar con tu Claude Pro)
Claude Code es el agente de programación de Anthropic. **Usa tu suscripción Claude Pro**,
así que no gasta API ni los 50 € de OpenAI (sí cuenta para tu límite de uso de Claude Pro).
1. `bash ~/mi_app/termux/instalar_claude_code.sh`
   (instala un Ubuntu ligero dentro de Termux y Claude Code con el instalador oficial; tarda unos minutos).
2. Inicia sesión una vez:
   ```
   proot-distro login ubuntu --termux-home
   claude
   ```
   Elige **Claude account**, abre el enlace, acepta, y luego escribe `/exit` y `exit`.
3. En `.env`: `CLAUDE_CODE_DIR=~/proyectos` (la única carpeta donde podrá escribir).
4. Prueba: "con Claude Code, crea una página web de mi tarjeta de visita". Te pedirá permiso antes.

---

## Enlaces (sin API)
Estas no tienen API pública, así que XaIA **te las abre** en el móvil:
- **Pomelli** (Google Labs): crea contenido de marketing con tu marca. "Abre Pomelli".
- **Canva**: diseños para redes. "Abre Canva".
- **Google Antigravity**: el editor de código con IA de Google. Es para el **ordenador**
  (Windows, Mac o Linux), no para el móvil. "Abre Antigravity" te da el enlace de descarga.
- **Google Vids**: crear vídeos con IA (guion, voz, clips). "Abre Google Vids".
  Tus vídeos de Vids se guardan en Drive, así que con Google conectado XaIA también los encuentra
  ("busca en mi Drive el vídeo de la presentación").
- **SSSInstagram**: descargar reels y fotos. "Abre SSSInstagram" y pega el enlace del reel.
  Úsalo solo con tu propio contenido o con permiso del autor: descargar contenido ajeno va contra las normas de Instagram.

## Para la app (técnico)
- `GET /tools`: lista de herramientas y cuáles tienen clave (nunca muestra claves).
- `POST /tools/run` `{tool, action, args, approve}`: ejecuta una acción directamente.
- `POST /tts` `{text}`: texto a audio con ElevenLabs.
- `POST /transcribe` (archivo `audio`): voz a texto con Whisper en Groq.
- `POST /chat` acepta `run_tool` para repetir una acción ya autorizada y `use_tools: false` para no usar herramientas.
