#!/data/data/com.termux/files/usr/bin/python
"""
Conecta XaIA con tu cuenta de Google (Drive, Calendar y Gmail). Se hace UNA vez.

Antes: pon GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET en backend/.env
(cómo conseguirlos: docs/HERRAMIENTAS.md, apartado Google).

    python ~/mi_app/termux/google_login.py

Se abre Chrome, eliges tu cuenta y aceptas. El script guarda
GOOGLE_REFRESH_TOKEN en backend/.env. No compartas ese archivo.
"""
import http.server
import json
import secrets
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ENV = Path(__file__).resolve().parent.parent / "backend" / ".env"
PORT = 8765
REDIRECT = f"http://127.0.0.1:{PORT}"
SCOPES = " ".join([
    "https://www.googleapis.com/auth/drive.readonly",   # buscar y leer tus archivos
    "https://www.googleapis.com/auth/drive.file",       # guardar archivos nuevos
    "https://www.googleapis.com/auth/calendar.events",  # leer y crear eventos
    "https://www.googleapis.com/auth/gmail.readonly",   # leer correos
    "https://www.googleapis.com/auth/gmail.compose",    # borradores y enviar (con tu permiso)
])


def read_env():
    values = {}
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                values[k.strip()] = v.split(" #", 1)[0].strip().strip('"').strip("'")
    return values


def save_env(key, value):
    lines = ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []
    for i, line in enumerate(lines):
        if line.strip().startswith(key + "="):
            lines[i] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ENV.chmod(0o600)


def main():
    env = read_env()
    client_id = env.get("GOOGLE_CLIENT_ID")
    client_secret = env.get("GOOGLE_CLIENT_SECRET")
    if not client_id or not client_secret:
        print("❌ Falta GOOGLE_CLIENT_ID o GOOGLE_CLIENT_SECRET en backend/.env")
        return 1

    state = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": REDIRECT, "response_type": "code",
        "scope": SCOPES, "access_type": "offline", "prompt": "consent", "state": state,
    })
    result = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == state and "code" in q:
                result["code"] = q["code"][0]
                msg = "✅ XaIA conectada con Google. Ya puedes volver a Termux."
            else:
                msg = "❌ No se pudo conectar. Vuelve a Termux."
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(f"<h2>{msg}</h2>".encode())

        def log_message(self, *args):
            pass

    print("🌐 Abriendo Google para que des permiso...")
    print("Si no se abre solo, copia este enlace en Chrome:\n" + url + "\n")
    if shutil.which("termux-open-url"):
        subprocess.run(["termux-open-url", url], check=False)

    server = http.server.HTTPServer(("127.0.0.1", PORT), Handler)
    while "code" not in result:
        server.handle_request()
    server.server_close()

    data = urllib.parse.urlencode({
        "code": result["code"], "client_id": client_id, "client_secret": client_secret,
        "redirect_uri": REDIRECT, "grant_type": "authorization_code",
    }).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", data=data, timeout=30) as r:
        token = json.loads(r.read().decode())

    if "refresh_token" not in token:
        print("❌ Google no devolvió el permiso permanente. Vuelve a intentarlo.")
        return 1
    save_env("GOOGLE_REFRESH_TOKEN", token["refresh_token"])
    print("✅ Listo. Guardado en backend/.env. Reinicia XaIA para usar Drive, Calendar y Gmail.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
