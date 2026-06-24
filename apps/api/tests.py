from __future__ import annotations

import json

from asgiref.sync import sync_to_async
from django.test import AsyncClient, TestCase

from apps.accounts.models import User
from apps.accounts.services import issue_access_token
from apps.operations.models import ServiceArea, WorkerProfile, WorkOrder


class WorkOrderApiTests(TestCase):
    def setUp(self) -> None:
        self.dispatcher = User.objects.create_user(
            username="dispatcher",
            password="secret",
            role=User.Role.DISPATCHER,
        )
        self.supervisor = User.objects.create_user(
            username="supervisor",
            password="secret",
            role=User.Role.SUPERVISOR,
        )
        self.worker = User.objects.create_user(
            username="worker",
            password="secret",
            first_name="Ivan",
            last_name="Petrov",
            role=User.Role.WORKER,
        )
        self.area = ServiceArea.objects.create(
            name="Building 12 yard",
            kind=ServiceArea.Kind.YARD,
            address="Lenina 12",
            supervisor=self.supervisor,
        )
        WorkerProfile.objects.create(
            user=self.worker,
            employee_number="JAN-001",
            specialization=WorkerProfile.Specialization.JANITOR,
            area=self.area,
        )
        self.dispatcher_token = issue_access_token(user=self.dispatcher).token
        self.supervisor_token = issue_access_token(user=self.supervisor).token
        self.worker_token = issue_access_token(user=self.worker).token

    def _headers(self, token: str) -> dict:
        return {"headers": {"Authorization": f"Bearer {token}"}}

    def _create_unassigned_order(self) -> WorkOrder:
        return WorkOrder.objects.create(
            title="Replace lamp",
            category=WorkOrder.Category.REPAIR,
            priority=WorkOrder.Priority.HIGH,
            area=self.area,
            created_by=self.dispatcher,
        )

    async def test_work_order_lifecycle(self) -> None:
        client = AsyncClient()

        create_response = await client.post(
            "/api/v1/work-orders/",
            data=json.dumps(
                {
                    "title": "Clean entrance yard",
                    "description": "Remove trash near the first entrance.",
                    "category": WorkOrder.Category.CLEANING,
                    "priority": WorkOrder.Priority.NORMAL,
                    "area_id": str(self.area.id),
                }
            ),
            content_type="application/json",
            **self._headers(self.dispatcher_token),
        )
        self.assertEqual(create_response.status_code, 201)
        created = create_response.json()["data"]
        self.assertEqual(created["status"], WorkOrder.Status.NEW)

        assign_response = await client.post(
            f"/api/v1/work-orders/{created['id']}/assign/",
            data=json.dumps({"assigned_to": self.worker.id}),
            content_type="application/json",
            **self._headers(self.dispatcher_token),
        )
        self.assertEqual(assign_response.status_code, 200)
        assigned = assign_response.json()["data"]
        self.assertEqual(assigned["status"], WorkOrder.Status.ASSIGNED)
        self.assertEqual(assigned["assigned_to"]["id"], self.worker.id)

        start_response = await client.post(
            f"/api/v1/work-orders/{created['id']}/transition/",
            data=json.dumps({"status": WorkOrder.Status.IN_PROGRESS}),
            content_type="application/json",
            **self._headers(self.worker_token),
        )
        self.assertEqual(start_response.status_code, 200)
        self.assertEqual(start_response.json()["data"]["status"], WorkOrder.Status.IN_PROGRESS)

        complete_response = await client.post(
            f"/api/v1/work-orders/{created['id']}/transition/",
            data=json.dumps({"status": WorkOrder.Status.COMPLETED, "comment": "Done"}),
            content_type="application/json",
            **self._headers(self.worker_token),
        )
        self.assertEqual(complete_response.status_code, 200)
        self.assertEqual(complete_response.json()["data"]["status"], WorkOrder.Status.COMPLETED)

        verify_response = await client.post(
            f"/api/v1/work-orders/{created['id']}/transition/",
            data=json.dumps({"status": WorkOrder.Status.VERIFIED, "quality_score": 5}),
            content_type="application/json",
            **self._headers(self.supervisor_token),
        )
        self.assertEqual(verify_response.status_code, 200)
        verified = verify_response.json()["data"]
        self.assertEqual(verified["status"], WorkOrder.Status.VERIFIED)
        self.assertEqual(verified["quality_score"], 5)

    async def test_worker_cannot_assign_work_order(self) -> None:
        client = AsyncClient()
        order = await sync_to_async(self._create_unassigned_order, thread_sensitive=True)()

        response = await client.post(
            f"/api/v1/work-orders/{order.id}/assign/",
            data=json.dumps({"assigned_to": self.worker.id}),
            content_type="application/json",
            **self._headers(self.worker_token),
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "permission_denied")

    async def test_invalid_credentials_return_unauthorized(self) -> None:
        client = AsyncClient()

        response = await client.post(
            "/api/v1/auth/token/",
            data=json.dumps({"username": "dispatcher", "password": "wrong"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "not_authenticated")
