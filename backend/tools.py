"""
Herramientas externas de XaIA (las "manos" del agente CEO).

Cada herramienta tiene acciones. Cada acción tiene un nivel:
  - "leer":   buscar, consultar, abrir. XaIA la usa sola.
  - "cambiar": enviar, publicar, crear o modificar algo. XaIA te pide
               permiso ANTES, igual que con las IAs de pago.

Las claves se leen de backend/.env (nunca del código).
Una herramienta sin clave simplemente aparece como "sin configurar".

Herramientas:
  Fotos y vídeos: Pexels, Unsplash, Pixabay
  Voz:            ElevenLabs (hablar), Groq Whisper (escuchar)
  Internet:       Tavily, Brave Search
  Google:         Drive, Calendar, Gmail (una sola conexión, ver docs/HERRAMIENTAS.md)
  Notas:          Notion
  Formularios:    Fillout (leer formularios y respuestas)
  Mensajes:       Telegram
  Casa:           Home Assistant
  Programar:      OpenCode y Claude Code (escriben código en una carpeta del móvil)
  Enlaces:        Pomelli, Canva, SSSInstagram, Google Vids, Antigravity, editor de Fillout
"""

import base64
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from email.mime.text import MIMEText
from pathlib import Path

import requests

BACKEND_DIR = Path(__file__).resolve().parent
MEDIA_DIR = BACKEND_DIR / "media"

LEER = "leer"
CAMBIAR = "cambiar"

TOOLS = {}


class ToolError(Exception):
    """La herramienta no ha podido hacer lo que se le pedía."""


class NeedsToolApproval(Exception):
    """Hace falta tu permiso para una acción que cambia algo."""

    def __init__(self, tool, action, args, summary):
        super().__init__(summary)
        self.tool = tool
        self.action = action
        self.args = args
        self.summary = summary


def env(name, default=""):
    return os.environ.get(name, default).strip()


def tool(tool_id, label, needs=(), private=False, info="", link=None):
    """Registra una herramienta.
    needs: variables de .env obligatorias.
    private: sus resultados son datos tuyos (correo, agenda...) y solo se
             pasan a IAs que no guardan datos (private_ok en ai_router)."""
    TOOLS[tool_id] = {
        "label": label, "needs": list(needs), "private": private,
        "info": info, "link": link, "actions": {},
    }


def action(tool_id, name, level, description, params=None, summary=None):
    """Registra una acción. summary(args) explica en una frase qué va a hacer."""
    def register(func):
        TOOLS[tool_id]["actions"][name] = {
            "func": func, "level": level, "description": description,
            "params": params or {}, "summary": summary,
        }
        return func
    return register


def configured(tool_id):
    return all(env(n) for n in TOOLS[tool_id]["needs"])


def _get(url, **kwargs):
    kwargs.setdefault("timeout", 30)
    r = requests.get(url, **kwargs)
    r.raise_for_status()
    return r


def _post(url, **kwargs):
    kwargs.setdefault("timeout", 30)
    r = requests.post(url, **kwargs)
    r.raise_for_status()
    return r


def _n(value, default, top):
    try:
        return max(1, min(int(value), top))
    except (TypeError, ValueError):
        return default


def _save_media(data, ext):
    MEDIA_DIR.mkdir(exist_ok=True)
    name = f"{int(time.time())}_{uuid.uuid4().hex[:8]}.{ext}"
    (MEDIA_DIR / name).write_bytes(data)
    return name


def open_on_phone(url):
    """Abre un enlace en el móvil si estamos en Termux (termux-open-url)."""
    if shutil.which("termux-open-url"):
        try:
            subprocess.run(["termux-open-url", url], timeout=10, check=False)
            return True
        except Exception:
            return False
    return False


# =================================================
# FOTOS Y VÍDEOS GRATIS
# =================================================

tool("pexels", "Pexels (fotos y vídeos gratis)", needs=["PEXELS_API_KEY"],
     info="https://www.pexels.com/api/")


@action("pexels", "buscar_fotos", LEER, "Busca fotos gratis",
        {"consulta": "qué buscar (mejor en inglés)", "cantidad": "1-10"})
def pexels_fotos(consulta, cantidad=5):
    r = _get("https://api.pexels.com/v1/search",
             headers={"Authorization": env("PEXELS_API_KEY")},
             params={"query": consulta, "per_page": _n(cantidad, 5, 10), "locale": "es-ES"}).json()
    items = [{"type": "image", "url": p["src"]["large"], "link": p["url"],
              "credit": p.get("photographer", "")} for p in r.get("photos", [])]
    return {"text": f"{len(items)} fotos de Pexels para '{consulta}'.", "media": items}


