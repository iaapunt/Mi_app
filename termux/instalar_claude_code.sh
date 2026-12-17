#!/data/data/com.termux/files/usr/bin/bash
# Instala Claude Code en el móvil con el instalador OFICIAL de Anthropic,
# dentro de un Ubuntu ligero en Termux (proot-distro). Usa tu suscripción Claude Pro.
# Ejecuta: bash ~/mi_app/termux/instalar_claude_code.sh
set -e
if [ "$(uname -m)" != "aarch64" ]; then
  echo "❌ Este móvil no es ARM64 (aarch64). No se puede instalar."
  exit 1
fi
pkg install -y proot-distro >/dev/null
proot-distro list 2>/dev/null | grep -q "ubuntu.*installed" || proot-distro install ubuntu
proot-distro login ubuntu -- bash -lc '
  apt-get update -qq && apt-get install -y -qq curl ca-certificates git >/dev/null
  curl -fsSL https://claude.ai/install.sh | bash
  grep -q ".local/bin" ~/.bashrc || echo "export PATH=\$HOME/.local/bin:\$PATH" >> ~/.bashrc
'
mkdir -p "$HOME/proyectos"
echo
echo "✅ Claude Code instalado en Ubuntu."
echo "Siguientes pasos:"
echo "1. Inicia sesión UNA vez con tu cuenta Claude Pro:"
echo "     proot-distro login ubuntu --termux-home"
echo "     claude        (elige 'Claude account', abre el enlace y acepta; luego /exit y exit)"
echo "2. En backend/.env pon: CLAUDE_CODE_DIR=~/proyectos"
echo "3. Reinicia XaIA. Cuando le pidas programar con Claude, te pedirá permiso antes."
