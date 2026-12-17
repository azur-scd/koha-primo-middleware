import json
import unittest
from unittest.mock import Mock, patch

import app


class RequestOnKohaApiResponseTests(unittest.TestCase):
    def test_filter_hidden_items_removes_items_matching_each_configured_rule(self):
        visible_item = {
            "item_id": 1,
            "collection_code": "L",
            "location": "ECO",
            "not_for_loan_status": 0,
            "lost_status": 0,
            "withdrawn": 0,
        }
        hidden_rules = (
            ("collection_code", app.hidden_ccode),
            ("location", app.hidden_location),
            ("not_for_loan_status", app.hidden_notforloan),
            ("lost_status", app.hidden_itemlost),
            ("withdrawn", app.hidden_withdrawn),
        )

        for field, hidden_values in hidden_rules:
            with self.subTest(field=field):
                hidden_item = {**visible_item, "item_id": 2, field: hidden_values[0]}
                self.assertEqual(
                    app.filter_hidden_items([visible_item, hidden_item]),
                    [visible_item],
                )

    def test_filter_hidden_items_keeps_items_with_missing_or_none_filter_fields(self):
        filter_fields = (
            "collection_code",
            "location",
            "not_for_loan_status",
            "lost_status",
            "withdrawn",
        )
        items = [
            {"item_id": 1},
            {"item_id": 2, **dict.fromkeys(filter_fields, None)},
        ]

        self.assertEqual(app.filter_hidden_items(items), items)

    def test_successful_response_returns_items_except_bibel(self):
        returned_items = [
            {"item_id": 1, "home_library_id": "SJA"},
            {"item_id": 2, "home_library_id": "BIBEL"},
        ]
        response = Mock(status_code=200, text=json.dumps(returned_items))

        with (
            patch.object(app, "use_private_route", ""),
            patch.object(app.requests, "request", return_value=response),
        ):
            result = app.request_on_koha_api("18614")

        self.assertEqual(result, [returned_items[0]])

    def test_private_route_filters_hidden_items(self):
        hidden_item = {
            "item_id": 1,
            "home_library_id": "SJA",
            "not_for_loan_status": app.hidden_notforloan[0],
        }
        visible_item = {
            "item_id": 2,
            "home_library_id": "SJA",
            "not_for_loan_status": 0,
        }
        response = Mock(status_code=200, text=json.dumps([hidden_item, visible_item]))

        with (
            patch.object(app, "use_private_route", "1"),
            patch.object(app, "getkoha_oauth_token", return_value="test-token"),
            patch.object(app.requests, "request", return_value=response),
        ):
            result = app.request_on_koha_api("18614")

        self.assertEqual(result, [visible_item])

    def test_public_route_does_not_apply_private_route_filters(self):
        hidden_item = {
            "item_id": 1,
            "home_library_id": "SJA",
            "not_for_loan_status": app.hidden_notforloan[0],
        }
        response = Mock(status_code=200, text=json.dumps([hidden_item]))

        with (
            patch.object(app, "use_private_route", ""),
            patch.object(app.requests, "request", return_value=response),
        ):
            result = app.request_on_koha_api("18614")

        self.assertEqual(result, [hidden_item])

    def test_http_error_response_returns_empty_list(self):
        response = Mock(status_code=503, text="Service unavailable")

        with (
            patch.object(app, "use_private_route", ""),
            patch.object(app.requests, "request", return_value=response),
        ):
            result = app.request_on_koha_api("18614")

        self.assertEqual(result, [])

    def test_network_error_is_logged_and_propagated(self):
        with (
            patch.object(app, "use_private_route", ""),
            patch.object(
                app.requests,
                "request",
                side_effect=app.requests.ConnectionError("simulated network error"),
            ),
        ):
            with self.assertRaises(app.requests.ConnectionError):
                app.request_on_koha_api("18614")


if __name__ == "__main__":
    unittest.main()
