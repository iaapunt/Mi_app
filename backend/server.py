from flask import Flask, request, jsonify, send_from_directory, abort
from flask_cors import CORS
import os
import sqlite3
from pathlib import Path

# -------------------------------------------------
# RUTAS Y CLAVES
# -------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parent
APP_DIR = BACKEND_DIR.parent


def load_env_file(path):
    """
    Lee backend/.env (CLAVE=valor) y lo pasa a variables de entorno.
    Las variables que ya existan (por ejemplo con export) tienen prioridad.
    El archivo .env NUNCA se sube a GitHub (.gitignore).
    """
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.split(" #", 1)[0].strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


load_env_file(BACKEND_DIR / ".env")

import ai_router  # noqa: E402  (después de cargar .env)
import tools  # noqa: E402

app = Flask(__name__)

# Solo estas webs pueden hablar con XaIA CORE.
CORS(app, origins=[
    "http://127.0.0.1:5000",
    "http://localhost:5000",
    "https://iaapunt.github.io",
])

# Archivo donde XaIA guardará su memoria.
# Siempre junto a server.py, aunque arranques desde otra carpeta.
DB_NAME = str(BACKEND_DIR / "xaia_memory.db")


def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():

    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Si la tabla ya existe no se toca: tus memorias se conservan.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Contabilidad de tokens: cuánto gasta cada IA.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provider TEXT NOT NULL,
            model TEXT,
            free INTEGER NOT NULL,
            prompt_tokens INTEGER NOT NULL DEFAULT 0,
            completion_tokens INTEGER NOT NULL DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


def record_usage(provider, model, prompt_tokens, completion_tokens):

    conn = get_db_connection()

    conn.execute(
        """
        INSERT INTO usage (provider, model, free, prompt_tokens, completion_tokens)
        VALUES (?, ?, ?, ?, ?)
        """,
        (provider, model, int(ai_router.is_free(provider)),
         prompt_tokens, completion_tokens)
    )

    conn.commit()
    conn.close()


def usage_today():

    conn = get_db_connection()

    rows = conn.execute(
        """
        SELECT provider, free,
               COUNT(*) AS calls,
               SUM(prompt_tokens + completion_tokens) AS tokens
        FROM usage
        WHERE date(created_at, 'localtime') = date('now', 'localtime')
        GROUP BY provider, free
        ORDER BY tokens DESC
        """
    ).fetchall()

    conn.close()

    return [dict(row) for row in rows]


def paid_tokens_today():
    return sum(r["tokens"] or 0 for r in usage_today() if not r["free"])


def save_message(role, content):

    conn = get_db_connection()

    conn.execute(
        "INSERT INTO messages (role, content) VALUES (?, ?)",
        (role, content)
    )

    conn.commit()
    conn.close()


def get_recent_messages(limit=20):

    conn = get_db_connection()

    rows = conn.execute(
        """
        SELECT role, content
        FROM messages
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,)
    ).fetchall()

    conn.close()

    # Como hemos leído desde el mensaje más reciente,
    # invertimos el orden para enviarlos correctamente a la IA.
    return [
        {
            "role": row["role"],
            "content": row["content"]
        }
        for row in reversed(rows)
    ]


def get_memory_count():

    conn = get_db_connection()

    count = conn.execute(
        "SELECT COUNT(*) FROM messages"
    ).fetchone()[0]

    conn.close()

    return count


def save_memory(memory):

    conn = get_db_connection()

    conn.execute(
        "INSERT INTO memories (memory) VALUES (?)",
        (memory,)
    )

    conn.commit()
    conn.close()


def get_memories(limit=20):

    conn = get_db_connection()

    rows = conn.execute(
        """
        SELECT memory
        FROM memories
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,)
    ).fetchall()

    conn.close()

    return [row["memory"] for row in reversed(rows)]


def save_important_memory(user_message):

    text = user_message.lower()

    if "recuerda" in text or "recuérdalo" in text:
        save_memory(user_message)
        return True

    return False


# Creamos la base de datos al iniciar XaIA
init_db()

# El agente usa estas funciones para apuntar y vigilar el gasto.
ai_router.record_usage = record_usage
ai_router.paid_tokens_today = paid_tokens_today


# -------------------------------------------------
# INTERFAZ (la misma app, servida por XaIA CORE)
# Abre en el móvil: http://127.0.0.1:5000
# -------------------------------------------------

