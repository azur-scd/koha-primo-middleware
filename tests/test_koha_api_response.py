import json
import unittest
from unittest.mock import Mock, patch

import app


class RequestOnKohaApiResponseTests(unittest.TestCase):
    def test_successful_response_returns_items_except_bibel(self):
        returned_items = [
            {"item_id": 1, "home_library_id": "SJA"},
            {"item_id": 2, "home_library_id": "BIBEL"},
        ]
        response = Mock(status_code=200, text=json.dumps(returned_items))

        with (
            patch.object(app, "utilise_route_privee", ""),
            patch.object(app.requests, "request", return_value=response),
        ):
            result = app.request_on_koha_api("18614")

        self.assertEqual(result, [returned_items[0]])

    def test_http_error_response_returns_empty_list(self):
        response = Mock(status_code=503, text="Service unavailable")

        with (
            patch.object(app, "utilise_route_privee", ""),
            patch.object(app.requests, "request", return_value=response),
        ):
            result = app.request_on_koha_api("18614")

        self.assertEqual(result, [])

    def test_network_error_is_logged_and_propagated(self):
        with (
            patch.object(app, "utilise_route_privee", ""),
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
