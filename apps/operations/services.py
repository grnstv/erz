from __future__ import annotations

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime, parse_time

from apps.accounts.models import User

from .models import ServiceArea, WorkerProfile, WorkOrder, WorkOrderComment, WorkOrderEvent
from .permissions import DomainNotFoundError, DomainPermissionError, DomainValidationError, ensure_manager
from .serializers import serialize_area, serialize_comment, serialize_worker, serialize_work_order


MANAGER_TARGET_STATUSES = {
    WorkOrder.Status.CANCELED,
    WorkOrder.Status.VERIFIED,
    WorkOrder.Status.REJECTED,
}
WORKER_TARGET_STATUSES = {
    WorkOrder.Status.IN_PROGRESS,
    WorkOrder.Status.PAUSED,
    WorkOrder.Status.COMPLETED,
}
ALLOWED_TRANSITIONS = {
    WorkOrder.Status.NEW: {WorkOrder.Status.ASSIGNED, WorkOrder.Status.CANCELED},
    WorkOrder.Status.ASSIGNED: {WorkOrder.Status.IN_PROGRESS, WorkOrder.Status.CANCELED},
    WorkOrder.Status.IN_PROGRESS: {WorkOrder.Status.PAUSED, WorkOrder.Status.COMPLETED, WorkOrder.Status.CANCELED},
    WorkOrder.Status.PAUSED: {WorkOrder.Status.IN_PROGRESS, WorkOrder.Status.CANCELED},
    WorkOrder.Status.COMPLETED: {WorkOrder.Status.VERIFIED, WorkOrder.Status.REJECTED},
    WorkOrder.Status.REJECTED: {WorkOrder.Status.ASSIGNED, WorkOrder.Status.CANCELED},
    WorkOrder.Status.VERIFIED: set(),
    WorkOrder.Status.CANCELED: set(),
}


def _required(data: dict, key: str) -> str:
    value = data.get(key)
    if value in (None, ""):
        raise DomainValidationError(f"`{key}` is required.", details={key: "required"})
    return value


def _choice(value: str | None, choices: list[str], field: str, default: str | None = None) -> str:
    selected = value or default
    if selected not in choices:
        raise DomainValidationError(f"`{field}` has invalid value.", details={field: "invalid_choice"})
    return selected


def _datetime_or_none(value: str | None, field: str):
    if not value:
        return None
    parsed = parse_datetime(value)
    if parsed is None:
        raise DomainValidationError(f"`{field}` must be an ISO 8601 datetime.", details={field: "invalid_datetime"})
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _time_or_none(value: str | None, field: str):
    if not value:
        return None
    parsed = parse_time(value)
    if parsed is None:
        raise DomainValidationError(f"`{field}` must use HH:MM[:ss] format.", details={field: "invalid_time"})
    return parsed


def _get_area(area_id) -> ServiceArea:
    try:
        return ServiceArea.objects.get(id=area_id, is_active=True)
    except ServiceArea.DoesNotExist as exc:
        raise DomainNotFoundError("Service area was not found.") from exc


def _get_worker_user(user_id) -> User:
    UserModel = get_user_model()
    try:
        user = UserModel.objects.get(id=user_id, role=User.Role.WORKER, is_active=True)
    except UserModel.DoesNotExist as exc:
        raise DomainNotFoundError("Worker was not found.") from exc
    return user


def _load_order_for_update(work_order_id) -> WorkOrder:
    try:
        return (
            WorkOrder.objects.select_for_update()
            .select_related("area", "area__supervisor", "created_by", "assigned_to", "assigned_by")
            .get(id=work_order_id)
        )
    except WorkOrder.DoesNotExist as exc:
        raise DomainNotFoundError("Work order was not found.") from exc


def _record_event(
    *,
    order: WorkOrder,
    actor: User,
    event_type: str,
    from_status: str = "",
    to_status: str = "",
    comment: str = "",
    payload: dict | None = None,
) -> WorkOrderEvent:
    return WorkOrderEvent.objects.create(
        work_order=order,
        actor=actor,
        event_type=event_type,
        from_status=from_status,
        to_status=to_status,
        comment=comment,
        payload=payload or {},
    )


@transaction.atomic
def create_area(data: dict, actor: User) -> dict:
    ensure_manager(actor)
    supervisor = None
    if data.get("supervisor_id"):
        UserModel = get_user_model()
        try:
            supervisor = UserModel.objects.get(id=data["supervisor_id"], is_active=True)
        except UserModel.DoesNotExist as exc:
            raise DomainNotFoundError("Supervisor was not found.") from exc
        if supervisor.role not in {User.Role.SUPERVISOR, User.Role.ADMIN} and not supervisor.is_superuser:
            raise DomainValidationError("`supervisor_id` must point to a supervisor or administrator.")

    area = ServiceArea.objects.create(
        name=_required(data, "name"),
        kind=_choice(data.get("kind"), ServiceArea.Kind.values, "kind", ServiceArea.Kind.YARD),
        address=data.get("address", ""),
        external_id=data.get("external_id", ""),
        latitude=data.get("latitude") or None,
        longitude=data.get("longitude") or None,
        supervisor=supervisor,
        is_active=data.get("is_active", True),
    )
    return serialize_area(area)