@app.route("/")
def home():
    return send_from_directory(APP_DIR, "index.html")


@app.route("/manifest.json")
def manifest():
    return send_from_directory(APP_DIR, "manifest.json")


@app.route("/service-worker.js")
def service_worker():
    return send_from_directory(APP_DIR, "service-worker.js")


@app.route("/icons/<path:filename>")
def icons(filename):
    if not filename.endswith(".png"):
        abort(404)
    return send_from_directory(APP_DIR / "icons", filename)


@app.route("/media/<path:filename>")
def media(filename):
    """Audios creados por XaIA (ElevenLabs)."""
    if "/" in filename or not filename.endswith(".mp3"):
        abort(404)
    return send_from_directory(tools.MEDIA_DIR, filename)


@app.route("/info")
def info():

    return jsonify({
        "status": "ok",
        "name": "XaIA CORE",
        "message": "XaIA CORE está funcionando",
        "memory_messages": get_memory_count()
    })


# -------------------------------------------------
# ESTADO Y ENCENDIDO
# -------------------------------------------------

xaia_activa = True


@app.route("/status", methods=["GET"])
def status():
    return jsonify({"active": xaia_activa})


@app.route("/power", methods=["POST"])
def power():
    global xaia_activa
    data = request.get_json(silent=True) or {}
    xaia_activa = bool(data.get("active", True))
    return jsonify({"status": "ok", "active": xaia_activa})


@app.route("/usage", methods=["GET"])
def usage():
    """Gasto de tokens de hoy, por IA."""
    rows = usage_today()
    for row in rows:
        row["label"] = ai_router.PROVIDERS.get(row["provider"], {}).get("label", row["provider"])
        row["free"] = bool(row["free"])
    return jsonify({
        "today": rows,
        "free_tokens": sum(r["tokens"] or 0 for r in rows if r["free"]),
        "paid_tokens": sum(r["tokens"] or 0 for r in rows if not r["free"]),
        "paid_auto_limit": ai_router.auto_paid_tokens()
    })


@app.route("/providers", methods=["GET"])
def providers():
    """Qué IAs hay y cuáles tienen clave. Nunca muestra las claves."""
    return jsonify({"providers": ai_router.list_providers()})


# -------------------------------------------------
# HERRAMIENTAS (Pexels, ElevenLabs, Google, Notion, Telegram...)
# -------------------------------------------------

@app.route("/tools", methods=["GET"])
def tools_list():
    """Qué herramientas hay y cuáles tienen clave. Nunca muestra las claves."""
    return jsonify({"tools": tools.list_tools()})


def tool_approval_json(need, message=None):
    return {
        "needs_tool_approval": True,
        "tool": need.tool,
        "action": need.action,
        "args": need.args,
        "tool_label": tools.TOOLS[need.tool]["label"],
        "reason": need.summary,
        "message": message,
    }


@app.route("/tools/run", methods=["POST"])
def tools_run():
    """Ejecuta una herramienta. Las que cambian algo necesitan "approve": true."""
    if not xaia_activa:
        return jsonify({"error": "XaIA está apagada"}), 503
    data = request.get_json(silent=True) or {}
    try:
        result = tools.run(str(data.get("tool", "")), str(data.get("action", "")),
                           data.get("args") or {}, approved=data.get("approve") is True)
    except tools.NeedsToolApproval as need:
        return jsonify(tool_approval_json(need))
    except tools.ToolError as error:
        return jsonify({"error": str(error)}), 502
    return jsonify({"status": "ok", **result})


@app.route("/tts", methods=["POST"])
def tts():
    """Texto -> audio con ElevenLabs."""
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()
    if not text:
        return jsonify({"error": "No hay texto"}), 400
    try:
        result = tools.run("elevenlabs", "hablar", {"texto": text})
    except tools.ToolError as error:
        return jsonify({"error": str(error)}), 502
    return jsonify({"status": "ok", "audio": result["media"][0]["url"]})