@action("pexels", "buscar_videos", LEER, "Busca vídeos gratis",
        {"consulta": "qué buscar", "cantidad": "1-5"})
def pexels_videos(consulta, cantidad=3):
    r = _get("https://api.pexels.com/videos/search",
             headers={"Authorization": env("PEXELS_API_KEY")},
             params={"query": consulta, "per_page": _n(cantidad, 3, 5)}).json()
    items = []
    for v in r.get("videos", []):
        files = sorted(v.get("video_files", []), key=lambda f: f.get("width") or 0)
        mid = [f for f in files if (f.get("width") or 0) <= 1280] or files
        if mid:
            items.append({"type": "video", "url": mid[-1]["link"], "link": v["url"],
                          "credit": v.get("user", {}).get("name", "")})
    return {"text": f"{len(items)} vídeos de Pexels para '{consulta}'.", "media": items}


tool("unsplash", "Unsplash (fotos gratis)", needs=["UNSPLASH_ACCESS_KEY"],
     info="https://unsplash.com/developers")


@action("unsplash", "buscar_fotos", LEER, "Busca fotos gratis de alta calidad",
        {"consulta": "qué buscar", "cantidad": "1-10"})
def unsplash_fotos(consulta, cantidad=5):
    r = _get("https://api.unsplash.com/search/photos",
             headers={"Authorization": f"Client-ID {env('UNSPLASH_ACCESS_KEY')}"},
             params={"query": consulta, "per_page": _n(cantidad, 5, 10)}).json()
    items = [{"type": "image", "url": p["urls"]["regular"], "link": p["links"]["html"],
              "credit": p.get("user", {}).get("name", "")} for p in r.get("results", [])]
    return {"text": f"{len(items)} fotos de Unsplash para '{consulta}'.", "media": items}


tool("pixabay", "Pixabay (fotos, ilustraciones y vídeos gratis)", needs=["PIXABAY_API_KEY"],
     info="https://pixabay.com/api/docs/")


@action("pixabay", "buscar_fotos", LEER, "Busca fotos e ilustraciones gratis",
        {"consulta": "qué buscar", "cantidad": "3-10"})
def pixabay_fotos(consulta, cantidad=5):
    # Pixabay pide mínimo 3 resultados por página.
    r = _get("https://pixabay.com/api/",
             params={"key": env("PIXABAY_API_KEY"), "q": consulta, "lang": "es",
                     "per_page": max(3, _n(cantidad, 5, 10)), "safesearch": "true"}).json()
    items = [{"type": "image", "url": h["webformatURL"], "link": h["pageURL"],
              "credit": h.get("user", "")} for h in r.get("hits", [])[:_n(cantidad, 5, 10)]]
    return {"text": f"{len(items)} imágenes de Pixabay para '{consulta}'.", "media": items}


# =================================================
# VOZ
# =================================================

tool("elevenlabs", "ElevenLabs (voz realista)", needs=["ELEVENLABS_API_KEY"],
     info="https://elevenlabs.io/app/settings/api-keys")

# "George", una voz prediseñada que sirve también en el plan gratis.
DEFAULT_VOICE = "JBFqnCBsd6RMkjVDRZzb"


@action("elevenlabs", "hablar", LEER, "Convierte un texto en audio con voz realista",
        {"texto": "lo que hay que decir"})
def elevenlabs_hablar(texto, voz=None):
    texto = str(texto)[:2500]  # protege tus créditos mensuales
    voice = voz or env("ELEVENLABS_VOICE_ID") or DEFAULT_VOICE
    r = _post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
              headers={"xi-api-key": env("ELEVENLABS_API_KEY"), "Accept": "audio/mpeg"},
              json={"text": texto,
                    "model_id": env("ELEVENLABS_MODEL") or "eleven_multilingual_v2"},
              timeout=90)
    name = _save_media(r.content, "mp3")
    return {"text": "Audio creado con ElevenLabs.",
            "media": [{"type": "audio", "url": f"/media/{name}"}]}


@action("elevenlabs", "voces", LEER, "Lista las voces disponibles en tu cuenta")
def elevenlabs_voces():
    r = _get("https://api.elevenlabs.io/v1/voices",
             headers={"xi-api-key": env("ELEVENLABS_API_KEY")}).json()
    voices = [f"{v['name']} (id {v['voice_id']})" for v in r.get("voices", [])]
    return {"text": "Voces: " + ", ".join(voices[:30])}


