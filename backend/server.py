from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import requests
import sqlite3

app = Flask(__name__)
CORS(app)

# Archivo donde XaIA guardará su memoria
DB_NAME = "xaia_memory.db"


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

    conn.commit()
    conn.close()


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


# Creamos la base de datos al iniciar XaIA
init_db()


@app.route("/")
def home():

    return jsonify({
        "status": "ok",
        "name": "XaIA CORE",
        "message": "XaIA CORE está funcionando",
        "memory_messages": get_memory_count()
    })


def save_important_memory(user_message):

    text = user_message.lower()

    if "recuerda" in text or "recuérdalo" in text:
        save_memory(user_message)
        return True

    return False
xaia_activa = True

@app.route("/status", methods=["GET"])
def status():
    return jsonify({"active": xaia_activa})

@app.route("/power", methods=["POST"])
def power():
    global xaia_activa
    data = request.get_json() or {}
    xaia_activa = bool(data.get("active", True))
    return jsonify({"status": "ok", "active": xaia_activa})


@app.route("/chat", methods=["POST"])
def chat():
    if not xaia_activa:
        return jsonify({"error": "XaIA está apagada"}), 503


    api_key = os.environ.get("OPENAI_API_KEY")

    if not api_key:
        return jsonify({
            "error": "OPENAI_API_KEY no está configurada"
        }), 500

    data = request.get_json()

    if not data or "message" not in data:
        return jsonify({
            "error": "No se recibió ningún mensaje"
        }), 400

    user_message = data["message"]
    save_important_memory(user_message)

    # Guardamos el mensaje del usuario en SQLite
    save_message("user", user_message)

    # Recuperamos los últimos mensajes guardados
    recent_messages = get_recent_messages(20)
    memories = get_memories(20)

    memory_text = "\n".join(
        f"- {memory}"
        for memory in memories
    )

    messages = [
        {
            "role": "system",
            "content": (
                "Eres XaIA CORE, un asistente personal de inteligencia "
                "artificial. Responde en español de forma clara, amable "
                "y útil. Utiliza el contexto guardado para recordar "
                "información de conversaciones anteriores."
                "\n\nMEMORIAS IMPORTANTES DEL USUARIO:\n"
                f"{memory_text}"

            )
        }
    ] + recent_messages

    try:

        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "gpt-5.6-luna",
                "messages": messages
            },
            timeout=60
        )

        response.raise_for_status()

        result = response.json()

        ai_reply = result["choices"][0]["message"]["content"]

        # Guardamos también la respuesta de XaIA
        save_message("assistant", ai_reply)

        return jsonify({
            "status": "ok",
            "reply": ai_reply, "response": ai_reply, "message": ai_reply,
            "memory_messages": get_memory_count()
        })

    except requests.exceptions.RequestException as error:

        return jsonify({
            "error": "Error conectando con OpenAI",
            "details": str(error)
        }), 500


@app.route("/vision", methods=["POST"])
def vision():
    """
    Recibe una imagen en Base64 y pide a un modelo con visión
    que describa/analice lo que aparece.
    """
    if not xaia_activa:
        return jsonify({"error": "XaIA está apagada"}), 503

    api_key = os.environ.get("OPENAI_API_KEY")

    if not api_key:
        return jsonify({
            "error": "OPENAI_API_KEY no está configurada"
        }), 500

    data = request.get_json(silent=True) or {}

    image = data.get("image")
    question = data.get(
        "question",
        "Analiza esta imagen. Describe claramente qué aparece y señala los detalles importantes."
    )

    if not image:
        return jsonify({
            "error": "No se recibió ninguna imagen"
        }), 400

    # Aceptamos tanto una imagen Base64 pura como un data URL.
    if image.startswith("data:image/"):
        image_url = image
    else:
        image_url = f"data:image/jpeg;base64,{image}"

    try:
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "gpt-4o",
                "messages": [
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
                            {
                                "type": "text",
                                "text": question
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": image_url
                                }
                            }
                        ]
                    }
                ],
                "max_tokens": 700
            },
            timeout=90
        )

        response.raise_for_status()

        result = response.json()
        ai_reply = result["choices"][0]["message"]["content"]

        return jsonify({
            "status": "ok",
            "reply": ai_reply,
            "response": ai_reply,
            "message": ai_reply
        })

    except requests.exceptions.RequestException as error:
        details = str(error)

        try:
            details = response.text
        except Exception:
            pass

        return jsonify({
            "error": "Error analizando la imagen",
            "details": details
        }), 500

    except Exception as error:
        return jsonify({
            "error": "Error procesando la imagen",
            "details": str(error)
        }), 500


if __name__ == "__main__":

    print("🤖 XaIA CORE iniciándose...")
    print("🧠 Cerebro: GPT-5.6 Luna")
    print("💾 Memoria: SQLite persistente")
    print("🌐 Backend: http://localhost:5000")

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )

