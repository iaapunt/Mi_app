#!/data/data/com.termux/files/usr/bin/bash
# Instala los botones de XaIA para Termux:Widget.
# Ejecuta: bash ~/mi_app/termux/instalar_widgets.sh
set -e
pkg install -y termux-api python >/dev/null
mkdir -p "$HOME/.shortcuts/tasks"
cp "$HOME/mi_app/termux/shortcuts/"XaIA-*.sh "$HOME/.shortcuts/tasks/"
chmod 700 "$HOME/.shortcuts/tasks/"XaIA-*.sh
echo "✅ Widgets instalados:"
ls "$HOME/.shortcuts/tasks/" | grep XaIA
echo "Ahora mantén pulsada la pantalla de inicio → Widgets → Termux:Widget."