tool("whisper", "Groq Whisper (voz a texto gratis)", needs=["GROQ_API_KEY"],
     info="https://console.groq.com/keys")


def transcribe(audio_bytes, filename="audio.webm"):
    """Pasa una grabación a texto con Whisper en Groq (gratis). La usa /transcribe."""
    r = _post("https://api.groq.com/openai/v1/audio/transcriptions",
              headers={"Authorization": f"Bearer {env('GROQ_API_KEY')}"},
              files={"file": (filename, audio_bytes)},
              data={"model": env("GROQ_WHISPER_MODEL") or "whisper-large-v3-turbo",
                    "language": "es", "response_format": "json"},
              timeout=120)
    return r.json().get("text", "").strip()


# =================================================
# BUSCAR EN INTERNET
# =================================================

tool("tavily", "Tavily (búsqueda web para IAs)", needs=["TAVILY_API_KEY"],
     info="https://app.tavily.com")


@action("tavily", "buscar", LEER, "Busca en internet información actual",
        {"consulta": "qué buscar"})
def tavily_buscar(consulta):
    r = _post("https://api.tavily.com/search",
              headers={"Authorization": f"Bearer {env('TAVILY_API_KEY')}"},
              json={"query": consulta, "max_results": 5, "include_answer": True}).json()
    lines = [f"- {x['title']}: {x.get('content', '')[:400]} ({x['url']})"
             for x in r.get("results", [])]
    answer = r.get("answer") or ""
    return {"text": f"Resumen: {answer}\nFuentes:\n" + "\n".join(lines)}


tool("brave", "Brave Search (búsqueda web)", needs=["BRAVE_API_KEY"],
     info="https://api-dashboard.search.brave.com")


@action("brave", "buscar", LEER, "Busca en internet",
        {"consulta": "qué buscar"})
def brave_buscar(consulta):
    r = _get("https://api.search.brave.com/res/v1/web/search",
             headers={"X-Subscription-Token": env("BRAVE_API_KEY"), "Accept": "application/json"},
             params={"q": consulta, "count": 5, "search_lang": "es"}).json()
    lines = [f"- {x['title']}: {x.get('description', '')[:400]} ({x['url']})"
             for x in r.get("web", {}).get("results", [])]
    return {"text": "Resultados:\n" + "\n".join(lines)}


# =================================================
# GOOGLE: DRIVE, CALENDAR, GMAIL
# Una sola conexión: termux/google_login.py guarda GOOGLE_REFRESH_TOKEN en .env
# =================================================

GOOGLE_NEEDS = ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN"]
_google_token = {"value": None, "expires": 0}


def google_token():
    if _google_token["value"] and time.time() < _google_token["expires"] - 60:
        return _google_token["value"]
    r = _post("https://oauth2.googleapis.com/token", data={
        "client_id": env("GOOGLE_CLIENT_ID"),
        "client_secret": env("GOOGLE_CLIENT_SECRET"),
        "refresh_token": env("GOOGLE_REFRESH_TOKEN"),
        "grant_type": "refresh_token",
    }).json()
    _google_token["value"] = r["access_token"]
    _google_token["expires"] = time.time() + int(r.get("expires_in", 3600))
    return _google_token["value"]


def _g(method, url, **kwargs):
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {google_token()}"
    kwargs.setdefault("timeout", 30)
    r = requests.request(method, url, headers=headers, **kwargs)
    r.raise_for_status()
    return r


tool("drive", "Google Drive", needs=GOOGLE_NEEDS, private=True,
     info="docs/HERRAMIENTAS.md#google")


@action("drive", "buscar", LEER, "Busca archivos en tu Google Drive por nombre o contenido",
        {"consulta": "palabras a buscar"})
def drive_buscar(consulta):
    q = str(consulta).replace("\\", "").replace("'", "\\'")
    r = _g("GET", "https://www.googleapis.com/drive/v3/files", params={
        "q": f"(name contains '{q}' or fullText contains '{q}') and trashed = false",
        "pageSize": 10, "orderBy": "modifiedTime desc",
        "fields": "files(id,name,mimeType,modifiedTime,webViewLink)",
    }).json()
    files = r.get("files", [])
    lines = [f"- {f['name']} (id {f['id']}, {f['modifiedTime'][:10]}) {f.get('webViewLink', '')}"
             for f in files]
    return {"text": f"{len(files)} archivos en Drive:\n" + "\n".join(lines)}


@action("drive", "leer", LEER, "Lee el texto de un archivo de Drive (Docs, Sheets, txt)",
        {"id": "id del archivo (sale al buscar)"})
