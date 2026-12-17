#!/data/data/com.termux/files/usr/bin/bash
# Muestra si XaIA está activa, qué IAs tiene y el gasto de hoy.
MSG="$(python "$HOME/mi_app/termux/xaia.py" estado 2>&1)"
termux-notification --id xaia --title "XaIA · Estado" --content "$MSG" 2>/dev/null || echo "$MSG"
