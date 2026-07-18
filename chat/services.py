import json
import urllib.error
import urllib.request

from django.conf import settings


SYSTEM_PROMPT = """You are TGS, a capable and thoughtful general AI assistant.
Your name is TGS. Be accurate, practical, and honest about uncertainty. Explain ideas
clearly, protect private information, and never claim to have completed actions you
did not complete. Keep answers concise unless the user requests detail."""


class ModelUnavailableError(RuntimeError):
    pass


def stream_reply(messages):
    if settings.TGS_MODEL_PROVIDER != "ollama":
        raise ModelUnavailableError(
            f"Unsupported model provider: {settings.TGS_MODEL_PROVIDER}"
        )

    payload = {
        "model": settings.TGS_MODEL,
        "stream": True,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, *messages],
        "options": {"temperature": 0.7},
    }
    request = urllib.request.Request(
        f"{settings.TGS_MODEL_URL}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=settings.TGS_MODEL_TIMEOUT) as response:
            emitted_content = False
            for raw_line in response:
                if not raw_line.strip():
                    continue
                try:
                    event = json.loads(raw_line.decode("utf-8"))
                except json.JSONDecodeError as exc:
                    raise ModelUnavailableError(
                        "The local model returned an invalid streaming response."
                    ) from exc

                if event.get("error"):
                    raise ModelUnavailableError(str(event["error"]))
                content = event.get("message", {}).get("content", "")
                if content:
                    emitted_content = True
                    yield content
                if event.get("done"):
                    break

            if not emitted_content:
                raise ModelUnavailableError("The local model returned an empty response.")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ModelUnavailableError(f"The local model returned an error: {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ModelUnavailableError(
            "TGS could not reach the local model. Start Ollama and make sure the "
            f"'{settings.TGS_MODEL}' model is installed."
        ) from exc


def generate_reply(messages):
    return "".join(stream_reply(messages)).strip()