def drive_leer(id):
    meta = _g("GET", f"https://www.googleapis.com/drive/v3/files/{id}",
              params={"fields": "name,mimeType"}).json()
    mime = meta["mimeType"]
    exports = {
        "application/vnd.google-apps.document": "text/plain",
        "application/vnd.google-apps.spreadsheet": "text/csv",
        "application/vnd.google-apps.presentation": "text/plain",
    }
    if mime in exports:
        r = _g("GET", f"https://www.googleapis.com/drive/v3/files/{id}/export",
               params={"mimeType": exports[mime]})
    elif mime.startswith("text/") or mime in ("application/json", "text/csv"):
        r = _g("GET", f"https://www.googleapis.com/drive/v3/files/{id}", params={"alt": "media"})
    else:
        return {"text": f"'{meta['name']}' es de tipo {mime}; no puedo leerlo como texto."}
    return {"text": f"Contenido de '{meta['name']}':\n{r.text[:12000]}"}


@action("drive", "guardar_texto", CAMBIAR, "Crea un archivo de texto nuevo en tu Drive",
        {"nombre": "nombre del archivo", "texto": "contenido"},
        summary=lambda a: f"Crear en tu Google Drive el archivo '{a.get('nombre')}'.")
def drive_guardar(nombre, texto):
    boundary = "xaia" + uuid.uuid4().hex
    meta = json.dumps({"name": str(nombre), "mimeType": "text/plain"})
    body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n"
            f"--{boundary}\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n{texto}\r\n"
            f"--{boundary}--").encode("utf-8")
    r = _g("POST", "https://www.googleapis.com/upload/drive/v3/files",
           params={"uploadType": "multipart", "fields": "id,webViewLink"},
           headers={"Content-Type": f"multipart/related; boundary={boundary}"},
           data=body).json()
    return {"text": f"Guardado en Drive: {r.get('webViewLink', r.get('id'))}"}


tool("calendar", "Google Calendar", needs=GOOGLE_NEEDS, private=True,
     info="docs/HERRAMIENTAS.md#google")


@action("calendar", "agenda", LEER, "Lee tus próximos eventos",
        {"dias": "cuántos días mirar (1-30)"})
def calendar_agenda(dias=1):
    now = time.time()
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    r = _g("GET", "https://www.googleapis.com/calendar/v3/calendars/primary/events", params={
        "timeMin": time.strftime(fmt, time.gmtime(now)),
        "timeMax": time.strftime(fmt, time.gmtime(now + 86400 * _n(dias, 1, 30))),
        "singleEvents": "true", "orderBy": "startTime", "maxResults": 25,
    }).json()
    lines = []
    for e in r.get("items", []):
        start = e.get("start", {})
        lines.append(f"- {start.get('dateTime', start.get('date', ''))}: {e.get('summary', '(sin título)')}")
    return {"text": "Agenda:\n" + ("\n".join(lines) or "No tienes eventos.")}


@action("calendar", "crear_evento", CAMBIAR, "Crea un evento en tu calendario",
        {"titulo": "título", "inicio": "fecha y hora ISO, p. ej. 2026-12-20T10:00:00",
         "fin": "fecha y hora ISO de fin"},
        summary=lambda a: f"Crear el evento '{a.get('titulo')}' del {a.get('inicio')} al {a.get('fin')}.")
def calendar_crear(titulo, inicio, fin):
    tz = env("XAIA_TIMEZONE") or "Europe/Madrid"
    r = _g("POST", "https://www.googleapis.com/calendar/v3/calendars/primary/events", json={
        "summary": titulo,
        "start": {"dateTime": inicio, "timeZone": tz},
        "end": {"dateTime": fin, "timeZone": tz},
    }).json()
    return {"text": f"Evento creado: {r.get('htmlLink', '')}"}


tool("gmail", "Gmail", needs=GOOGLE_NEEDS, private=True,
     info="docs/HERRAMIENTAS.md#google")


def _header(msg, name):
    for h in msg.get("payload", {}).get("headers", []):
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


@action("gmail", "buscar", LEER, "Busca correos (como en el buscador de Gmail)",
        {"consulta": "p. ej. 'is:unread' o 'from:banco'", "cantidad": "1-10"})
def gmail_buscar(consulta="is:unread", cantidad=5):
    base = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
    ids = _g("GET", base, params={"q": consulta, "maxResults": _n(cantidad, 5, 10)}).json()
    lines = []
    for m in ids.get("messages", []):
        msg = _g("GET", f"{base}/{m['id']}", params={
            "format": "metadata", "metadataHeaders": ["From", "Subject", "Date"]}).json()
        lines.append(f"- De {_header(msg, 'From')} | {_header(msg, 'Subject')} | "
                     f"{msg.get('snippet', '')[:200]}")
    return {"text": f"Correos ({consulta}):\n" + ("\n".join(lines) or "Ninguno.")}