@app.route("/transcribe", methods=["POST"])
def transcribe():
    """Audio -> texto con Whisper en Groq (gratis). Archivo en el campo "audio"."""
    if not tools.configured("whisper"):
        return jsonify({"error": "Falta GROQ_API_KEY en backend/.env"}), 400
    upload = request.files.get("audio")
    if not upload:
        return jsonify({"error": "No se recibió audio"}), 400
    audio = upload.read(25_000_000)
    try:
        text = tools.transcribe(audio, upload.filename or "audio.webm")
    except Exception as error:
        return jsonify({"error": f"Whisper ha fallado ({type(error).__name__})"}), 502
    return jsonify({"status": "ok", "text": text})


# -------------------------------------------------
# CHAT (con el agente CEO que controla las IAs)
# -------------------------------------------------

SYSTEM_PROMPT = (
    "Eres XaIA CORE, un asistente personal de inteligencia "
    "artificial. Responde en español de forma clara, amable "
    "y útil. Utiliza el contexto guardado para recordar "
    "información de conversaciones anteriores."
)


@app.route("/chat", methods=["POST"])
def chat():
    if not xaia_activa:
        return jsonify({"error": "XaIA está apagada"}), 503

    data = request.get_json(silent=True)

    if not data or not str(data.get("message", "")).strip():
        return jsonify({
            "error": "No se recibió ningún mensaje"
        }), 400

    user_message = str(data["message"]).strip()[:8000]

    # Modo: "auto" (gratis primero), "team" (CEO + equipo) o una IA concreta.
    # También vale escribir "pregúntale a gemini ..." al principio.
    mode = (data.get("provider") or data.get("mode") or "auto").strip().lower()
    provider = None if mode in ("auto", "team") else mode
    from_text, clean_message = ai_router.pick_from_text(user_message)
    if from_text:
        provider, mode = from_text, from_text
        user_message = clean_message

    # Solo es True cuando pulsas "Autorizar" en la app.
    approve_paid = data.get("approve_paid") is True

    # Historial + el mensaje nuevo (se guarda cuando haya respuesta,
    # así no se duplica si hay que pedir permiso).
    recent_messages = get_recent_messages(19) + [
        {"role": "user", "content": user_message}
    ]
    memories = get_memories(20)

    # ---- Herramientas: el CEO decide si hace falta una ----
    # "run_tool" llega cuando pulsas "Autorizar" en una acción que cambia algo.
    tool_result = None
    pending = data.get("run_tool") if isinstance(data.get("run_tool"), dict) else None
    try:
        if pending:
            tool_result = tools.run(str(pending.get("tool", "")), str(pending.get("action", "")),
                                    pending.get("args") or {}, approved=True)
        elif data.get("use_tools", True) is not False:
            def planner_ask(build):
                # El planificador solo usa IAs gratuitas y nunca ve tus memorias.
                text, _ = ai_router.ask(lambda private_ok: build(False), timeout=30)
                return text
            chosen = tools.plan(user_message, planner_ask)
            if chosen:
                tool_result = tools.run(chosen["tool"], chosen["action"], chosen["args"])
    except tools.NeedsToolApproval as need:
        return jsonify(tool_approval_json(need, user_message))
    except tools.ToolError as error:
        tool_result = {"text": f"(La herramienta falló: {error})", "media": [],
                       "label": "herramienta", "private": False, "tool": None}

    def build_messages(private_ok):
        system = SYSTEM_PROMPT
        if private_ok and memories:
            memory_text = "\n".join(f"- {m}" for m in memories)
            system += "\n\nMEMORIAS IMPORTANTES DEL USUARIO:\n" + memory_text
        if tool_result and (private_ok or not tool_result["private"]):
            system += (
                f"\n\nRESULTADO DE LA HERRAMIENTA {tool_result['label']} "
                "(úsalo para responder; si hay fotos, vídeos o audio la app ya los "
                "muestra, no copies los enlaces):\n" + tool_result["text"][:12000])
        return [{"role": "system", "content": system}] + recent_messages

    # Si la herramienta trae datos tuyos (correo, agenda...), solo responden
    # IAs que no guardan datos.
    only = None
    if tool_result and tool_result["private"]:
        only = [n for n, p in ai_router.PROVIDERS.items() if p["private_ok"]]

    team_members = None
    try:
        if mode == "team" and not provider and not only:
            ai_reply, team_members, used = ai_router.team(build_messages, user_message)
        else:
            ai_reply, used = ai_router.ask(
                build_messages, provider=provider, allow_paid=approve_paid, only=only)
    except ai_router.NeedsApproval as need:
        return jsonify({
            "needs_approval": True,
            "provider": need.provider,
            "provider_label": ai_router.PROVIDERS[need.provider]["label"],
            "reason": need.reason,
            "attempts": need.attempts
        })
    except ai_router.RouterError as error:
        return jsonify({
            "error": str(error),
            "attempts": error.attempts
        }), 502

    save_important_memory(user_message)
    save_message("user", user_message)
    save_message("assistant", ai_reply)

    return jsonify({
        "status": "ok",
        "reply": ai_reply, "response": ai_reply, "message": ai_reply,
        "provider": used,
        "provider_label": ai_router.PROVIDERS[used]["label"],
        "free": ai_router.is_free(used),
        "team": [ai_router.PROVIDERS[n]["label"] for n in team_members] if team_members else None,
        "tool": tool_result.get("label") if tool_result and tool_result.get("tool") else None,
        "media": tool_result["media"] if tool_result else [],
        "memory_messages": get_memory_count()
    })


