import unittest
from unittest.mock import Mock, patch

import app


class GetKohaOAuthTokenTests(unittest.TestCase):
    def setUp(self):
        app._koha_oauth_token = None
        app._koha_oauth_token_expires_at = 0.0

    def tearDown(self):
        app._koha_oauth_token = None
        app._koha_oauth_token_expires_at = 0.0

    def test_requests_token_with_client_credentials_and_reuses_it(self):
        response = Mock()
        response.json.return_value = {
            "access_token": "test-token",
            "expires_in": 3600,
        }
        clock = [1000.0]

        with (
            patch.object(app, "client_id", "test-client-id"),
            patch.object(app, "client_secret", "test-client-secret"),
            patch.object(app.requests, "post", return_value=response) as post,
            patch.object(app.time, "monotonic", side_effect=lambda: clock[0]),
        ):
            first_token = app.get_koha_oauth_token()
            second_token = app.get_koha_oauth_token()

        self.assertEqual(first_token, "test-token")
        self.assertEqual(second_token, "test-token")
        post.assert_called_once_with(
            f"{app.prod_koha_api_prive.rstrip('/')}/oauth/token",
            data={
                "grant_type": "client_credentials",
                "client_id": "test-client-id",
                "client_secret": "test-client-secret",
            },
            timeout=10,
        )
        response.raise_for_status.assert_called_once_with()
        response.json.assert_called_once_with()

    def test_requests_new_token_at_refresh_threshold(self):
        first_response = Mock()
        first_response.json.return_value = {
            "access_token": "first-test-token",
            "expires_in": 3600,
        }
        second_response = Mock()
        second_response.json.return_value = {
            "access_token": "second-test-token",
            "expires_in": 3600,
        }
        responses = [first_response, second_response]
        clock = [1000.0]

        with (
            patch.object(app, "client_id", "test-client-id"),
            patch.object(app, "client_secret", "test-client-secret"),
            patch.object(app.requests, "post", side_effect=responses) as post,
            patch.object(app.time, "monotonic", side_effect=lambda: clock[0]),
        ):
            first_token = app.get_koha_oauth_token()
            refresh_threshold = app._koha_oauth_token_expires_at
            clock[0] = refresh_threshold
            refreshed_token = app.get_koha_oauth_token()

        self.assertEqual(first_token, "first-test-token")
        self.assertEqual(refreshed_token, "second-test-token")
        self.assertEqual(post.call_count, 2)


if __name__ == "__main__":
    unittest.main()
