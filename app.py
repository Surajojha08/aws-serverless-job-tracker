"""Route job application requests from API Gateway to DynamoDB."""

import base64
import json
import os
from datetime import datetime, timezone
from functools import lru_cache
from uuid import uuid4

STATUSES = {"applied", "interviewing", "offer", "rejected", "withdrawn"}


@lru_cache
def get_table():
    import boto3

    return boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def response(code, payload):
    return {
        "statusCode": code,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(payload),
    }


def payload_from(event):
    try:
        body = event.get("body") or ""
        if event.get("isBase64Encoded"):
            body = base64.b64decode(body, validate=True)
        payload = json.loads(body)
    except (ValueError, TypeError):
        return None
    return payload if isinstance(payload, dict) else None


def read_text(payload, field):
    value = payload.get(field)
    return value.strip() if isinstance(value, str) else ""


def handler(event, context):
    route = event.get("routeKey")
    application_id = (event.get("pathParameters") or {}).get("id")

    if route == "GET /applications/{id}":
        item = get_table().get_item(
            Key={"id": application_id}, ConsistentRead=True
        ).get("Item")
        return response(200, item) if item else response(404, {"error": "Application not found"})

    if route not in {"POST /applications", "PATCH /applications/{id}"}:
        return response(404, {"error": "Route not found"})

    payload = payload_from(event)
    if payload is None:
        return response(400, {"error": "Request body must be a JSON object"})

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if route == "POST /applications":
        company = read_text(payload, "company")
        role = read_text(payload, "role")
        if not (1 <= len(company) <= 120 and 1 <= len(role) <= 120):
            return response(400, {"error": "Company and role must each contain 1 to 120 characters"})
        item = {
            "id": str(uuid4()),
            "company": company,
            "role": role,
            "status": "applied",
            "created_at": now,
            "updated_at": now,
        }
        get_table().put_item(Item=item, ConditionExpression="attribute_not_exists(id)")
        return response(201, item)

    status = read_text(payload, "status")
    if status not in STATUSES:
        return response(400, {"error": "Invalid status", "allowed": sorted(STATUSES)})

    table = get_table()
    try:
        result = table.update_item(
            Key={"id": application_id},
            UpdateExpression="SET #status = :status, updated_at = :now",
            ConditionExpression="attribute_exists(id)",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":status": status, ":now": now},
            ReturnValues="ALL_NEW",
        )
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return response(404, {"error": "Application not found"})
    return response(200, result["Attributes"])
