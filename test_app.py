import json
import unittest
from unittest.mock import patch

import app


class ConditionalFailure(Exception):
    pass


class TrackerTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(app, "get_table")
        self.table = patcher.start().return_value
        self.addCleanup(patcher.stop)
        self.table.meta.client.exceptions.ConditionalCheckFailedException = ConditionalFailure

    def request(self, route, body=None):
        return app.handler({
            "routeKey": route,
            "body": body,
            "pathParameters": {"id": "example-id"},
        }, None)

    def test_create(self):
        result = self.request("POST /applications", '{"company":" Example ","role":"Developer"}')
        self.assertEqual(result["statusCode"], 201)
        item = json.loads(result["body"])
        self.assertEqual((item["company"], item["status"]), ("Example", "applied"))
        self.table.put_item.assert_called_once_with(
            Item=item, ConditionExpression="attribute_not_exists(id)"
        )

    def test_reject_invalid_create(self):
        for body in ("{", "[]", '{"company":"Example"}'):
            with self.subTest(body=body):
                self.assertEqual(self.request("POST /applications", body)["statusCode"], 400)
        self.table.put_item.assert_not_called()

    def test_read_existing_and_missing(self):
        self.table.get_item.side_effect = [{"Item": {"id": "example-id"}}, {}]
        self.assertEqual(self.request("GET /applications/{id}")["statusCode"], 200)
        self.assertEqual(self.request("GET /applications/{id}")["statusCode"], 404)

    def test_update_existing(self):
        self.table.update_item.return_value = {"Attributes": {"status": "offer"}}
        result = self.request("PATCH /applications/{id}", '{"status":"offer"}')
        self.assertEqual(result["statusCode"], 200)
        self.assertEqual(json.loads(result["body"])["status"], "offer")
        self.assertEqual(self.table.update_item.call_args.kwargs["ConditionExpression"], "attribute_exists(id)")

    def test_update_missing(self):
        self.table.update_item.side_effect = ConditionalFailure
        result = self.request("PATCH /applications/{id}", '{"status":"offer"}')
        self.assertEqual(result["statusCode"], 404)

    def test_reject_invalid_status(self):
        result = self.request("PATCH /applications/{id}", '{"status":"unknown"}')
        self.assertEqual(result["statusCode"], 400)
        self.table.update_item.assert_not_called()


if __name__ == "__main__":
    unittest.main()
