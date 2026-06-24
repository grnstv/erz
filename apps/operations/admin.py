from django.contrib import admin

from .models import ServiceArea, WorkerProfile, WorkOrder, WorkOrderAttachment, WorkOrderComment, WorkOrderEvent


@admin.register(ServiceArea)
class ServiceAreaAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "address", "supervisor", "is_active")
    list_filter = ("kind", "is_active")
    search_fields = ("name", "address", "external_id")


@admin.register(WorkerProfile)
class WorkerProfileAdmin(admin.ModelAdmin):
    list_display = ("employee_number", "user", "specialization", "area", "is_available")
    list_filter = ("specialization", "is_available")
    search_fields = ("employee_number", "user__username", "user__first_name", "user__last_name")


class WorkOrderEventInline(admin.TabularInline):
    model = WorkOrderEvent
    extra = 0
    readonly_fields = ("actor", "event_type", "from_status", "to_status", "comment", "payload", "created_at")
    can_delete = False


@admin.register(WorkOrder)
class WorkOrderAdmin(admin.ModelAdmin):
    list_display = ("ticket", "title", "status", "priority", "category", "area", "assigned_to", "due_at")
    list_filter = ("status", "priority", "category", "area")
    search_fields = ("ticket", "title", "description", "location_text")
    readonly_fields = ("ticket", "created_at", "updated_at")
    inlines = (WorkOrderEventInline,)


@admin.register(WorkOrderComment)
class WorkOrderCommentAdmin(admin.ModelAdmin):
    list_display = ("work_order", "author", "is_internal", "created_at")
    list_filter = ("is_internal", "created_at")
    search_fields = ("text", "work_order__ticket")


@admin.register(WorkOrderAttachment)
class WorkOrderAttachmentAdmin(admin.ModelAdmin):
    list_display = ("work_order", "uploaded_by", "kind", "file", "created_at")
    list_filter = ("kind", "created_at")

