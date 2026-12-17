"""
Agente controlador de IAs de XaIA.

Qué hace:
1. Usa PRIMERO las IAs gratuitas (Gemini, Groq, Mistral, OpenRouter).
2. Si ninguna gratuita puede responder, o pides una de pago,
   NO gasta crédito sin tu permiso: devuelve "necesita autorización".
3. Modo CEO + equipo: cada IA gratuita es un "trabajador"; el CEO
   (la primera IA gratuita disponible) reparte la pregunta a todos a la vez,
   revisa sus respuestas y entrega una sola, la mejor.
4. Cuenta los tokens de cada IA (lo guarda el servidor en SQLite).

Todas estas IAs hablan el mismo "idioma" que OpenAI (/chat/completions),
así que una sola función sirve para todas.
Las claves se leen de variables de entorno (backend/.env), nunca del código.
"""

import os
import re
from concurrent.futures import ThreadPoolExecutor

import requests


# nombre: (URL, variable de la clave, variable del modelo, modelo por defecto,
#          ¿gratis?, ¿se le pueden pasar las memorias privadas?)
PROVIDERS = {
    "openai": {
        "label": "ChatGPT (OpenAI)",
        "url": "https://api.openai.com/v1/chat/completions",
        "key_env": "OPENAI_API_KEY",
        "model_env": "OPENAI_MODEL",
        "model": "gpt-5.6-luna",
        "free": False,
        "private_ok": True,
    },
    "gemini": {
        "label": "Gemini (Google)",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "key_env": "GEMINI_API_KEY",
        "model_env": "GEMINI_MODEL",
        "model": "gemini-3.8-flash",
        "free": True,
        # En el plan gratuito Google puede usar los datos para mejorar sus productos.
        "private_ok": False,
    },
    "groq": {
        "label": "Groq",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key_env": "GROQ_API_KEY",
        "model_env": "GROQ_MODEL",
        "model": "openai/gpt-oss-120b",
        "free": True,
        "private_ok": True,
    },
    "openrouter": {
        "label": "OpenRouter",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "key_env": "OPENROUTER_API_KEY",
        "model_env": "OPENROUTER_MODEL",
        "model": "google/gemma-4-31b-it:free",
        "free": True,
        # Algunos modelos gratuitos pueden guardar los datos.
        "private_ok": False,
    },
    "mistral": {
        "label": "Mistral",
        "url": "https://api.mistral.ai/v1/chat/completions",
        "key_env": "MISTRAL_API_KEY",
        "model_env": "MISTRAL_MODEL",
        "model": "mistral-small-latest",
        "free": True,
        "private_ok": True,
    },
    # ----- De pago: preparadas para cuando tengas clave -----
    "claude": {
        "label": "Claude (Anthropic)",
        "url": "https://api.anthropic.com/v1/chat/completions",
        "key_env": "ANTHROPIC_API_KEY",
        "model_env": "CLAUDE_MODEL",
        "model": "claude-haiku-5-5",
        "free": False,
        "private_ok": True,
    },
    "deepseek": {
        "label": "DeepSeek",
        "url": "https://api.deepseek.com/chat/completions",
        "key_env": "DEEPSEEK_API_KEY",
        "model_env": "DEEPSEEK_MODEL",
        "model": "deepseek-chat",
        "free": False,
        "private_ok": True,
    },
    "perplexity": {
        "label": "Perplexity",
        "url": "https://api.perplexity.ai/chat/completions",
        "key_env": "PERPLEXITY_API_KEY",
        "model_env": "PERPLEXITY_MODEL",
        "model": "sonar",
        "free": False,
        "private_ok": True,
    },
}

DEFAULT_FREE_ORDER = "gemini,groq,mistral,openrouter"
DEFAULT_PAID_ORDER = "openai,claude,deepseek,perplexity"

# Palabras con las que puedes pedir una IA concreta: "pregúntale a gemini ..."
ALIASES = {
    "openai": "openai", "chatgpt": "openai", "gpt": "openai",
    "gemini": "gemini", "google": "gemini",
    "groq": "groq",
    "openrouter": "openrouter",
    "mistral": "mistral",
    "claude": "claude", "anthropic": "claude",
    "deepseek": "deepseek",
    "perplexity": "perplexity", "perplexiti": "perplexity",
}

