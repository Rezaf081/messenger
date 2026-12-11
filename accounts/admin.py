from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    list_display = (
        "username",
        "display_name",
        "is_active",
        "is_staff",
        "last_seen",
    )

    search_fields = (
        "username",
        "display_name",
    )

    fieldsets = UserAdmin.fieldsets + (
        (
            "Messenger Profile",
            {
                "fields": (
                    "display_name",
                    "avatar",
                    "last_seen",
                )
            },
        ),
    )