# -------------------------------------------------
# VISIÓN (Gemini gratis; OpenAI solo con tu permiso)
# -------------------------------------------------

# Gemini (gratis) primero; OpenAI solo con tu permiso.
VISION_PROVIDERS = ["gemini", "openai"]


@app.route("/vision", methods=["POST"])
def vision():
    """
    Recibe una imagen en Base64 y pide a un modelo con visión
    que describa/analice lo que aparece.
    """
    if not xaia_activa:
        return jsonify({"error": "XaIA está apagada"}), 503

    data = request.get_json(silent=True) or {}

    image = data.get("image")
    question = data.get(
        "question",
        "Analiza esta imagen. Describe claramente qué aparece y señala los detalles importantes."
    )

    if not image or not isinstance(image, str):
        return jsonify({
            "error": "No se recibió ninguna imagen"
        }), 400

    if len(image) > 12_000_000:
        return jsonify({"error": "La imagen es demasiado grande"}), 413

    # Aceptamos tanto una imagen Base64 pura como un data URL.
    if image.startswith("data:image/"):
        image_url = image
    else:
        image_url = f"data:image/jpeg;base64,{image}"

    messages = [
        {
            "role": "system",
            "content": (
                "Eres XaIA CORE, el asistente personal de Xavi. "
                "Analiza imágenes de forma clara, natural y directa. "
                "No inventes detalles que no puedas ver. "
                "Explica las cosas de manera sencilla y evita respuestas "
                "innecesariamente largas."
            )
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": str(question)[:2000]},
                {"type": "image_url", "image_url": {"url": image_url}}
            ]
        }
    ]

    try:
        ai_reply, used = ai_router.ask(
            lambda private_ok: messages,
            only=VISION_PROVIDERS,
            allow_paid=data.get("approve_paid") is True,
            models={"openai": os.environ.get("OPENAI_VISION_MODEL", "gpt-4o")},
            timeout=90,
        )
    except ai_router.NeedsApproval as need:
        return jsonify({
            "needs_approval": True,
            "provider": need.provider,
            "provider_label": ai_router.PROVIDERS[need.provider]["label"],
            "reason": need.reason,
            "attempts": need.attempts
        })
    except ai_router.RouterError as error:
        return jsonify({
            "error": "Error analizando la imagen: " + str(error),
            "attempts": error.attempts
        }), 502

    return jsonify({
        "status": "ok",
        "reply": ai_reply,
        "response": ai_reply,
        "message": ai_reply,
        "provider": used
    })


if __name__ == "__main__":

    host = os.environ.get("XAIA_HOST", "127.0.0.1")
    port = int(os.environ.get("XAIA_PORT", "5000"))
    activas = [p["label"] for p in ai_router.list_providers() if p["configured"]]
    herramientas = [t["label"].split(" (")[0] for t in tools.list_tools()
                    if t["configured"] and t["needs"]]

    print("🤖 XaIA CORE iniciándose...")
    print("🧠 IAs con clave: " + (", ".join(activas) or "ninguna (revisa backend/.env)"))
    print("🧰 Herramientas: " + (", ".join(herramientas) or "solo enlaces (revisa backend/.env)"))
    print("💾 Memoria: SQLite persistente")
    print(f"🌐 Abre en el móvil: http://127.0.0.1:{port}")

    app.run(
        host=host,
        port=port,
        debug=False
    )