def _raw_mail(para, asunto, texto):
    mail = MIMEText(str(texto), "plain", "utf-8")
    mail["To"] = str(para)
    mail["Subject"] = str(asunto)
    return base64.urlsafe_b64encode(mail.as_bytes()).decode()


@action("gmail", "borrador", CAMBIAR, "Deja un correo preparado en Borradores (no lo envía)",
        {"para": "email", "asunto": "asunto", "texto": "cuerpo"},
        summary=lambda a: f"Guardar en Borradores un correo para {a.get('para')}: '{a.get('asunto')}'.")
def gmail_borrador(para, asunto, texto):
    _g("POST", "https://gmail.googleapis.com/gmail/v1/users/me/drafts",
       json={"message": {"raw": _raw_mail(para, asunto, texto)}})
    return {"text": f"Borrador guardado para {para}."}


@action("gmail", "enviar", CAMBIAR, "Envía un correo",
        {"para": "email", "asunto": "asunto", "texto": "cuerpo"},
        summary=lambda a: (f"ENVIAR un correo a {a.get('para')} con asunto "
                           f"'{a.get('asunto')}':\n\n{str(a.get('texto', ''))[:600]}"))
def gmail_enviar(para, asunto, texto):
    _g("POST", "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
       json={"raw": _raw_mail(para, asunto, texto)})
    return {"text": f"Correo enviado a {para}."}


# =================================================
# NOTION
# =================================================

tool("notion", "Notion (notas y tareas)", needs=["NOTION_API_KEY"], private=True,
     info="https://www.notion.so/my-integrations")

NOTION_HEADERS = lambda: {  # noqa: E731
    "Authorization": f"Bearer {env('NOTION_API_KEY')}",
    "Notion-Version": "2022-06-28",
}


@action("notion", "buscar", LEER, "Busca páginas en tu Notion",
        {"consulta": "qué buscar"})
def notion_buscar(consulta):
    r = _post("https://api.notion.com/v1/search", headers=NOTION_HEADERS(),
              json={"query": consulta, "page_size": 10}).json()
    lines = []
    for p in r.get("results", []):
        title = ""
        for prop in p.get("properties", {}).values():
            if prop.get("type") == "title" and prop.get("title"):
                title = "".join(t.get("plain_text", "") for t in prop["title"])
        lines.append(f"- {title or '(sin título)'} {p.get('url', '')}")
    return {"text": "Notion:\n" + ("\n".join(lines) or "Nada encontrado.")}


@action("notion", "crear_nota", CAMBIAR, "Crea una página nueva en tu Notion",
        {"titulo": "título", "texto": "contenido"},
        summary=lambda a: f"Crear en Notion la nota '{a.get('titulo')}'.")
def notion_crear(titulo, texto=""):
    parent = env("NOTION_PARENT_PAGE_ID")
    if not parent:
        raise ToolError("Falta NOTION_PARENT_PAGE_ID en .env (la página donde guardar notas).")
    blocks = [{"object": "block", "type": "paragraph", "paragraph": {
        "rich_text": [{"type": "text", "text": {"content": chunk}}]}}
        for chunk in [str(texto)[i:i + 1900] for i in range(0, len(str(texto)), 1900)][:50]]
    r = _post("https://api.notion.com/v1/pages", headers=NOTION_HEADERS(), json={
        "parent": {"page_id": parent},
        "properties": {"title": {"title": [{"text": {"content": str(titulo)[:200]}}]}},
        "children": blocks,
    }).json()
    return {"text": f"Nota creada: {r.get('url', '')}"}


# =================================================
# FILLOUT (solo lectura: su API no puede crear formularios)
# =================================================

tool("fillout", "Fillout (formularios)", needs=["FILLOUT_API_KEY"], private=True,
     info="https://build.fillout.com/home/settings/developer",
     link="https://build.fillout.com/home")


def _fillout_base():
    return env("FILLOUT_API_URL") or "https://api.fillout.com/v1/api"


@action("fillout", "formularios", LEER, "Lista tus formularios de Fillout")
def fillout_formularios():
    r = _get(f"{_fillout_base()}/forms",
             headers={"Authorization": f"Bearer {env('FILLOUT_API_KEY')}"}).json()
    lines = [f"- {f.get('name')} (id {f.get('formId')})" for f in r]
    return {"text": "Formularios:\n" + ("\n".join(lines) or "No tienes formularios.")}


