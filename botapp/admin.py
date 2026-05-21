from django.contrib import admin
from .models import TelegramGroup, TelegramUser, GroupMember, InviteLink, InviteLog


@admin.register(TelegramGroup)
class TelegramGroupAdmin(admin.ModelAdmin):
    list_display = ("title", "route_name", "chat_id", "required_invites", "is_active")
    search_fields = ("title", "route_name", "chat_id")
    list_filter = ("is_active",)


@admin.register(TelegramUser)
class TelegramUserAdmin(admin.ModelAdmin):
    list_display = ("telegram_id", "username", "full_name", "total_invites", "is_blocked", "joined_at")
    search_fields = ("telegram_id", "username", "full_name")
    list_filter = ("is_blocked",)


@admin.register(GroupMember)
class GroupMemberAdmin(admin.ModelAdmin):
    list_display = ("user", "group", "invite_count", "can_write", "joined_at")
    search_fields = ("user__username", "user__full_name", "group__title")
    list_filter = ("can_write", "group")


@admin.register(InviteLink)
class InviteLinkAdmin(admin.ModelAdmin):
    list_display = ("inviter", "group", "used_count", "created_at")
    search_fields = ("inviter__username", "group__title", "invite_link")


@admin.register(InviteLog)
class InviteLogAdmin(admin.ModelAdmin):
    list_display = ("inviter", "invited_user", "group", "created_at")
    search_fields = ("inviter__username", "invited_user__username", "group__title")
    list_filter = ("group",)