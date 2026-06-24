from __future__ import annotations

from functools import wraps
import json
import logging

from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from apps.accounts.services import AuthenticationError, authenticate_access_token
from apps.operations.permissions import DomainError


logger = logging.getLogger(__name__)


class APIError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: dict | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


def ok(data=None, *, status: int = 200, meta: dict | None = None) -> JsonResponse:
    payload = {"data": data}
    if meta:
        payload["meta"] = meta
    return JsonResponse(payload, status=status)


def error_response(status: int, code: str, message: str, *, details: dict | None = None) -> JsonResponse:
    return JsonResponse(
        {
            "error": {
                "code": code,
                "message": message,
                "details": details or {},
            }
        },
        status=status,
    )


def parse_json_body(request: HttpRequest) -> dict:
    if not request.body:
        return {}
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise APIError(400, "invalid_json", "Request body must be valid JSON.") from exc
    if not isinstance(payload, dict):
        raise APIError(400, "invalid_json", "Request body must be a JSON object.")
    return payload


def query_params(request: HttpRequest) -> dict:
    return {key: request.GET.get(key) for key in request.GET.keys()}


async def db_call(func, *args, **kwargs):
    return await sync_to_async(func, thread_sensitive=True)(*args, **kwargs)


async def resolve_actor(request: HttpRequest):
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() not in {"bearer", "token"} or not token:
        raise APIError(401, "not_authenticated", "Bearer API token is required.")
    try:
        return await db_call(authenticate_access_token, token.strip())
    except AuthenticationError as exc:
        raise APIError(401, "not_authenticated", str(exc)) from exc


def endpoint(methods: set[str], *, auth: bool = True):
    allowed_methods = {method.upper() for method in methods}

    def decorator(view_func):
        @csrf_exempt
        @wraps(view_func)
        async def wrapper(request: HttpRequest, *args, **kwargs):
            if request.method.upper() not in allowed_methods:
                return error_response(405, "method_not_allowed", "HTTP method is not allowed.")
            try:
                request.actor = await resolve_actor(request) if auth else None
                return await view_func(request, *args, **kwargs)
            except APIError as exc:
                return error_response(exc.status_code, exc.code, exc.message, details=exc.details)
            except AuthenticationError as exc:
                return error_response(401, "not_authenticated", str(exc))
            except DomainError as exc:
                return error_response(exc.status_code, exc.code, exc.message, details=exc.details)
            except ObjectDoesNotExist:
                return error_response(404, "not_found", "Resource was not found.")
            except ValueError as exc:
                return error_response(400, "validation_error", str(exc))
            except Exception as exc:
                if settings.DEBUG:
                    raise
                logger.exception("Unhandled API error")
                return error_response(500, "internal_error", "Internal server error.")

        return wrapper

    return decorator
