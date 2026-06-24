from __future__ import annotations

from django.db.models import Count, Q
from django.utils import timezone

from .models import ServiceArea, WorkerProfile, WorkOrder, WorkOrderComment
from .serializers import serialize_area, serialize_comment, serialize_worker, serialize_work_order


DEFAULT_LIMIT = 50
MAX_LIMIT = 100


def _page(queryset, *, limit: int, offset: int) -> dict:
    total = queryset.count()
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": list(queryset[offset : offset + limit]),
    }


def _pagination(filters: dict) -> tuple[int, int]:
    raw_limit = filters.get("limit") or DEFAULT_LIMIT
    raw_offset = filters.get("offset") or 0
    try:
        limit = min(max(int(raw_limit), 1), MAX_LIMIT)
        offset = max(int(raw_offset), 0)
    except (TypeError, ValueError):
        limit = DEFAULT_LIMIT
        offset = 0
    return limit, offset


def list_areas(filters: dict) -> dict:
    queryset = ServiceArea.objects.select_related("supervisor").all()

    if filters.get("kind"):
        queryset = queryset.filter(kind=filters["kind"])
    if filters.get("active") in {"true", "1", "yes"}:
        queryset = queryset.filter(is_active=True)
    if filters.get("active") in {"false", "0", "no"}:
        queryset = queryset.filter(is_active=False)
    if filters.get("search"):
        search = filters["search"]
        queryset = queryset.filter(Q(name__icontains=search) | Q(address__icontains=search))

    limit, offset = _pagination(filters)
    page = _page(queryset, limit=limit, offset=offset)
    page["items"] = [serialize_area(area) for area in page["items"]]
    return page


def get_area(area_id) -> dict:
    area = ServiceArea.objects.select_related("supervisor").get(id=area_id)
    return serialize_area(area)


def list_workers(filters: dict) -> dict:
    queryset = WorkerProfile.objects.select_related("user", "area", "area__supervisor").all()

    if filters.get("area_id"):
        queryset = queryset.filter(area_id=filters["area_id"])
    if filters.get("specialization"):
        queryset = queryset.filter(specialization=filters["specialization"])
    if filters.get("available") in {"true", "1", "yes"}:
        queryset = queryset.filter(is_available=True)
    if filters.get("available") in {"false", "0", "no"}:
        queryset = queryset.filter(is_available=False)
    if filters.get("search"):
        search = filters["search"]
        queryset = queryset.filter(
            Q(user__username__icontains=search)
            | Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(employee_number__icontains=search)
        )

    limit, offset = _pagination(filters)
    page = _page(queryset, limit=limit, offset=offset)
    page["items"] = [serialize_worker(worker) for worker in page["items"]]
    return page


def list_work_orders(filters: dict) -> dict:
    queryset = WorkOrder.objects.select_related(
        "area",
        "area__supervisor",
        "created_by",
        "assigned_to",
        "assigned_by",
    )

    if filters.get("status"):
        queryset = queryset.filter(status=filters["status"])
    if filters.get("priority"):
        queryset = queryset.filter(priority=filters["priority"])
    if filters.get("category"):
        queryset = queryset.filter(category=filters["category"])
    if filters.get("area_id"):
        queryset = queryset.filter(area_id=filters["area_id"])
    if filters.get("assigned_to"):
        queryset = queryset.filter(assigned_to_id=filters["assigned_to"])
    if filters.get("overdue") in {"true", "1", "yes"}:
        queryset = queryset.filter(due_at__lt=timezone.now()).exclude(
            status__in=[WorkOrder.Status.COMPLETED, WorkOrder.Status.VERIFIED, WorkOrder.Status.CANCELED]
        )
    if filters.get("search"):
        search = filters["search"]
        queryset = queryset.filter(
            Q(ticket__icontains=search)
            | Q(title__icontains=search)
            | Q(description__icontains=search)
            | Q(location_text__icontains=search)
        )

    limit, offset = _pagination(filters)
    page = _page(queryset, limit=limit, offset=offset)
    page["items"] = [serialize_work_order(order) for order in page["items"]]
    return page


def get_work_order(work_order_id) -> dict:
    order = WorkOrder.objects.select_related(
        "area",
        "area__supervisor",
        "created_by",
        "assigned_to",
        "assigned_by",
    ).get(id=work_order_id)
    return serialize_work_order(order)


def list_comments(work_order_id, filters: dict) -> dict:
    queryset = WorkOrderComment.objects.select_related("author").filter(work_order_id=work_order_id)
    limit, offset = _pagination(filters)
    page = _page(queryset, limit=limit, offset=offset)
    page["items"] = [serialize_comment(comment) for comment in page["items"]]
    return page


def work_order_summary() -> dict:
    now = timezone.now()
    by_status = {
        row["status"]: row["count"]
        for row in WorkOrder.objects.values("status").annotate(count=Count("id")).order_by("status")
    }
    by_priority = {
        row["priority"]: row["count"]
        for row in WorkOrder.objects.values("priority").annotate(count=Count("id")).order_by("priority")
    }
    overdue_count = (
        WorkOrder.objects.filter(due_at__lt=now)
        .exclude(status__in=[WorkOrder.Status.COMPLETED, WorkOrder.Status.VERIFIED, WorkOrder.Status.CANCELED])
        .count()
    )
    active_workers_count = WorkerProfile.objects.filter(is_available=True, user__is_active=True).count()
    return {
        "total": WorkOrder.objects.count(),
        "overdue": overdue_count,
        "by_status": by_status,
        "by_priority": by_priority,
        "active_workers": active_workers_count,
    }

