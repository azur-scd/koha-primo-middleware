import importlib
import unittest
from unittest.mock import Mock, patch

import app


class RequestOnKohaApiRouteTests(unittest.TestCase):
    def setUp(self):
        self.response = Mock(status_code=200, text="[]")

    def test_flag_one_uses_private_route_and_bearer_token(self):
        with (
            patch.object(app, "utilise_route_privee", "1"),
            patch.object(app, "get_koha_oauth_token", return_value="test-token") as get_token,
            patch.object(app.requests, "request", return_value=self.response) as request,
        ):
            result = app.request_on_koha_api("18614")

        self.assertEqual(result, [])
        get_token.assert_called_once_with()
        request.assert_called_once_with(
            "GET",
            f"{app.prod_koha_api_prive}biblios/18614/items",
            headers={"Authorization": "Bearer test-token"},
        )

    def test_non_one_or_empty_flag_uses_public_route(self):
        for route_flag in ("0", ""):
            with self.subTest(route_flag=route_flag):
                with (
                    patch.object(app, "utilise_route_privee", route_flag),
                    patch.object(app, "get_koha_oauth_token") as get_token,
                    patch.object(
                        app.requests,
                        "request",
                        return_value=self.response,
                    ) as request,
                ):
                    result = app.request_on_koha_api("18614")

                self.assertEqual(result, [])
                get_token.assert_not_called()
                request.assert_called_once_with(
                    "GET",
                    f"{app.prod_koha_api_public}biblios/18614/items",
                    headers={},
                )

    def test_bearer_header_is_only_sent_for_private_route(self):
        with (
            patch.object(app, "get_koha_oauth_token", return_value="test-token") as get_token,
            patch.object(
                app.requests,
                "request",
                return_value=self.response,
            ) as request,
        ):
            with patch.object(app, "utilise_route_privee", "1"):
                app.request_on_koha_api("18614")
            with patch.object(app, "utilise_route_privee", ""):
                app.request_on_koha_api("18614")

        private_headers = request.call_args_list[0].kwargs["headers"]
        public_headers = request.call_args_list[1].kwargs["headers"]
        self.assertEqual(private_headers, {"Authorization": "Bearer test-token"})
        self.assertNotIn("Authorization", public_headers)
        get_token.assert_called_once_with()

    def test_missing_flag_defaults_to_empty_and_uses_public_route(self):
        original_env = app.env
        env_without_flag = original_env.copy()
        env_without_flag.pop("UTILISE_ROUTE_PRIVEE", None)

        try:
            with patch("dotenv.dotenv_values", return_value=env_without_flag):
                importlib.reload(app)

            self.assertEqual(app.utilise_route_privee, "")
            response = Mock(status_code=200, text="[]")
            with (
                patch.object(app, "get_koha_oauth_token") as get_token,
                patch.object(app.requests, "request", return_value=response) as request,
            ):
                result = app.request_on_koha_api("18614")

            self.assertEqual(result, [])
            get_token.assert_not_called()
            request.assert_called_once_with(
                "GET",
                f"{app.prod_koha_api_public}biblios/18614/items",
                headers={},
            )
        finally:
            importlib.reload(app)


if __name__ == "__main__":
    unittest.main()
