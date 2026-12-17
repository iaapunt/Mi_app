#!/data/data/com.termux/files/usr/bin/bash
# Arranca XaIA CORE si no está en marcha, la activa y abre la app.
APP="$HOME/mi_app"
H="python $APP/termux/xaia.py"
LOG="$HOME/xaia.log"

if ! $H estado >/dev/null 2>&1; then
  # No hay nada escuchando: arrancamos el servidor en segundo plano.
  cd "$APP/backend" && nohup python server.py >"$LOG" 2>&1 &
  for i in $(seq 1 20); do
    sleep 1
    $H estado >/dev/null 2>&1 && break
  done
fi

MSG="$($H encender 2>&1)"
if ! $H estado >/dev/null 2>&1; then
  MSG="⚠️ XaIA no ha arrancado. Mira ~/xaia.log"
fi

termux-notification --id xaia --title "XaIA" --content "$MSG" 2>/dev/null || echo "$MSG"
termux-open-url "http://127.0.0.1:5000" 2>/dev/null
