from __future__ import annotations

import hashlib
import secrets
import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def make_raw_token() -> str:
    return secrets.token_urlsafe(36)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrator"
        DISPATCHER = "dispatcher", "Dispatcher"
        SUPERVISOR = "supervisor", "Supervisor"
        WORKER = "worker", "Worker"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.WORKER)
    phone = models.CharField(max_length=32, blank=True)

    @property
    def can_manage_work_orders(self) -> bool:
        return self.role in {
            self.Role.ADMIN,
            self.Role.DISPATCHER,
            self.Role.SUPERVISOR,
        } or self.is_superuser

    @property
    def is_field_worker(self) -> bool:
        return self.role == self.Role.WORKER


class AccessToken(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="access_tokens",
    )
    name = models.CharField(max_length=120, blank=True)
    key_prefix = models.CharField(max_length=12, db_index=True)
    key_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "revoked_at"]),
            models.Index(fields=["expires_at"]),
        ]

    def is_active_token(self) -> bool:
        if self.revoked_at is not None:
            return False
        if self.expires_at is None:
            return True
        return self.expires_at > timezone.now()

    @classmethod
    def build(cls, *, user: User, name: str = "", expires_at=None) -> tuple["AccessToken", str]:
        raw_token = make_raw_token()
        token = cls(
            user=user,
            name=name,
            key_prefix=raw_token[:12],
            key_hash=hash_token(raw_token),
            expires_at=expires_at,
        )
        return token, raw_token

