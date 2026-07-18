from django.urls import path

from . import views

app_name = "chat"

urlpatterns = [
    path("", views.home, name="home"),
    path("api/conversations/", views.create_conversation, name="create_conversation"),
    path("api/messages/", views.send_message, name="send_message"),
    path(
        "api/conversations/<uuid:conversation_id>/delete/",
        views.delete_conversation,
        name="delete_conversation",
    ),
]

