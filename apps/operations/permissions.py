from __future__ import annotations

from apps.accounts.models import User


class DomainError(Exception):
    status_code = 400
    code = "domain_error"

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class DomainPermissionError(DomainError):
    status_code = 403
    code = "permission_denied"


class DomainNotFoundError(DomainError):
    status_code = 404
    code = "not_found"


class DomainValidationError(DomainError):
    status_code = 400
    code = "validation_error"


def ensure_manager(user: User) -> None:
    if not user.can_manage_work_orders:
        raise DomainPermissionError("Only dispatchers, supervisors, and administrators can perform this action.")


def ensure_worker(user: User) -> None:
    if not user.is_field_worker:
        raise DomainPermissionError("Only field workers can perform this action.")

