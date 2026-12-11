import uuid
from django.db import models
from django.conf import settings


class Conversation(models.Model):

    class Type(models.TextChoices):
        PRIVATE = "private", "گفتگوی خصوصی"
        GROUP = "group", "گروه"
        CHANNEL = "channel", "کانال"
        SAVED = "saved", "پیام‌های ذخیره‌شده"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    title = models.CharField(max_length=150, blank=True)

    type = models.CharField(
        max_length=20,
        choices=Type.choices,
        default=Type.PRIVATE
    )

    avatar = models.ImageField(
        upload_to="conversations/",
        blank=True,
        null=True
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_conversations"
    )

    is_public = models.BooleanField(default=False)

    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through="Membership",
        related_name="conversations"
    )

    last_message_sequence = models.PositiveBigIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title or str(self.id)


class Membership(models.Model):

    class Role(models.TextChoices):
        OWNER = "owner", "مالک"
        ADMIN = "admin", "مدیر"
        MEMBER = "member", "عضو"

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="memberships"
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships"
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.MEMBER
    )

    is_muted = models.BooleanField(default=False)
    is_pinned = models.BooleanField(default=False)

    last_read_sequence = models.PositiveBigIntegerField(default=0)

    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "user"],
                name="unique_conversation_member"
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.conversation}"


class Message(models.Model):

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages"
    )

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="sent_messages"
    )

    body = models.TextField(max_length=8000)

    sequence = models.PositiveBigIntegerField()

    client_message_id = models.UUIDField(default=uuid.uuid4)

    reply_to = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replies"
    )

    is_deleted = models.BooleanField(default=False)

    edited_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sequence"]

        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "sequence"],
                name="unique_message_sequence"
            ),
            models.UniqueConstraint(
                fields=["sender", "client_message_id"],
                name="unique_client_message"
            )
        ]

    def __str__(self):
        return self.body[:50]
class InviteLink(models.Model):

    conversation = models.OneToOneField(
        Conversation,
        on_delete=models.CASCADE,
        related_name="invite_link"
    )

    token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return str(self.token)