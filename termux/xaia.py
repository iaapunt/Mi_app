#!/data/data/com.termux/files/usr/bin/python
"""
Ayudante para los widgets de Termux. Habla con XaIA CORE (127.0.0.1:5000).

  python xaia.py estado          -> ¿está XaIA encendida?
  python xaia.py encender        -> activa XaIA
  python xaia.py parar           -> pausa XaIA (el servidor sigue abierto)
  python xaia.py preguntar TEXTO -> pregunta en modo Auto (gratis primero)

Nunca autoriza gasto de pago: si hace falta, te avisa para que lo hagas en la app.
"""
import json
import sys
import urllib.request

API = "http://127.0.0.1:5000"


def call(path, body=None, timeout=10):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        API + path, data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if body is not None else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:
            return {"error": f"HTTP {e.code}"}


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    try:
        if cmd == "estado":
            s = call("/status")
            u = call("/usage")
            ias = [p["label"] for p in call("/providers")["providers"] if p["configured"]]
            print(("🟢 XaIA ACTIVA" if s.get("active") else "🔴 XaIA PAUSADA")
                  + f" · IAs: {', '.join(ias) or 'ninguna'}"
                  + f" · Hoy: {u.get('free_tokens', 0)} tokens gratis,"
                  + f" {u.get('paid_tokens', 0)} de pago")
        elif cmd in ("encender", "parar"):
            s = call("/power", {"active": cmd == "encender"})
            print("🟢 XaIA ACTIVA" if s.get("active") else "🔴 XaIA PAUSADA")
        elif cmd == "preguntar":
            text = " ".join(sys.argv[2:]).strip()
            if not text:
                print("No te he entendido.")
                return 1
            r = call("/chat", {"message": text, "provider": "auto"}, timeout=120)
            if r.get("needs_approval"):
                print(f"{r.get('reason')} Abre XaIA para autorizarlo.")
            else:
                print(r.get("reply") or r.get("error") or "Sin respuesta.")
        else:
            print(__doc__)
            return 2
    except OSError:
        print("⚠️ XaIA CORE no está en marcha. Pulsa el widget Arrancar.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