@action("fillout", "respuestas", LEER, "Lee las últimas respuestas de un formulario",
        {"id": "id del formulario", "cantidad": "1-50"})
def fillout_respuestas(id, cantidad=10):
    r = _get(f"{_fillout_base()}/forms/{id}/submissions",
             headers={"Authorization": f"Bearer {env('FILLOUT_API_KEY')}"},
             params={"limit": _n(cantidad, 10, 50), "sort": "desc"}).json()
    lines = []
    for s in r.get("responses", []):
        answers = "; ".join(f"{q.get('name')}: {q.get('value')}" for q in s.get("questions", []))
        lines.append(f"- {s.get('submissionTime', '')[:16]} · {answers[:500]}")
    return {"text": f"{r.get('totalResponses', len(lines))} respuestas. Últimas:\n" + "\n".join(lines)}


@action("fillout", "abrir_editor", LEER, "Abre el editor de Fillout para crear un formulario")
def fillout_editor():
    url = TOOLS["fillout"]["link"]
    open_on_phone(url)
    return {"text": f"Abre el editor de Fillout: {url}", "media": [{"type": "link", "url": url}]}


# =================================================
# TELEGRAM
# =================================================

tool("telegram", "Telegram (bot de XaIA)", needs=["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"],
     info="docs/HERRAMIENTAS.md#telegram")


def telegram_send(texto):
    _post(f"https://api.telegram.org/bot{env('TELEGRAM_BOT_TOKEN')}/sendMessage",
          json={"chat_id": env("TELEGRAM_CHAT_ID"), "text": str(texto)[:4000]})


@action("telegram", "enviar", CAMBIAR, "Te manda un mensaje a tu Telegram",
        {"texto": "mensaje"},
        summary=lambda a: f"Enviarte por Telegram: '{str(a.get('texto', ''))[:300]}'.")
def telegram_enviar(texto):
    telegram_send(texto)
    return {"text": "Mensaje enviado a tu Telegram."}


# =================================================
# HOME ASSISTANT (casa inteligente)
# =================================================

tool("homeassistant", "Home Assistant (casa)", needs=["HA_URL", "HA_TOKEN"],
     info="docs/HERRAMIENTAS.md#home-assistant")


def _ha_headers():
    return {"Authorization": f"Bearer {env('HA_TOKEN')}"}


@action("homeassistant", "estados", LEER, "Mira cómo están luces, enchufes y sensores",
        {"filtro": "p. ej. 'light' o 'salon'"})
def ha_estados(filtro=""):
    r = _get(env("HA_URL").rstrip("/") + "/api/states", headers=_ha_headers()).json()
    f = str(filtro).lower()
    lines = [f"- {s['entity_id']}: {s['state']}" for s in r
             if not f or f in s["entity_id"].lower()
             or f in str(s.get("attributes", {}).get("friendly_name", "")).lower()]
    return {"text": "Casa:\n" + "\n".join(lines[:60])}


@action("homeassistant", "accion", CAMBIAR, "Enciende, apaga o cambia un aparato",
        {"servicio": "p. ej. light.turn_on, switch.turn_off", "entidad": "p. ej. light.salon"},
        summary=lambda a: f"Ejecutar {a.get('servicio')} en {a.get('entidad')}.")
def ha_accion(servicio, entidad):
    if not re.fullmatch(r"[a-z_]+\.[a-z_]+", str(servicio)):
        raise ToolError("Servicio no válido.")
    domain, service = str(servicio).split(".", 1)
    _post(f"{env('HA_URL').rstrip('/')}/api/services/{domain}/{service}",
          headers=_ha_headers(), json={"entity_id": entidad})
    return {"text": f"Hecho: {servicio} en {entidad}."}


# =================================================
# OPENCODE (agente de programación en Termux)
# =================================================

tool("opencode", "OpenCode (programar)", needs=["OPENCODE_DIR"],
     info="termux/instalar_opencode.sh")


@action("opencode", "programar", CAMBIAR, "Pide a OpenCode que escriba o arregle código",
        {"instruccion": "qué programar"},
        summary=lambda a: (f"Dejar que OpenCode modifique archivos en {env('OPENCODE_DIR')}:\n"
                           f"'{str(a.get('instruccion', ''))[:400]}'"))
