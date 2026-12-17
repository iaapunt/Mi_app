# XaIA · Tu asistente personal inteligente

## Cómo funciona el equipo de IAs
- **Modo Auto (gratis primero):** XaIA prueba Gemini → Groq → Mistral → OpenRouter.
  Si ninguna gratuita puede, **te pide permiso** antes de usar ChatGPT u otra de pago.
- **Modo CEO + equipo:** todas las IAs gratuitas responden a la vez y el CEO une lo mejor.
- **Pedir una IA:** elígela en el selector o escribe "pregúntale a gemini …".
- **Gasto:** Herramientas → "Gasto de hoy" muestra los tokens de cada IA.

## Herramientas (fotos, voz, Google, Notion, Telegram, casa...)
XaIA usa herramientas cuando se lo pides con normalidad: "búscame fotos de playa",
"¿qué tengo mañana?", "apaga la luz". **Lo que solo lee lo hace sola; lo que envía,
crea o cambia algo te pide permiso antes.** Guía paso a paso de cada clave:
[docs/HERRAMIENTAS.md](docs/HERRAMIENTAS.md).

## Instalar en el móvil (Termux)
```
cd ~/mi_app && git pull
pip install flask flask-cors requests
cp -n backend/.env.example backend/.env
nano backend/.env        # pega tus claves; Ctrl+O, Enter, Ctrl+X
bash termux/instalar_widgets.sh
```
Opcional: `python termux/google_login.py` (Google), `python termux/telegram_bot.py` (Telegram),
`bash termux/instalar_opencode.sh` (OpenCode), `bash termux/instalar_claude_code.sh` (Claude Code).
Abre XaIA en Chrome: http://127.0.0.1:5000

## Widgets (Termux:Widget, desde F-Droid)
Arrancar · Parar (pausa) · Estado · Hablar.

## Seguridad
- `backend/.env` y `xaia_memory.db` nunca se suben a GitHub.
- Por defecto XaIA solo escucha en este móvil (127.0.0.1).
- Gemini y OpenRouter (gratis) no reciben tus memorias privadas.
