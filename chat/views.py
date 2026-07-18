import json

from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST

from .models import Conversation, Message
from .services import ModelUnavailableError, stream_reply


def _ensure_session(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def _owned_conversations(request):
    if request.user.is_authenticated:
        return Conversation.objects.filter(user=request.user)
    return Conversation.objects.filter(session_key=_ensure_session(request), user__isnull=True)


def _create_conversation(request):
    values = {"title": "New conversation"}
    if request.user.is_authenticated:
        values["user"] = request.user
    else:
        values["session_key"] = _ensure_session(request)
    return Conversation.objects.create(**values)


@require_GET
def home(request):
    conversations = _owned_conversations(request)
    selected_id = request.GET.get("c")
    selected = conversations.filter(id=selected_id).first() if selected_id else None
    response = render(
        request,
        "chat/home.html",
        {"conversations": conversations[:50], "selected": selected},
    )
    response["Cache-Control"] = "no-store"
    return response


@require_POST
def create_conversation(request):
    conversation = _create_conversation(request)
    return JsonResponse({"id": str(conversation.id), "title": conversation.title})


@require_POST
def send_message(request):
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid request body."}, status=400)

    content = str(payload.get("message", "")).strip()
    if not content:
        return JsonResponse({"error": "Write a message first."}, status=400)
    if len(content) > 12000:
        return JsonResponse({"error": "Message must be 12,000 characters or fewer."}, status=400)

    conversation_id = payload.get("conversation_id")
    if conversation_id:
        conversation = get_object_or_404(_owned_conversations(request), id=conversation_id)
    else:
        conversation = _create_conversation(request)

    Message.objects.create(
        conversation=conversation, role=Message.Role.USER, content=content
    )
    if conversation.title == "New conversation":
        conversation.title = content[:117] + ("..." if len(content) > 117 else "")
        conversation.save(update_fields=["title", "updated_at"])

    history = list(
        conversation.messages.exclude(role=Message.Role.SYSTEM)
        .values("role", "content")
    )[-30:]
    def event(event_type, **values):
        return json.dumps({"type": event_type, **values}) + "\n"

    def response_stream():
        yield event(
            "meta",
            conversation_id=str(conversation.id),
            title=conversation.title,
        )
        answer_parts = []
        try:
            for token in stream_reply(history):
                answer_parts.append(token)
                yield event("token", content=token)
        except ModelUnavailableError as exc:
            yield event("error", message=str(exc))
            return

        answer = "".join(answer_parts).strip()
        if not answer:
            yield event("error", message="The local model returned an empty response.")
            return

        message = Message.objects.create(
            conversation=conversation,
            role=Message.Role.ASSISTANT,
            content=answer,
        )
        conversation.save(update_fields=["updated_at"])
        yield event("done", message_id=message.id)

    response = StreamingHttpResponse(
        response_stream(), content_type="application/x-ndjson"
    )
    response["Cache-Control"] = "no-cache, no-transform"
    response["X-Accel-Buffering"] = "no"
    return response


@require_POST
def delete_conversation(request, conversation_id):
    conversation = get_object_or_404(
        _owned_conversations(request), id=conversation_id
    )
    conversation.delete()
    return JsonResponse({"deleted": True})
