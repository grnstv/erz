from __future__ import annotations

from dataclasses import dataclass

from django.contrib.auth import authenticate
from django.db import transaction
from django.utils import timezone

from .models import AccessToken, User, hash_token
from .serializers import serialize_user


class AuthenticationError(Exception):
    pass


@dataclass(frozen=True)
class IssuedToken:
    token: str
    user: dict


@transaction.atomic
def issue_access_token(*, user: User, name: str = "api") -> IssuedToken:
    token, raw_token = AccessToken.build(user=user, name=name)
    token.save()
    return IssuedToken(token=raw_token, user=serialize_user(user))


def authenticate_credentials(*, username: str, password: str) -> IssuedToken:
    user = authenticate(username=username, password=password)
    if user is None or not user.is_active:
        raise AuthenticationError("Invalid username or password.")
    return issue_access_token(user=user, name="password-login")


@transaction.atomic
def authenticate_access_token(raw_token: str) -> User:
    if not raw_token:
        raise AuthenticationError("Missing API token.")

    try:
        token = AccessToken.objects.select_for_update().select_related("user").get(
            key_hash=hash_token(raw_token)
        )
    except AccessToken.DoesNotExist as exc:
        raise AuthenticationError("Invalid API token.") from exc

    if not token.is_active_token() or not token.user.is_active:
        raise AuthenticationError("Inactive API token.")

    token.last_used_at = timezone.now()
    token.save(update_fields=["last_used_at"])
    return token.user

