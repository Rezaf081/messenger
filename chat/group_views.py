
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.http import HttpResponseForbidden, HttpResponseBadRequest
from django.db import transaction

from .models import Conversation, Membership


# ========================================
# Group Members
# ========================================

@login_required
def group_members(request, conversation_id):

    membership = get_object_or_404(
        Membership.objects.select_related("conversation"),
        conversation_id=conversation_id,
        conversation__type=Conversation.Type.GROUP,
        user=request.user
    )

    conversation = membership.conversation

    members = Membership.objects.filter(
        conversation=conversation
    ).select_related("user").order_by("joined_at")

    return render(request, "chat/members.html", {
        "conversation": conversation,
        "membership": membership,
        "members": members,
        "member_count": members.count(),
    })


# ========================================
# Manage Group Members
# ========================================

@login_required
@require_POST
@transaction.atomic
def manage_member(request, conversation_id, member_id):

    membership = get_object_or_404(
        Membership,
        conversation_id=conversation_id,
        conversation__type=Conversation.Type.GROUP,
        user=request.user
    )

    # Check permissions

    if membership.role not in [
        Membership.Role.OWNER,
        Membership.Role.ADMIN
    ]:
        return HttpResponseForbidden(
            "شما دسترسی مدیریت اعضای گروه را ندارید."
        )

    target = get_object_or_404(
        Membership.objects.select_related("user"),
        id=member_id,
        conversation_id=conversation_id
    )

    action = request.POST.get("action", "").strip()

    # Protect group owner

    if target.role == Membership.Role.OWNER:
        return HttpResponseForbidden(
            "تغییر دسترسی مالک گروه مجاز نیست."
        )

    # Prevent self-management

    if target.user_id == request.user.id:
        return HttpResponseForbidden(
            "این عملیات روی حساب خودتان مجاز نیست."
        )

    # Promote member

    if action == "promote":

        if membership.role != Membership.Role.OWNER:
            return HttpResponseForbidden(
                "فقط مالک گروه می‌تواند مدیر تعیین کند."
            )

        target.role = Membership.Role.ADMIN
        target.save(update_fields=["role"])

        messages.success(
            request,
            "کاربر به مدیر گروه ارتقا یافت."
        )

    # Demote admin

    elif action == "demote":

        if membership.role != Membership.Role.OWNER:
            return HttpResponseForbidden(
                "فقط مالک گروه می‌تواند مدیریت را لغو کند."
            )

        target.role = Membership.Role.MEMBER
        target.save(update_fields=["role"])

        messages.success(
            request,
            "دسترسی مدیریت کاربر حذف شد."
        )

    # Remove member

    elif action == "remove":

        if (
            membership.role == Membership.Role.ADMIN
            and target.role != Membership.Role.MEMBER
        ):
            return HttpResponseForbidden(
                "اجازه اخراج این کاربر را ندارید."
            )

        target.delete()

        messages.success(
            request,
            "کاربر از گروه اخراج شد."
        )

    # Invalid action

    else:

        return HttpResponseBadRequest(
            "عملیات نامعتبر است."
        )

    return redirect(
        "group_members",
        conversation_id=conversation_id
    )