_ASK_PATTERN = re.compile(
    r"^\s*(?:preg[uú]ntale|pregunta|dile)\s+a\s+(\w+)\s*[:,]?\s*",
    re.IGNORECASE,
)

# El servidor conecta aquí sus funciones de contabilidad (SQLite).
#   record_usage(provider, model, prompt_tokens, completion_tokens)
#   paid_tokens_today() -> int
record_usage = None
paid_tokens_today = None


class RouterError(Exception):
    """Ninguna IA ha podido responder."""

    def __init__(self, message, attempts):
        super().__init__(message)
        self.attempts = attempts


class NeedsApproval(Exception):
    """Hace falta tu permiso para usar una IA de pago."""

    def __init__(self, provider, reason, attempts):
        super().__init__(reason)
        self.provider = provider
        self.reason = reason
        self.attempts = attempts


def has_key(name):
    return bool(os.environ.get(PROVIDERS[name]["key_env"], "").strip())


def is_free(name):
    return PROVIDERS[name]["free"]


def model_for(name):
    p = PROVIDERS[name]
    return os.environ.get(p["model_env"], "").strip() or p["model"]


def _parse_order(env_name, default):
    raw = os.environ.get(env_name, default)
    return [n.strip() for n in raw.split(",") if n.strip() in PROVIDERS]


def free_order():
    return [n for n in _parse_order("XAIA_FREE_ORDER", DEFAULT_FREE_ORDER) if is_free(n)]


def paid_order():
    return [n for n in _parse_order("XAIA_PAID_ORDER", DEFAULT_PAID_ORDER) if not is_free(n)]


def auto_paid_tokens():
    """Tokens de pago al día que XaIA puede gastar SIN preguntarte (por defecto 0)."""
    try:
        return max(0, int(os.environ.get("XAIA_PAID_AUTO_TOKENS", "0")))
    except ValueError:
        return 0


def list_providers():
    """Lista para la interfaz. Nunca devuelve claves."""
    return [
        {
            "id": name,
            "label": PROVIDERS[name]["label"],
            "model": model_for(name),
            "free": is_free(name),
            "configured": has_key(name),
        }
        for name in free_order() + paid_order()
    ]


def pick_from_text(text):
    """
    Si el mensaje empieza por "pregúntale a gemini ...", devuelve
    ("gemini", "resto del mensaje"). Si no, (None, text).
    """
    match = _ASK_PATTERN.match(text or "")
    if match:
        wanted = ALIASES.get(match.group(1).lower())
        if wanted:
            return wanted, text[match.end():].strip() or text
    return None, text


def call_provider(name, messages, timeout=60, model=None):
    p = PROVIDERS[name]
    used_model = model or model_for(name)
    response = requests.post(
        p["url"],
        headers={
            "Authorization": f"Bearer {os.environ[p['key_env']].strip()}",
            "Content-Type": "application/json",
        },
        json={"model": used_model, "messages": messages},
        timeout=timeout,
    )
    response.raise_for_status()
    result = response.json()
    text = result["choices"][0]["message"]["content"]
    if not text:
        raise ValueError("respuesta vacía")

    usage = result.get("usage") or {}
    if record_usage:
        try:
            record_usage(
                name, used_model,
                int(usage.get("prompt_tokens") or 0),
                int(usage.get("completion_tokens") or 0),
            )
        except Exception:
            pass
    return text


def _paid_allowed_without_asking():
    limit = auto_paid_tokens()
    if limit <= 0 or not paid_tokens_today:
        return False
    try:
        return paid_tokens_today() < limit
    except Exception:
        return False


def _try(name, build_messages, attempts, timeout, models):
    try:
        messages = build_messages(PROVIDERS[name]["private_ok"])
        model = (models or {}).get(name)
        return call_provider(name, messages, timeout=timeout, model=model)
    except (requests.exceptions.RequestException, KeyError, IndexError, ValueError, TypeError) as error:
        status = getattr(getattr(error, "response", None), "status_code", None)
        attempts.append({
            "provider": name,
            "error": f"HTTP {status}" if status else type(error).__name__,
        })
        return None


