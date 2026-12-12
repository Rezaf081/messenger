from django.urls import path

from . import views
from . import group_views
from . import sync_views


urlpatterns = [
    path("", views.home_view, name="home"),

    path(
        "conversation/new/",
        views.start_private_chat,
        name="start_private_chat"
    ),

    path(
        "conversation/<uuid:conversation_id>/",
        views.home_view,
        name="conversation_detail"
    ),

    path(
        "conversation/<uuid:conversation_id>/send/",
        views.send_message,
        name="send_message"
    ),

    path(
        "conversation/<uuid:conversation_id>/sync/",
        sync_views.sync_messages,
        name="sync_messages"
    ),

    path(
        "group/create/",
        views.create_group,
        name="create_group"
    ),

    path(
        "join/<uuid:token>/",
        views.join_group,
        name="join_group"
    ),

    path(
        "group/<uuid:conversation_id>/members/",
        group_views.group_members,
        name="group_members"
    ),

    path(
        "group/<uuid:conversation_id>/members/<int:member_id>/",
        group_views.manage_member,
        name="manage_member"
    ),
]