#!/data/data/com.termux/files/usr/bin/bash
# Instala OpenCode (agente de programación) en Termux.
# Ejecuta: bash ~/mi_app/termux/instalar_opencode.sh
set -e
pkg install -y nodejs git >/dev/null
npm install -g opencode-ai
mkdir -p "$HOME/proyectos"
echo
if command -v opencode >/dev/null && opencode --version >/dev/null 2>&1; then
  echo "✅ OpenCode instalado: $(opencode --version)"
else
  echo "⚠️ OpenCode se instaló pero no arranca en este Termux."
  echo "   Plan B (más pesado): pkg install proot-distro && proot-distro install debian"
  echo "   y dentro de Debian: curl -fsSL https://opencode.ai/install | bash"
  exit 1
fi
echo
echo "Siguientes pasos:"
echo "1. Ejecuta 'opencode' una vez y conecta un modelo (/connect)."
echo "   Gratis: usa tu clave de Groq u OpenRouter, o los modelos gratis de OpenCode Zen."
echo "2. En backend/.env pon: OPENCODE_DIR=~/proyectos"
echo "3. Reinicia XaIA. Cuando le pidas programar, te pedirá permiso antes."