def ask(build_messages, provider=None, allow_paid=False, only=None, models=None, timeout=60):
    """
    build_messages(private_ok) devuelve la lista de mensajes.
    Con private_ok=False no se incluyen las memorias privadas.

    provider: usar solo esa IA.
    allow_paid: True cuando TÚ has autorizado gastar crédito en esta petición.
    only: IAs permitidas (p. ej. las que entienden imágenes).
    models: modelo concreto por IA, p. ej. {"openai": "gpt-4o"}.

    Devuelve (respuesta, nombre_de_la_ia).
    Lanza NeedsApproval si hace falta tu permiso, o RouterError si nada funciona.
    """
    attempts = []
    can_pay = allow_paid or _paid_allowed_without_asking()

    if provider:
        if provider not in PROVIDERS:
            raise RouterError(f"No conozco la IA '{provider}'", [])
        if not has_key(provider):
            raise RouterError(
                f"{PROVIDERS[provider]['label']} no tiene clave en backend/.env", [])
        if not is_free(provider) and not can_pay:
            raise NeedsApproval(
                provider,
                f"Has pedido {PROVIDERS[provider]['label']}, que gasta tu crédito.",
                [])
        text = _try(provider, build_messages, attempts, timeout, models)
        if text is not None:
            return text, provider
        raise RouterError(f"{PROVIDERS[provider]['label']} no ha podido responder", attempts)

    allowed = set(only) if only else None
    free = [n for n in free_order() if has_key(n) and (allowed is None or n in allowed)]
    paid = [n for n in paid_order() if has_key(n) and (allowed is None or n in allowed)]

    # 1) Siempre primero las gratuitas
    for name in free:
        text = _try(name, build_messages, attempts, timeout, models)
        if text is not None:
            return text, name

    # 2) De pago: solo con tu permiso
    if not paid:
        raise RouterError(
            "Ninguna IA gratuita ha podido responder y no hay IAs de pago configuradas."
            if free else
            "No hay ninguna IA configurada. Añade al menos una clave en backend/.env",
            attempts)

    if not can_pay:
        reason = (
            "Las IAs gratuitas no han podido responder."
            if free else "No tienes IAs gratuitas configuradas.")
        raise NeedsApproval(
            paid[0],
            f"{reason} ¿Uso {PROVIDERS[paid[0]]['label']}? Gasta tu crédito.",
            attempts)

    for name in paid:
        text = _try(name, build_messages, attempts, timeout, models)
        if text is not None:
            return text, name

    raise RouterError("Ninguna IA ha podido responder", attempts)


def team(build_messages, question, size=None, timeout=60):
    """
    Modo CEO + equipo: un trabajador por cada IA GRATUITA con clave.
    Todos responden a la vez; el CEO (la primera que respondió, por orden)
    revisa las respuestas y entrega una sola.
    Devuelve (respuesta_final, [IAs usadas], ceo).
    """
    members = [n for n in free_order() if has_key(n)]
    if size:
        members = members[:max(1, size)]
    if len(members) < 2:
        text, used = ask(build_messages, timeout=timeout)
        return text, [used], used

    attempts = []
    with ThreadPoolExecutor(max_workers=len(members)) as pool:
        futures = {
            name: pool.submit(_try, name, build_messages, attempts, timeout, None)
            for name in members
        }
        answers = {name: f.result() for name, f in futures.items()}
    answers = {n: t for n, t in answers.items() if t}

    if not answers:
        # Ninguna gratis respondió: el flujo normal pedirá permiso si hace falta.
        text, used = ask(build_messages, timeout=timeout)
        return text, [used], used
    if len(answers) == 1:
        (name, text), = answers.items()
        return text, [name], name

    joined = "\n\n".join(
        f"### Respuesta de {PROVIDERS[n]['label']}\n{t}" for n, t in answers.items())

    def build_synthesis(private_ok):
        return [
            {"role": "system", "content": (
                "Eres el CEO de XaIA: diriges un equipo de IAs. Revisa las "
                "respuestas de tus trabajadores y únelas "
                "en una sola, en español, clara y breve. Quédate con lo correcto, "
                "corrige contradicciones y no inventes nada nuevo.")},
            {"role": "user", "content": f"Pregunta: {question}\n\n{joined}"},
        ]

    synth_attempts = []
    for name in answers:
        text = _try(name, build_synthesis, synth_attempts, timeout, None)
        if text:
            return text, list(answers), name

    # Si el CEO no pudo unirlas, devolvemos la primera respuesta.
    name = next(iter(answers))
    return answers[name], [name], name
