
from asgiref.sync import async_to_sync
from channels.generic.websocket import JsonWebsocketConsumer

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError

from .models import Membership
from .services import save_message


class ChatConsumer(JsonWebsocketConsumer):

    def connect(self):

        self.user = self.scope["user"]

        self.conversation_id = self.scope[
            "url_route"
        ]["kwargs"]["conversation_id"]

        if not self.user.is_authenticated:
            self.close()
            return

        if not self.has_access():
            self.close()
            return

        self.group_name = (
            f"chat_{self.conversation_id}"
        )

        async_to_sync(
            self.channel_layer.group_add
        )(
            self.group_name,
            self.channel_name
        )

        self.accept()

        self.send_json({
            "event": "connection.ready"
        })


    def disconnect(self, close_code):

        if hasattr(self, "group_name"):

            async_to_sync(
                self.channel_layer.group_discard
            )(
                self.group_name,
                self.channel_name
            )


    def has_access(self):

        return Membership.objects.filter(
            conversation_id=self.conversation_id,
            user_id=self.user.id,
            user__is_active=True
        ).exists()


    def receive_json(self, content, **kwargs):

        if not self.has_access():
            self.close(code=4403)
            return

        if not isinstance(content, dict):
            return

        event = content.get("event")

        if event != "message.send":

            self.send_json({
                "event": "error",
                "message": "رخداد نامعتبر است."
            })

            return

        try:

            message = save_message(
                user=self.user,
                conversation_id=self.conversation_id,
                body=content.get("body", ""),
                client_message_id=content.get(
                    "client_message_id"
                )
            )

        except (PermissionDenied, ValidationError):

            self.send_json({
                "event": "error",
                "message": "ارسال پیام مجاز نیست یا متن معتبر نیست."
            })

            return

        except DatabaseError:

            self.send_json({
                "event": "error",
                "message": "خطای دیتابیس؛ دوباره تلاش کنید."
            })

            return

        self.send_json({
            "event": "message.ack",
            "message": message
        })

        async_to_sync(
            self.channel_layer.group_send
        )(
            self.group_name,
            {
                "type": "chat.message",
                "message": message
            }
        )


    def chat_message(self, event):

        if not self.has_access():
            self.close(code=4403)
            return

        self.send_json({
            "event": "message.new",
            "message": event["message"]
        })
