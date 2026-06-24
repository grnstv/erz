from __future__ import annotations

from django.utils import timezone

from apps.accounts.serializers import serialize_user
from apps.accounts.services import authenticate_credentials
from apps.operations import selectors, services
from apps.operations.permissions import ensure_manager

from .responses import APIError, db_call, endpoint, ok, parse_json_body, query_params
from .schema import openapi_schema


@endpoint({"GET"}, auth=False)
async def health(request):
    return ok({"status": "ok", "time": timezone.now().isoformat()})


@endpoint({"GET"}, auth=False)
async def schema(request):
    return ok(openapi_schema())


@endpoint({"POST"}, auth=False)
async def auth_token(request):
    payload = parse_json_body(request)
    username = payload.get("username")
    password = payload.get("password")
    if not username or not password:
        raise APIError(400, "validation_error", "`username` and `password` are required.")
    issued = await db_call(authenticate_credentials, username=username, password=password)
    return ok({"token": issued.token, "user": issued.user})


@endpoint({"GET"})
async def auth_me(request):
    return ok(serialize_user(request.actor))


@endpoint({"GET", "POST"})
async def areas_collection(request):
    if request.method == "GET":
        page = await db_call(selectors.list_areas, query_params(request))
        return ok(page)

    payload = parse_json_body(request)
    area = await db_call(services.create_area, payload, request.actor)
    return ok(area, status=201)


@endpoint({"GET", "PATCH"})
async def area_detail(request, area_id):
    if request.method == "GET":
        area = await db_call(selectors.get_area, area_id)
        return ok(area)

    payload = parse_json_body(request)
    area = await db_call(services.update_area, area_id, payload, request.actor)
    return ok(area)


@endpoint({"GET", "POST"})
async def workers_collection(request):
    if request.method == "GET":
        page = await db_call(selectors.list_workers, query_params(request))
        return ok(page)

    payload = parse_json_body(request)
    worker = await db_call(services.create_worker, payload, request.actor)
    return ok(worker, status=201)


@endpoint({"GET", "POST"})
async def work_orders_collection(request):
    if request.method == "GET":
        page = await db_call(selectors.list_work_orders, query_params(request))
        return ok(page)

    payload = parse_json_body(request)
    order = await db_call(services.create_work_order, payload, request.actor)
    return ok(order, status=201)


@endpoint({"GET", "PATCH"})
async def work_order_detail(request, work_order_id):
    if request.method == "GET":
        order = await db_call(selectors.get_work_order, work_order_id)
        return ok(order)

    payload = parse_json_body(request)
    order = await db_call(services.update_work_order, work_order_id, payload, request.actor)
    return ok(order)


@endpoint({"POST"})
async def work_order_assign(request, work_order_id):
    payload = parse_json_body(request)
    order = await db_call(services.assign_work_order, work_order_id, payload, request.actor)
    return ok(order)


@endpoint({"POST"})
async def work_order_transition(request, work_order_id):
    payload = parse_json_body(request)
    order = await db_call(services.transition_work_order, work_order_id, payload, request.actor)
    return ok(order)


@endpoint({"GET", "POST"})
async def work_order_comments(request, work_order_id):
    if request.method == "GET":
        page = await db_call(selectors.list_comments, work_order_id, query_params(request))
        return ok(page)

    payload = parse_json_body(request)
    comment = await db_call(services.add_comment, work_order_id, payload, request.actor)
    return ok(comment, status=201)


@endpoint({"GET"})
async def summary_report(request):
    await db_call(ensure_manager, request.actor)
    summary = await db_call(selectors.work_order_summary)
    return ok(summary)

