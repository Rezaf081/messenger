
import uuid

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction, IntegrityError
from django.db.models import F, Q
from django.utils import timezone

from .models import Conversation, Membership, Message


def save_message(user, conversation_id, body, client_message_id=None):

    if not isinstance(body, str):
        raise ValidationError("متن پیام معتبر نیست.")

    body = body.strip()

    if not body or len(body) > 8000:
        raise ValidationError("متن پیام معتبر نیست.")

    if client_message_id is None:
        client_message_id = uuid.uuid4()

    else:
        try:
            client_message_id = uuid.UUID(str(client_message_id))
        except (ValueError, TypeError):
            raise ValidationError("شناسه پیام معتبر نیست.")

    allowed = Membership.objects.filter(
        conversation_id=conversation_id,
        user_id=user.id,
        user__is_active=True
    ).filter(
        ~Q(conversation__type=Conversation.Type.CHANNEL)
        | Q(role__in=[
            Membership.Role.OWNER,
            Membership.Role.ADMIN
        ])
    )

    try:

        with transaction.atomic():

            updated = Conversation.objects.filter(
                id=conversation_id,
                id__in=allowed.values("conversation_id")
            ).update(
                last_message_sequence=F("last_message_sequence") + 1,
                updated_at=timezone.now()
            )

            if not updated:
                raise PermissionDenied("اجازه ارسال پیام ندارید.")

            conversation = Conversation.objects.get(
                id=conversation_id
            )

            message = Message.objects.create(
                conversation=conversation,
                sender=user,
                body=body,
                sequence=conversation.last_message_sequence,
                client_message_id=client_message_id
            )

    except IntegrityError:

        if not allowed.exists():
            raise PermissionDenied("اجازه ارسال پیام ندارید.")

        message = Message.objects.select_related("sender").filter(
            sender=user,
            client_message_id=client_message_id
        ).first()

        if message is None:
            raise

        if (
            message.conversation_id != conversation_id
            or message.body != body
        ):
            raise ValidationError("شناسه پیام تکراری است.")

    return {
        "id": str(message.id),
        "conversation_id": str(message.conversation_id),
        "client_message_id": str(message.client_message_id),
        "sender_id": str(user.id),
        "sender_name": user.display_name or user.username,
        "body": message.body,
        "sequence": message.sequence,
        "created_at": message.created_at.isoformat(),
        "time": timezone.localtime(
            message.created_at
        ).strftime("%H:%M"),
    }
