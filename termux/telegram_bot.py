#!/data/data/com.termux/files/usr/bin/python
"""
Habla con XaIA desde Telegram (texto o notas de voz).

1. En Telegram, habla con @BotFather → /newbot → copia el token en
   backend/.env como TELEGRAM_BOT_TOKEN.
2. Escribe cualquier cosa a tu bot y ejecuta:
       python ~/mi_app/termux/telegram_bot.py --id
   Copia el número que sale en TELEGRAM_CHAT_ID.
3. Con XaIA encendida, deja el bot funcionando:
       python ~/mi_app/termux/telegram_bot.py

Seguridad: el bot SOLO responde a tu chat (TELEGRAM_CHAT_ID).
Si XaIA necesita permiso (gastar crédito o enviar algo), te pone botones Sí / No.
"""
import os
import sys
import time
import uuid
from pathlib import Path

import requests

ENV = Path(__file__).resolve().parent.parent / "backend" / ".env"
if ENV.exists():
    for _line in ENV.read_text(encoding="utf-8").splitlines():
        if "=" in _line and not _line.strip().startswith("#"):
            _k, _v = _line.split("=", 1)
            _v = _v.split(" #", 1)[0].strip().strip('"').strip("'")
            if _k.strip() and _v:
                os.environ.setdefault(_k.strip(), _v)

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
API = "http://127.0.0.1:" + os.environ.get("XAIA_PORT", "5000")
TG = f"https://api.telegram.org/bot{TOKEN}"

pending = {}  # id del botón -> petición que espera tu Sí


def tg(method, **body):
    r = requests.post(f"{TG}/{method}", json=body, timeout=70)
    return r.json()


def send(text, buttons=None):
    body = {"chat_id": CHAT_ID, "text": str(text)[:4000]}
    if buttons:
        body["reply_markup"] = {"inline_keyboard": [buttons]}
    tg("sendMessage", **body)


def ask_xaia(payload):
    try:
        r = requests.post(API + "/chat", json=payload, timeout=180)
        return r.json()
    except requests.exceptions.RequestException:
        return {"error": "No puedo conectar con XaIA. ¿Está arrancada?"}


def handle_reply(data, payload):
    if data.get("needs_tool_approval") or data.get("needs_approval"):
        key = uuid.uuid4().hex[:12]
        retry = dict(payload)
        if data.get("needs_tool_approval"):
            retry["run_tool"] = {"tool": data["tool"], "action": data["action"], "args": data["args"]}
            title = "🔧 " + data.get("tool_label", "")
        else:
            retry["approve_paid"] = True
            retry["provider"] = data["provider"]
            title = "💳 " + data.get("provider_label", "")
        pending[key] = retry
        send(f"{title}\n{data.get('reason', '')}\n¿Lo hago?",
             [{"text": "✅ Sí", "callback_data": "si:" + key},
              {"text": "❌ No", "callback_data": "no:" + key}])
        return
    if data.get("reply"):
        text = data["reply"]
        for m in data.get("media") or []:
            url = m["url"]
            if url.startswith("/"):
                continue  # los audios locales no se pueden enviar como enlace
            text += f"\n{url}"
        send(text)
    else:
        send("🛑 " + str(data.get("error", "XaIA no ha respondido.")))


def transcribe_voice(file_id):
    info = tg("getFile", file_id=file_id)
    path = info.get("result", {}).get("file_path")
    if not path:
        return None
    audio = requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{path}", timeout=60).content
    r = requests.post(API + "/transcribe", files={"audio": ("nota.ogg", audio)}, timeout=120)
    return r.json().get("text")


def main():
    if not TOKEN:
        print("❌ Falta TELEGRAM_BOT_TOKEN en backend/.env")
        return 1

    if "--id" in sys.argv:
        updates = tg("getUpdates").get("result", [])
        ids = {u["message"]["chat"]["id"] for u in updates if "message" in u}
        print("Tu TELEGRAM_CHAT_ID es: " + (", ".join(map(str, ids)) or
              "(ninguno: escribe primero algo a tu bot)"))
        return 0

    if not CHAT_ID:
        print("❌ Falta TELEGRAM_CHAT_ID. Ejecuta: python termux/telegram_bot.py --id")
        return 1

    print("🤖 Bot de Telegram de XaIA funcionando. Ctrl+C para parar.")
    offset = None
    while True:
        try:
            updates = tg("getUpdates", timeout=60, offset=offset).get("result", [])
        except requests.exceptions.RequestException:
            time.sleep(5)
            continue
        for u in updates:
            offset = u["update_id"] + 1

            cb = u.get("callback_query")
            if cb:
                tg("answerCallbackQuery", callback_query_id=cb["id"])
                if str(cb["message"]["chat"]["id"]) != CHAT_ID:
                    continue
                answer, key = cb.get("data", ":").split(":", 1)
                payload = pending.pop(key, None)
                if not payload:
                    send("Esa petición ya no está pendiente.")
                elif answer == "si":
                    handle_reply(ask_xaia(payload), payload)
                else:
                    send("👍 Vale, no hago nada.")
                continue

            msg = u.get("message")
            if not msg or str(msg["chat"]["id"]) != CHAT_ID:
                continue  # solo tú puedes usar tu XaIA
            text = msg.get("text")
            if not text and msg.get("voice"):
                text = transcribe_voice(msg["voice"]["file_id"])
                if text:
                    send(f"🎙️ He entendido: {text}")
            if not text:
                send("Solo entiendo texto y notas de voz.")
                continue
            payload = {"message": text, "provider": "auto"}
            handle_reply(ask_xaia(payload), payload)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n👋 Bot parado.")