@transaction.atomic
def update_area(area_id, data: dict, actor: User) -> dict:
    ensure_manager(actor)
    try:
        area = ServiceArea.objects.select_for_update().select_related("supervisor").get(id=area_id)
    except ServiceArea.DoesNotExist as exc:
        raise DomainNotFoundError("Service area was not found.") from exc

    editable = {"name", "kind", "address", "external_id", "latitude", "longitude", "is_active"}
    for field in editable:
        if field in data:
            if field == "kind":
                setattr(area, field, _choice(data[field], ServiceArea.Kind.values, field))
            else:
                setattr(area, field, data[field])
    if "supervisor_id" in data:
        if data["supervisor_id"] is None:
            area.supervisor = None
        else:
            UserModel = get_user_model()
            try:
                supervisor = UserModel.objects.get(id=data["supervisor_id"], is_active=True)
            except UserModel.DoesNotExist as exc:
                raise DomainNotFoundError("Supervisor was not found.") from exc
            if supervisor.role not in {User.Role.SUPERVISOR, User.Role.ADMIN} and not supervisor.is_superuser:
                raise DomainValidationError("`supervisor_id` must point to a supervisor or administrator.")
            area.supervisor = supervisor
    area.save()
    return serialize_area(area)


@transaction.atomic
def create_worker(data: dict, actor: User) -> dict:
    ensure_manager(actor)
    UserModel = get_user_model()

    area = _get_area(data["area_id"]) if data.get("area_id") else None
    password = data.get("password")
    user = UserModel.objects.create_user(
        username=_required(data, "username"),
        password=password,
        first_name=data.get("first_name", ""),
        last_name=data.get("last_name", ""),
        email=data.get("email", ""),
        role=User.Role.WORKER,
        phone=data.get("phone", ""),
    )
    if not password:
        user.set_unusable_password()
        user.save(update_fields=["password"])

    profile = WorkerProfile.objects.create(
        user=user,
        employee_number=_required(data, "employee_number"),
        specialization=_choice(
            data.get("specialization"),
            WorkerProfile.Specialization.values,
            "specialization",
            WorkerProfile.Specialization.JANITOR,
        ),
        area=area,
        is_available=data.get("is_available", True),
        shift_starts_at=_time_or_none(data.get("shift_starts_at"), "shift_starts_at"),
        shift_ends_at=_time_or_none(data.get("shift_ends_at"), "shift_ends_at"),
    )
    return serialize_worker(profile)


@transaction.atomic
def create_work_order(data: dict, actor: User) -> dict:
    ensure_manager(actor)
    area = _get_area(_required(data, "area_id"))
    assigned_to = _get_worker_user(data["assigned_to"]) if data.get("assigned_to") else None
    status = WorkOrder.Status.ASSIGNED if assigned_to else WorkOrder.Status.NEW

    order = WorkOrder.objects.create(
        title=_required(data, "title"),
        description=data.get("description", ""),
        category=_choice(data.get("category"), WorkOrder.Category.values, "category", WorkOrder.Category.CLEANING),
        priority=_choice(data.get("priority"), WorkOrder.Priority.values, "priority", WorkOrder.Priority.NORMAL),
        status=status,
        area=area,
        location_text=data.get("location_text", ""),
        latitude=data.get("latitude") or None,
        longitude=data.get("longitude") or None,
        created_by=actor,
        assigned_to=assigned_to,
        assigned_by=actor if assigned_to else None,
        planned_start_at=_datetime_or_none(data.get("planned_start_at"), "planned_start_at"),
        due_at=_datetime_or_none(data.get("due_at"), "due_at"),
    )
    _record_event(
        order=order,
        actor=actor,
        event_type=WorkOrderEvent.EventType.CREATED,
        to_status=order.status,
        payload={"assigned_to": assigned_to.id if assigned_to else None},
    )
    if assigned_to:
        _record_event(
            order=order,
            actor=actor,
            event_type=WorkOrderEvent.EventType.ASSIGNED,
            to_status=order.status,
            payload={"assigned_to": assigned_to.id},
        )
    return serialize_work_order(order)


@transaction.atomic
def update_work_order(work_order_id, data: dict, actor: User) -> dict:
    ensure_manager(actor)
    order = _load_order_for_update(work_order_id)
    if order.status in {WorkOrder.Status.VERIFIED, WorkOrder.Status.CANCELED}:
        raise DomainValidationError("Closed work orders cannot be edited.")

    editable = {
        "title",
        "description",
        "category",
        "priority",
        "location_text",
        "latitude",
        "longitude",
    }
    for field in editable:
        if field in data:
            if field == "category":
                setattr(order, field, _choice(data[field], WorkOrder.Category.values, field))
            elif field == "priority":
                setattr(order, field, _choice(data[field], WorkOrder.Priority.values, field))
            else:
                setattr(order, field, data[field])
    if "area_id" in data:
        order.area = _get_area(data["area_id"])
    if "planned_start_at" in data:
        order.planned_start_at = _datetime_or_none(data.get("planned_start_at"), "planned_start_at")
    if "due_at" in data:
        order.due_at = _datetime_or_none(data.get("due_at"), "due_at")

    order.save()
    _record_event(order=order, actor=actor, event_type=WorkOrderEvent.EventType.UPDATED)
    return serialize_work_order(order)


