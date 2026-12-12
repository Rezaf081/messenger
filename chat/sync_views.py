from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET
from django.views.decorators.cache import never_cache
from django.utils import timezone

from .models import Membership, Message


@login_required
@require_GET
@never_cache
def sync_messages(request, conversation_id):

    membership = get_object_or_404(
        Membership,
        conversation_id=conversation_id,
        user=request.user
    )

    try:
        after = int(request.GET.get("after", "0"))

        if not 0 <= after <= 9223372036854775807:
            raise ValueError

    except ValueError:
        return JsonResponse(
            {"error": "Invalid sequence"},
            status=400
        )

    records = list(
        Message.objects.filter(
            conversation_id=membership.conversation_id,
            sequence__gt=after,
            is_deleted=False
        )
        .select_related("sender")
        .order_by("sequence")[:101]
    )

    has_more = len(records) > 100
    records = records[:100]

    result = []

    for message in records:

        sender_name = "کاربر حذف‌شده"

        if message.sender:
            sender_name = (
                message.sender.display_name
                or message.sender.username
            )

        result.append({
            "id": str(message.id),
            "conversation_id": str(message.conversation_id),
            "client_message_id": str(message.client_message_id),
            "sender_id": str(message.sender_id),
            "sender_name": sender_name,
            "body": message.body,
            "sequence": message.sequence,
            "created_at": message.created_at.isoformat(),
            "time": timezone.localtime(
                message.created_at
            ).strftime("%H:%M"),
        })

    return JsonResponse({
        "messages": result,
        "has_more": has_more,
        "next_after": records[-1].sequence if records else after,
    })