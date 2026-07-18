import json
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from .models import Conversation, Message
from .services import ModelUnavailableError


class ChatViewsTests(TestCase):
    def test_home_creates_anonymous_session(self):
        response = self.client.get(reverse("chat:home"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.client.session.session_key)

    @patch("chat.views.stream_reply", return_value=iter(["Hello ", "from TGS"]))
    def test_send_message_streams_and_saves_messages(self, stream_reply):
        response = self.client.post(
            reverse("chat:send_message"),
            data='{"message": "Hello TGS"}',
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        events = [
            json.loads(line)
            for line in b"".join(response.streaming_content).decode().splitlines()
        ]
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(Message.objects.count(), 2)
        self.assertEqual(Message.objects.get(role="assistant").content, "Hello from TGS")
        self.assertEqual([item["type"] for item in events], ["meta", "token", "token", "done"])
        self.assertEqual("".join(item.get("content", "") for item in events), "Hello from TGS")
        stream_reply.assert_called_once()

    @patch(
        "chat.views.stream_reply",
        side_effect=ModelUnavailableError("Local model unavailable"),
    )
    def test_stream_reports_model_error_without_saving_assistant(self, stream_reply):
        response = self.client.post(
            reverse("chat:send_message"),
            data='{"message": "Hello TGS"}',
            content_type="application/json",
        )
        events = [
            json.loads(line)
            for line in b"".join(response.streaming_content).decode().splitlines()
        ]

        self.assertEqual([item["type"] for item in events], ["meta", "error"])
        self.assertEqual(events[-1]["message"], "Local model unavailable")
        self.assertEqual(Message.objects.filter(role="user").count(), 1)
        self.assertEqual(Message.objects.filter(role="assistant").count(), 0)
        stream_reply.assert_called_once()

    def test_anonymous_user_cannot_delete_another_sessions_conversation(self):
        conversation = Conversation.objects.create(session_key="another-session")
        response = self.client.post(
            reverse("chat:delete_conversation", args=[conversation.id])
        )
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Conversation.objects.filter(id=conversation.id).exists())
