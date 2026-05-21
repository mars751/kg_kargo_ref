from django.db import models


class TelegramGroup(models.Model):
    title = models.CharField(max_length=255)
    chat_id = models.BigIntegerField(unique=True)
    route_name = models.CharField(max_length=255)

    is_active = models.BooleanField(default=True)
    required_invites = models.PositiveIntegerField(default=10)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Группа"
        verbose_name_plural = "Группалар"

    def __str__(self):
        return self.title


class TelegramUser(models.Model):
    telegram_id = models.BigIntegerField(unique=True)
    username = models.CharField(max_length=255, blank=True, null=True)
    full_name = models.CharField(max_length=255, blank=True, null=True)

    total_invites = models.PositiveIntegerField(default=0)
    is_blocked = models.BooleanField(default=False)

    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Колдонуучу"
        verbose_name_plural = "Колдонуучулар"

    def __str__(self):
        return self.full_name or str(self.telegram_id)


class GroupMember(models.Model):
    user = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name="memberships"
    )
    group = models.ForeignKey(
        TelegramGroup,
        on_delete=models.CASCADE,
        related_name="members"
    )

    invite_count = models.PositiveIntegerField(default=0)
    can_write = models.BooleanField(default=False)

    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "group")
        verbose_name = "Группа мүчөсү"
        verbose_name_plural = "Группа мүчөлөрү"

    def __str__(self):
        return f"{self.user} -> {self.group}"


class InviteLink(models.Model):
    inviter = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name="invite_links"
    )
    group = models.ForeignKey(
        TelegramGroup,
        on_delete=models.CASCADE,
        related_name="invite_links"
    )

    invite_link = models.TextField(unique=True)
    used_count = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Инвайт ссылка"
        verbose_name_plural = "Инвайт ссылкалар"

    def __str__(self):
        return f"{self.inviter} -> {self.group.title}"


class InviteLog(models.Model):
    inviter = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name="sent_invites"
    )
    invited_user = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name="invited_by_logs"
    )
    group = models.ForeignKey(
        TelegramGroup,
        on_delete=models.CASCADE,
        related_name="invite_logs"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("inviter", "invited_user", "group")
        verbose_name = "Чакыруу тарыхы"
        verbose_name_plural = "Чакыруу тарыхтары"

    def __str__(self):
        return f"{self.inviter} invited {self.invited_user}"