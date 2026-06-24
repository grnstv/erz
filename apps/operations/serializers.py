from __future__ import annotations

from django.utils import timezone

from apps.accounts.serializers import serialize_user

from .models import ServiceArea, WorkerProfile, WorkOrder, WorkOrderComment, WorkOrderEvent


def serialize_area(area: ServiceArea) -> dict:
    return {
        "id": str(area.id),
        "name": area.name,
        "kind": area.kind,
        "address": area.address,
        "external_id": area.external_id,
        "latitude": str(area.latitude) if area.latitude is not None else None,
        "longitude": str(area.longitude) if area.longitude is not None else None,
        "supervisor": serialize_user(area.supervisor) if area.supervisor else None,
        "is_active": area.is_active,
        "created_at": area.created_at.isoformat(),
        "updated_at": area.updated_at.isoformat(),
    }


def serialize_worker(profile: WorkerProfile) -> dict:
    return {
        "id": str(profile.id),
        "user": serialize_user(profile.user),
        "employee_number": profile.employee_number,
        "specialization": profile.specialization,
        "area": serialize_area(profile.area) if profile.area else None,
        "is_available": profile.is_available,
        "shift_starts_at": profile.shift_starts_at.isoformat() if profile.shift_starts_at else None,
        "shift_ends_at": profile.shift_ends_at.isoformat() if profile.shift_ends_at else None,
        "created_at": profile.created_at.isoformat(),
        "updated_at": profile.updated_at.isoformat(),
    }


def serialize_work_order(order: WorkOrder) -> dict:
    is_overdue = (
        order.due_at is not None
        and order.due_at < timezone.now()
        and order.status not in {WorkOrder.Status.COMPLETED, WorkOrder.Status.VERIFIED, WorkOrder.Status.CANCELED}
    )
    return {
        "id": str(order.id),
        "ticket": order.ticket,
        "title": order.title,
        "description": order.description,
        "category": order.category,
        "priority": order.priority,
        "status": order.status,
        "area": serialize_area(order.area),
        "location_text": order.location_text,
        "latitude": str(order.latitude) if order.latitude is not None else None,
        "longitude": str(order.longitude) if order.longitude is not None else None,
        "created_by": serialize_user(order.created_by),
        "assigned_to": serialize_user(order.assigned_to) if order.assigned_to else None,
        "assigned_by": serialize_user(order.assigned_by) if order.assigned_by else None,
        "planned_start_at": order.planned_start_at.isoformat() if order.planned_start_at else None,
        "due_at": order.due_at.isoformat() if order.due_at else None,
        "started_at": order.started_at.isoformat() if order.started_at else None,
        "paused_at": order.paused_at.isoformat() if order.paused_at else None,
        "completed_at": order.completed_at.isoformat() if order.completed_at else None,
        "verified_at": order.verified_at.isoformat() if order.verified_at else None,
        "rejected_at": order.rejected_at.isoformat() if order.rejected_at else None,
        "canceled_at": order.canceled_at.isoformat() if order.canceled_at else None,
        "completion_comment": order.completion_comment,
        "rejection_reason": order.rejection_reason,
        "quality_score": order.quality_score,
        "is_overdue": is_overdue,
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
    }


def serialize_comment(comment: WorkOrderComment) -> dict:
    return {
        "id": str(comment.id),
        "work_order_id": str(comment.work_order_id),
        "author": serialize_user(comment.author) if comment.author else None,
        "text": comment.text,
        "is_internal": comment.is_internal,
        "created_at": comment.created_at.isoformat(),
    }


def serialize_event(event: WorkOrderEvent) -> dict:
    return {
        "id": str(event.id),
        "work_order_id": str(event.work_order_id),
        "actor": serialize_user(event.actor) if event.actor else None,
        "event_type": event.event_type,
        "from_status": event.from_status,
        "to_status": event.to_status,
        "comment": event.comment,
        "payload": event.payload,
        "created_at": event.created_at.isoformat(),
    }

