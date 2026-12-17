#!/data/data/com.termux/files/usr/bin/bash
# Pausa XaIA (deja de responder y no gasta nada). Vuelve con Arrancar.
MSG="$(python "$HOME/mi_app/termux/xaia.py" parar 2>&1)"
termux-notification --id xaia --title "XaIA" --content "$MSG" 2>/dev/null || echo "$MSG"
