from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import AccessToken, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Municipal profile", {"fields": ("role", "phone")}),
    )
    list_display = ("username", "email", "role", "phone", "is_active", "is_staff")
    list_filter = UserAdmin.list_filter + ("role",)


@admin.register(AccessToken)
class AccessTokenAdmin(admin.ModelAdmin):
    list_display = ("key_prefix", "user", "name", "created_at", "last_used_at", "expires_at", "revoked_at")
    list_filter = ("revoked_at", "created_at", "last_used_at")
    search_fields = ("key_prefix", "user__username")
    readonly_fields = ("key_hash", "key_prefix", "created_at", "last_used_at")