@transaction.atomic
def assign_work_order(work_order_id, data: dict, actor: User) -> dict:
    ensure_manager(actor)
    order = _load_order_for_update(work_order_id)
    if order.status not in {WorkOrder.Status.NEW, WorkOrder.Status.ASSIGNED, WorkOrder.Status.REJECTED}:
        raise DomainValidationError("Only new, assigned, or rejected work orders can be reassigned.")

    assignee = _get_worker_user(_required(data, "assigned_to"))
    previous_status = order.status
    order.assigned_to = assignee
    order.assigned_by = actor
    order.status = WorkOrder.Status.ASSIGNED
    if "planned_start_at" in data:
        order.planned_start_at = _datetime_or_none(data.get("planned_start_at"), "planned_start_at")
    if "due_at" in data:
        order.due_at = _datetime_or_none(data.get("due_at"), "due_at")
    order.rejection_reason = ""
    order.rejected_at = None
    order.save()

    _record_event(
        order=order,
        actor=actor,
        event_type=WorkOrderEvent.EventType.ASSIGNED,
        from_status=previous_status,
        to_status=order.status,
        comment=data.get("comment", ""),
        payload={"assigned_to": assignee.id},
    )
    return serialize_work_order(order)


def _ensure_transition_allowed(order: WorkOrder, target_status: str, actor: User) -> None:
    if target_status not in WorkOrder.Status.values:
        raise DomainValidationError("Unknown work order status.", details={"status": "invalid_choice"})
    if target_status not in ALLOWED_TRANSITIONS[order.status]:
        raise DomainValidationError(f"Cannot move work order from `{order.status}` to `{target_status}`.")

    if actor.is_field_worker:
        if order.assigned_to_id != actor.id:
            raise DomainPermissionError("Workers can update only work orders assigned to them.")
        if target_status not in WORKER_TARGET_STATUSES:
            raise DomainPermissionError("Workers cannot perform this status transition.")
        return

    if actor.can_manage_work_orders:
        if target_status in WORKER_TARGET_STATUSES and order.assigned_to_id != actor.id:
            raise DomainPermissionError("Managers should assign field execution to workers instead of impersonating them.")
        if target_status in MANAGER_TARGET_STATUSES or target_status == WorkOrder.Status.CANCELED:
            return

    raise DomainPermissionError("You cannot perform this status transition.")


@transaction.atomic
def transition_work_order(work_order_id, data: dict, actor: User) -> dict:
    order = _load_order_for_update(work_order_id)
    target_status = _required(data, "status")
    _ensure_transition_allowed(order, target_status, actor)

    now = timezone.now()
    previous_status = order.status
    comment = data.get("comment", "")

    order.status = target_status
    if target_status == WorkOrder.Status.IN_PROGRESS:
        order.started_at = order.started_at or now
        order.paused_at = None
    elif target_status == WorkOrder.Status.PAUSED:
        order.paused_at = now
    elif target_status == WorkOrder.Status.COMPLETED:
        order.completed_at = now
        order.completion_comment = comment
    elif target_status == WorkOrder.Status.VERIFIED:
        order.verified_at = now
        if data.get("quality_score") is not None:
            score = int(data["quality_score"])
            if score < 1 or score > 5:
                raise DomainValidationError("`quality_score` must be from 1 to 5.")
            order.quality_score = score
    elif target_status == WorkOrder.Status.REJECTED:
        if not comment:
            raise DomainValidationError("`comment` is required when rejecting a completed work order.")
        order.rejected_at = now
        order.rejection_reason = comment
    elif target_status == WorkOrder.Status.CANCELED:
        order.canceled_at = now

    order.save()
    _record_event(
        order=order,
        actor=actor,
        event_type=WorkOrderEvent.EventType.STATUS_CHANGED,
        from_status=previous_status,
        to_status=target_status,
        comment=comment,
        payload={"quality_score": order.quality_score},
    )
    return serialize_work_order(order)


@transaction.atomic
def add_comment(work_order_id, data: dict, actor: User) -> dict:
    try:
        order = WorkOrder.objects.select_for_update().get(id=work_order_id)
    except WorkOrder.DoesNotExist as exc:
        raise DomainNotFoundError("Work order was not found.") from exc

    if actor.is_field_worker and order.assigned_to_id != actor.id:
        raise DomainPermissionError("Workers can comment only on work orders assigned to them.")

    comment = WorkOrderComment.objects.create(
        work_order=order,
        author=actor,
        text=_required(data, "text"),
        is_internal=bool(data.get("is_internal", False)) and actor.can_manage_work_orders,
    )
    _record_event(
        order=order,
        actor=actor,
        event_type=WorkOrderEvent.EventType.COMMENTED,
        comment=comment.text,
        payload={"comment_id": str(comment.id), "is_internal": comment.is_internal},
    )
    return serialize_comment(comment)
