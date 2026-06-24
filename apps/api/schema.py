from __future__ import annotations


def openapi_schema() -> dict:
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Municipal Task Control API",
            "version": "0.1.0",
        },
        "servers": [{"url": "/api/v1"}],
        "security": [{"BearerAuth": []}],
        "components": {
            "securitySchemes": {
                "BearerAuth": {"type": "http", "scheme": "bearer"},
            },
            "schemas": {
                "Error": {
                    "type": "object",
                    "properties": {
                        "error": {
                            "type": "object",
                            "properties": {
                                "code": {"type": "string"},
                                "message": {"type": "string"},
                                "details": {"type": "object"},
                            },
                        }
                    },
                },
                "WorkOrderStatus": {
                    "type": "string",
                    "enum": [
                        "new",
                        "assigned",
                        "in_progress",
                        "paused",
                        "completed",
                        "verified",
                        "rejected",
                        "canceled",
                    ],
                },
            },
        },
        "paths": {
            "/health/": {"get": {"security": [], "responses": {"200": {"description": "OK"}}}},
            "/auth/token/": {
                "post": {
                    "security": [],
                    "summary": "Exchange username/password for bearer token",
                    "responses": {"200": {"description": "Token issued"}},
                }
            },
            "/auth/me/": {"get": {"summary": "Current user", "responses": {"200": {"description": "User"}}}},
            "/areas/": {
                "get": {"summary": "List service areas", "responses": {"200": {"description": "Area page"}}},
                "post": {"summary": "Create service area", "responses": {"201": {"description": "Area created"}}},
            },
            "/areas/{id}/": {
                "get": {"summary": "Get service area", "responses": {"200": {"description": "Area"}}},
                "patch": {"summary": "Update service area", "responses": {"200": {"description": "Area updated"}}},
            },
            "/workers/": {
                "get": {"summary": "List workers", "responses": {"200": {"description": "Worker page"}}},
                "post": {"summary": "Create worker", "responses": {"201": {"description": "Worker created"}}},
            },
            "/work-orders/": {
                "get": {"summary": "List work orders", "responses": {"200": {"description": "Work order page"}}},
                "post": {"summary": "Create work order", "responses": {"201": {"description": "Work order created"}}},
            },
            "/work-orders/{id}/": {
                "get": {"summary": "Get work order", "responses": {"200": {"description": "Work order"}}},
                "patch": {"summary": "Update work order", "responses": {"200": {"description": "Work order updated"}}},
            },
            "/work-orders/{id}/assign/": {
                "post": {"summary": "Assign or reassign work order", "responses": {"200": {"description": "Work order"}}}
            },
            "/work-orders/{id}/transition/": {
                "post": {
                    "summary": "Move work order through workflow",
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["status"],
                                    "properties": {
                                        "status": {"$ref": "#/components/schemas/WorkOrderStatus"},
                                        "comment": {"type": "string"},
                                        "quality_score": {"type": "integer", "minimum": 1, "maximum": 5},
                                    },
                                }
                            }
                        }
                    },
                    "responses": {"200": {"description": "Work order"}},
                }
            },
            "/work-orders/{id}/comments/": {
                "get": {"summary": "List comments", "responses": {"200": {"description": "Comment page"}}},
                "post": {"summary": "Add comment", "responses": {"201": {"description": "Comment created"}}},
            },
            "/reports/summary/": {
                "get": {"summary": "Operational summary", "responses": {"200": {"description": "Summary"}}}
            },
        },
    }

