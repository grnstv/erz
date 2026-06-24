from django.urls import path

from . import views


urlpatterns = [
    path("health/", views.health, name="api-health"),
    path("schema/", views.schema, name="api-schema"),
    path("auth/token/", views.auth_token, name="api-auth-token"),
    path("auth/me/", views.auth_me, name="api-auth-me"),
    path("areas/", views.areas_collection, name="api-areas"),
    path("areas/<uuid:area_id>/", views.area_detail, name="api-area-detail"),
    path("workers/", views.workers_collection, name="api-workers"),
    path("work-orders/", views.work_orders_collection, name="api-work-orders"),
    path("work-orders/<uuid:work_order_id>/", views.work_order_detail, name="api-work-order-detail"),
    path("work-orders/<uuid:work_order_id>/assign/", views.work_order_assign, name="api-work-order-assign"),
    path("work-orders/<uuid:work_order_id>/transition/", views.work_order_transition, name="api-work-order-transition"),
    path("work-orders/<uuid:work_order_id>/comments/", views.work_order_comments, name="api-work-order-comments"),
    path("reports/summary/", views.summary_report, name="api-summary-report"),
]

