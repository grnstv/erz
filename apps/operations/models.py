from __future__ import annotations

import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def make_ticket_code() -> str:
    return f"WO-{uuid.uuid4().hex[:12].upper()}"


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ServiceArea(TimestampedModel):
    class Kind(models.TextChoices):
        YARD = "yard", "Yard"
        ENTRANCE = "entrance", "Entrance"
        BUILDING = "building", "Building"
        STREET = "street", "Street"
        PLAYGROUND = "playground", "Playground"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=180)
    kind = models.CharField(max_length=24, choices=Kind.choices, default=Kind.YARD)
    address = models.CharField(max_length=255, blank=True)
    external_id = models.CharField(max_length=80, blank=True, db_index=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    supervisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="supervised_service_areas",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["kind", "is_active"]),
            models.Index(fields=["supervisor", "is_active"]),
        ]

    def __str__(self) -> str:
        return self.name


class WorkerProfile(TimestampedModel):
    class Specialization(models.TextChoices):
        JANITOR = "janitor", "Janitor"
        TECHNICIAN = "technician", "Technician"
        ELECTRICIAN = "electrician", "Electrician"
        PLUMBER = "plumber", "Plumber"
        LANDSCAPER = "landscaper", "Landscaper"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="worker_profile",
    )
    employee_number = models.CharField(max_length=40, unique=True)
    specialization = models.CharField(
        max_length=32,
        choices=Specialization.choices,
        default=Specialization.JANITOR,
    )
    area = models.ForeignKey(
        ServiceArea,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="workers",
    )
    is_available = models.BooleanField(default=True)
    shift_starts_at = models.TimeField(null=True, blank=True)
    shift_ends_at = models.TimeField(null=True, blank=True)

    class Meta:
        ordering = ["user__last_name", "user__first_name", "employee_number"]
        indexes = [
            models.Index(fields=["specialization", "is_available"]),
            models.Index(fields=["area", "is_available"]),
        ]

    def __str__(self) -> str:
        return f"{self.employee_number} - {self.user.get_full_name() or self.user.username}"


class WorkOrder(TimestampedModel):
    class Category(models.TextChoices):
        CLEANING = "cleaning", "Cleaning"
        REPAIR = "repair", "Repair"
        WASTE = "waste", "Waste removal"
        SNOW = "snow", "Snow removal"
        LANDSCAPING = "landscaping", "Landscaping"
        INSPECTION = "inspection", "Inspection"
        EMERGENCY = "emergency", "Emergency"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    class Status(models.TextChoices):
        NEW = "new", "New"
        ASSIGNED = "assigned", "Assigned"
        IN_PROGRESS = "in_progress", "In progress"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"
        CANCELED = "canceled", "Canceled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket = models.CharField(max_length=32, unique=True, default=make_ticket_code, editable=False)
    title = models.CharField(max_length=220)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=32, choices=Category.choices)
    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.NORMAL)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.NEW)
    area = models.ForeignKey(ServiceArea, on_delete=models.PROTECT, related_name="work_orders")
    location_text = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_work_orders",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assigned_work_orders",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assigned_work_orders_by_me",
    )
    planned_start_at = models.DateTimeField(null=True, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    paused_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    canceled_at = models.DateTimeField(null=True, blank=True)
    completion_comment = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)
    quality_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "due_at"]),
            models.Index(fields=["priority", "status"]),
            models.Index(fields=["assigned_to", "status"]),
            models.Index(fields=["area", "status"]),
            models.Index(fields=["created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(quality_score__isnull=True)
                    | (models.Q(quality_score__gte=1) & models.Q(quality_score__lte=5))
                ),
                name="work_order_quality_score_1_5",
            )
        ]

    def __str__(self) -> str:
        return f"{self.ticket}: {self.title}"


class WorkOrderEvent(models.Model):
    class EventType(models.TextChoices):
        CREATED = "created", "Created"
        UPDATED = "updated", "Updated"
        ASSIGNED = "assigned", "Assigned"
        STATUS_CHANGED = "status_changed", "Status changed"
        COMMENTED = "commented", "Commented"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    work_order = models.ForeignKey(WorkOrder, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="work_order_events",
    )
    event_type = models.CharField(max_length=32, choices=EventType.choices)
    from_status = models.CharField(max_length=24, blank=True)
    to_status = models.CharField(max_length=24, blank=True)
    comment = models.TextField(blank=True)
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["work_order", "created_at"]),
            models.Index(fields=["actor", "created_at"]),
        ]


class WorkOrderComment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    work_order = models.ForeignKey(WorkOrder, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="work_order_comments",
    )
    text = models.TextField()
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["work_order", "created_at"]),
            models.Index(fields=["author", "created_at"]),
        ]


class WorkOrderAttachment(models.Model):
    class Kind(models.TextChoices):
        BEFORE = "before", "Before"
        AFTER = "after", "After"
        PROOF = "proof", "Proof"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    work_order = models.ForeignKey(WorkOrder, on_delete=models.CASCADE, related_name="attachments")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="work_order_attachments",
    )
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.OTHER)
    file = models.FileField(upload_to="work-order-attachments/%Y/%m/")
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["work_order", "kind"]),
        ]

