from django.contrib import admin

from .models import Conversation, Membership, Message


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "type",
        "is_public",
        "created_by",
        "created_at",
    )

    list_filter = ("type", "is_public")
    search_fields = ("title",)
    inlines = [MembershipInline]


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "conversation",
        "role",
        "joined_at",
    )

    list_filter = ("role",)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = (
        "sender",
        "conversation",
        "sequence",
        "created_at",
        "is_deleted",
    )

    search_fields = ("body",)
    list_filter = ("is_deleted",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False