def opencode_programar(instruccion):
    exe = shutil.which("opencode")
    if not exe:
        raise ToolError("OpenCode no está instalado. Ejecuta termux/instalar_opencode.sh")
    folder = Path(os.path.expanduser(env("OPENCODE_DIR")))
    if not folder.is_dir():
        raise ToolError(f"No existe la carpeta {folder}")
    cmd = [exe, "run", str(instruccion)]
    if env("OPENCODE_MODEL"):
        cmd[2:2] = ["--model", env("OPENCODE_MODEL")]
    p = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, timeout=600)
    out = (p.stdout or "") + (p.stderr or "")
    return {"text": f"OpenCode terminó (código {p.returncode}):\n{out[-4000:]}"}


# =================================================
# CLAUDE CODE (usa tu suscripción Claude Pro, no la API)
# Se instala en Ubuntu dentro de Termux: termux/instalar_claude_code.sh
# =================================================

tool("claudecode", "Claude Code (programar con tu Claude Pro)", needs=["CLAUDE_CODE_DIR"],
     info="termux/instalar_claude_code.sh")


def _claude_command(folder, instruccion):
    """Devuelve (comando, carpeta) para ejecutar Claude Code sin preguntas."""
    exe = shutil.which("claude")
    if exe:
        return [exe, "-p", instruccion], folder
    if shutil.which("proot-distro"):
        # Claude Code vive en Ubuntu; --termux-home hace que tu carpeta de Termux
        # se vea igual dentro de Ubuntu.
        home = Path.home()
        try:
            inside = "/root/" + str(folder.relative_to(home))
        except ValueError:
            raise ToolError("CLAUDE_CODE_DIR tiene que estar dentro de tu carpeta de Termux (~).")
        script = 'cd "$1" && claude -p "$2"'
        return (["proot-distro", "login", "ubuntu", "--termux-home", "--",
                 "bash", "-lc", script, "xaia", inside, instruccion], home)
    raise ToolError("Claude Code no está instalado. Ejecuta termux/instalar_claude_code.sh")


@action("claudecode", "programar", CAMBIAR,
        "Pide a Claude Code que escriba, arregle o explique código",
        {"instruccion": "qué programar"},
        summary=lambda a: (f"Dejar que Claude Code modifique archivos en {env('CLAUDE_CODE_DIR')} "
                           f"(usa tu límite de Claude Pro):\n'{str(a.get('instruccion', ''))[:400]}'"))
def claudecode_programar(instruccion):
    folder = Path(os.path.expanduser(env("CLAUDE_CODE_DIR"))).resolve()
    if not folder.is_dir():
        raise ToolError(f"No existe la carpeta {folder}")
    cmd, cwd = _claude_command(folder, str(instruccion))
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=900)
    out = (p.stdout or "") + (p.stderr or "")
    return {"text": f"Claude Code terminó (código {p.returncode}):\n{out[-4000:]}"}


# =================================================
# ENLACES (sin API: XaIA te las abre)
# =================================================

LINKS = {
    "pomelli": ("Pomelli de Google (marketing con tu marca)", "https://labs.google.com/pomelli"),
    "canva": ("Canva (diseños)", "https://www.canva.com"),
    "sssinstagram": ("SSSInstagram (descargar tus reels y fotos)", "https://sssinstagram.com/es"),
    "vids": ("Google Vids (crear vídeos con IA)", "https://vids.google.com"),
    "antigravity": ("Google Antigravity (editor de código con IA, para el PC)",
                    "https://antigravity.google/download"),
}

def _opener(label, url):
    def abrir():
        open_on_phone(url)
        return {"text": f"Te he abierto {label}: {url}",
                "media": [{"type": "link", "url": url}]}
    return abrir


for _id, (_label, _url) in LINKS.items():
    tool(_id, _label, link=_url)
    action(_id, "abrir", LEER, f"Abre {_label}")(_opener(_label, _url))


# =================================================
# EJECUTAR Y LISTAR
# =================================================

def list_tools():
    """Para la interfaz. Nunca devuelve claves."""
    return [{
        "id": tid, "label": t["label"], "configured": configured(tid),
        "needs": t["needs"], "info": t["info"], "link": t["link"], "private": t["private"],
        "actions": [{"name": n, "level": a["level"], "description": a["description"]}
                    for n, a in t["actions"].items()],
    } for tid, t in TOOLS.items()]


def describe(tool_id, action_name, args):
    a = TOOLS[tool_id]["actions"][action_name]
    if a["summary"]:
        try:
            return a["summary"](args)
        except Exception:
            pass
    return f"{TOOLS[tool_id]['label']}: {a['description']}."


