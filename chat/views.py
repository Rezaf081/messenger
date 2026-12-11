
import uuid

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST, require_http_methods
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.http import HttpResponseForbidden
from django.urls import reverse

from .models import Conversation, Membership, Message, InviteLink


User = get_user_model()


# ========================================
# Home & Conversation Details
# ========================================

@login_required
def home_view(request, conversation_id=None):

    conversations = Conversation.objects.filter(
        members=request.user
    ).prefetch_related("members").order_by("-updated_at")

    active_conversation = None
    membership = None
    history = []
    can_send = False
    invite_url = None

    for conversation in conversations:

        conversation.display_title = conversation.title or "گفتگو"

        if conversation.type == Conversation.Type.PRIVATE:

            other_user = next(
                (
                    member
                    for member in conversation.members.all()
                    if member.id != request.user.id
                ),
                None
            )

            if other_user:
                conversation.display_title = (
                    other_user.display_name or other_user.username
                )

        elif conversation.type == Conversation.Type.SAVED:

            conversation.display_title = "پیام‌های ذخیره‌شده"

    if conversation_id:

        membership = get_object_or_404(
            Membership.objects.select_related("conversation"),
            conversation_id=conversation_id,
            user=request.user
        )

        active_conversation = next(
            (
                conversation
                for conversation in conversations
                if conversation.id == conversation_id
            ),
            membership.conversation
        )

        history = list(
            Message.objects.filter(
                conversation=active_conversation,
                is_deleted=False
            )
            .select_related("sender")
            .order_by("-sequence")[:50]
        )

        history.reverse()

        can_send = (
            active_conversation.type != Conversation.Type.CHANNEL
            or membership.role in [
                Membership.Role.OWNER,
                Membership.Role.ADMIN
            ]
        )

        # Group invite link

        if (
            active_conversation.type == Conversation.Type.GROUP
            and membership.role == Membership.Role.OWNER
        ):

            invite, _ = InviteLink.objects.get_or_create(
                conversation=active_conversation
            )

            if invite.is_active:

                invite_url = request.build_absolute_uri(
                    reverse(
                        "join_group",
                        kwargs={"token": invite.token}
                    )
                )

    return render(request, "chat/home.html", {
        "conversations": conversations,
        "active_conversation": active_conversation,
        "membership": membership,
        "history": history,
        "can_send": can_send,
        "invite_url": invite_url,
    })


# ========================================
# Create Private Conversation
# ========================================

@login_required
@require_POST
def start_private_chat(request):

    username = request.POST.get("username", "").strip()

    if not username:
        messages.error(request, "نام کاربری را وارد کنید.")
        return redirect("home")

    other_user = User.objects.filter(
        username=username,
        is_active=True
    ).first()

    if other_user is None:
        messages.error(request, "کاربر موردنظر پیدا نشد.")
        return redirect("home")

    if other_user.id == request.user.id:
        messages.error(request, "نمی‌توانید با خودتان گفتگو ایجاد کنید.")
        return redirect("home")

    pair = sorted([
        str(request.user.id),
        str(other_user.id)
    ])

    private_id = uuid.uuid5(
        uuid.NAMESPACE_URL,
        "messenger/private/" + "/".join(pair)
    )

    with transaction.atomic():

        conversation, created = Conversation.objects.get_or_create(
            id=private_id,
            defaults={
                "type": Conversation.Type.PRIVATE,
                "created_by": request.user,
                "is_public": False,
            }
        )

        if created:

            Membership.objects.create(
                conversation=conversation,
                user=request.user,
                role=Membership.Role.MEMBER
            )

            Membership.objects.create(
                conversation=conversation,
                user=other_user,
                role=Membership.Role.MEMBER
            )

    return redirect(
        "conversation_detail",
        conversation_id=conversation.id
    )

# ========================================
# Create Group
# ========================================

@login_required
@require_POST
def create_group(request):

    title = request.POST.get("title", "").strip()

    if not title or len(title) > 150:

        messages.error(request, "نام گروه معتبر نیست.")
        return redirect("home")

    with transaction.atomic():

        conversation = Conversation.objects.create(
            title=title,
            type=Conversation.Type.GROUP,
            created_by=request.user,
            is_public=False
        )

        Membership.objects.create(
            conversation=conversation,
            user=request.user,
            role=Membership.Role.OWNER
        )

        InviteLink.objects.create(
            conversation=conversation
        )

    return redirect(
        "conversation_detail",
        conversation_id=conversation.id
    )


# ========================================
# Join Group Using Invite Link
# ========================================

@login_required
@require_http_methods(["GET", "POST"])
def join_group(request, token):

    invite = get_object_or_404(
        InviteLink.objects.select_related("conversation"),
        token=token,
        is_active=True,
        conversation__type=Conversation.Type.GROUP
    )

    conversation = invite.conversation

    already_member = Membership.objects.filter(
        conversation=conversation,
        user=request.user
    ).exists()

    if already_member:

        return redirect(
            "conversation_detail",
            conversation_id=conversation.id
        )

    if request.method == "POST":

        Membership.objects.get_or_create(
            conversation=conversation,
            user=request.user,
            defaults={
                "role": Membership.Role.MEMBER
            }
        )

        return redirect(
            "conversation_detail",
            conversation_id=conversation.id
        )

    return render(request, "chat/join.html", {
        "conversation": conversation,
    })


# ========================================
# Send Message
# ========================================

@login_required
@require_POST
def send_message(request, conversation_id):

    from asgiref.sync import async_to_sync
    from channels.layers import get_channel_layer
    from django.core.exceptions import ValidationError
    from django.db import DatabaseError

    from .services import save_message

    try:

        message = save_message(
            user=request.user,
            conversation_id=conversation_id,
            body=request.POST.get("body", "")
        )

    except ValidationError:

        messages.error(request, "متن پیام معتبر نیست.")

    except DatabaseError:

        messages.error(request, "خطا در ذخیره پیام.")

    else:

        channel_layer = get_channel_layer()

        async_to_sync(channel_layer.group_send)(
            f"chat_{conversation_id}",
            {
                "type": "chat.message",
                "message": message
            }
        )

    return redirect(
        "conversation_detail",
        conversation_id=conversation_id
    )