#!/data/data/com.termux/files/usr/bin/bash
# Te escucha, pregunta a XaIA (IAs gratis primero) y te responde en voz alta.
termux-tts-speak -l es "Te escucho, Xavi" 2>/dev/null
TEXTO="$(termux-speech-to-text 2>/dev/null)"
if [ -z "$TEXTO" ]; then
  termux-toast "No te he oído" 2>/dev/null
  exit 0
fi
termux-toast "🤖 Pensando..." 2>/dev/null
RESP="$(python "$HOME/mi_app/termux/xaia.py" preguntar "$TEXTO" 2>&1)"
termux-notification --id xaia-chat --title "XaIA: $TEXTO" --content "$RESP" 2>/dev/null
termux-tts-speak -l es "$RESP" 2>/dev/null || echo "$RESP"