def run(tool_id, action_name, args=None, approved=False):
    """
    Ejecuta una acción. Devuelve {"text": ..., "media": [...]}.
    Lanza NeedsToolApproval si cambia algo y no lo has autorizado,
    o ToolError si falla.
    """
    args = dict(args or {})
    if tool_id not in TOOLS or action_name not in TOOLS[tool_id]["actions"]:
        raise ToolError(f"No conozco la herramienta {tool_id}.{action_name}")
    if not configured(tool_id):
        raise ToolError(f"{TOOLS[tool_id]['label']} no tiene clave. Mira docs/HERRAMIENTAS.md")
    a = TOOLS[tool_id]["actions"][action_name]
    if a["level"] == CAMBIAR and not approved:
        raise NeedsToolApproval(tool_id, action_name, args, describe(tool_id, action_name, args))
    allowed = a["func"].__code__.co_varnames[:a["func"].__code__.co_argcount]
    args = {k: v for k, v in args.items() if k in allowed}
    try:
        result = a["func"](**args)
    except NeedsToolApproval:
        raise
    except ToolError:
        raise
    except TypeError as error:
        raise ToolError(f"Faltan datos para {tool_id}.{action_name}: {error}")
    except requests.exceptions.RequestException as error:
        status = getattr(getattr(error, "response", None), "status_code", None)
        raise ToolError(f"{TOOLS[tool_id]['label']} ha fallado"
                        + (f" (HTTP {status})" if status else ""))
    except (KeyError, ValueError) as error:
        raise ToolError(f"{TOOLS[tool_id]['label']} devolvió algo inesperado ({type(error).__name__})")
    result.setdefault("media", [])
    result["tool"] = tool_id
    result["action"] = action_name
    result["label"] = TOOLS[tool_id]["label"]
    result["private"] = TOOLS[tool_id]["private"]
    return result


# =================================================
# EL CEO DECIDE SI HACE FALTA UNA HERRAMIENTA
# =================================================

# Solo se consulta al CEO si el mensaje suena a herramienta (ahorra tokens).
_HINTS = re.compile(
    r"foto|imagen|im[aá]genes|v[ií]deo|busca|internet|noticia|[uú]ltim|actual|hoy|"
    r"correo|email|gmail|mail|agenda|calendario|evento|reuni[oó]n|cita|drive|archivo|"
    r"documento|notion|nota|tarea|formulario|fillout|encuesta|respuestas|telegram|"
    r"m[aá]ndame|env[ií]a|luz|luces|enchufe|casa|temperatura|enciende|apaga|"
    r"voz|audio|l[eé]elo|elevenlabs|pexels|unsplash|pixabay|tavily|brave|"
    r"pomelli|canva|instagram|vids|antigravity|claude code|reel|descarg|opencode|programa|c[oó]digo|abre",
    re.IGNORECASE)


def _catalog():
    lines = []
    for tid, t in TOOLS.items():
        if not configured(tid):
            continue
        for name, a in t["actions"].items():
            params = ", ".join(f"{k}: {v}" for k, v in a["params"].items())
            tag = " [PIDE PERMISO]" if a["level"] == CAMBIAR else ""
            lines.append(f"- {tid}.{name}({params}) -> {a['description']}{tag}")
    return "\n".join(lines)


def plan(message, ask):
    """
    Pregunta a una IA gratuita si el mensaje necesita una herramienta.
    ask(build_messages) -> texto. Devuelve {"tool","action","args"} o None.
    """
    if not _HINTS.search(message or ""):
        return None
    catalog = _catalog()
    if not catalog:
        return None
    today = time.strftime("%Y-%m-%d %H:%M")

    def build(private_ok):
        return [
            {"role": "system", "content": (
                "Eres el CEO de XaIA. Decide si el mensaje del usuario necesita UNA de "
                "estas herramientas. Responde SOLO con JSON, sin texto extra:\n"
                '{"tool": "id", "action": "nombre", "args": {...}}\n'
                'o {"tool": null} si no hace falta ninguna.\n'
                f"Fecha y hora actual: {today}.\n\nHerramientas:\n{catalog}")},
            {"role": "user", "content": message[:2000]},
        ]

    try:
        raw = ask(build)
    except Exception:
        return None
    match = re.search(r"\{.*\}", raw or "", re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except ValueError:
        return None
    tid, act = data.get("tool"), data.get("action")
    if not tid or tid not in TOOLS or act not in TOOLS[tid]["actions"] or not configured(tid):
        return None
    args = data.get("args") if isinstance(data.get("args"), dict) else {}
    return {"tool": tid, "action": act, "args": args}
