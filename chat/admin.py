from django.contrib import admin

from .models import Conversation, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ("role", "content", "created_at")


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "session_key", "updated_at")
    search_fields = ("title", "messages__content")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = (MessageInline,)

