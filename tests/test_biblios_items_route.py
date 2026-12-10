import unittest
from unittest.mock import call, patch

import app


class BibliosItemsRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()

    def test_get_parses_comma_separated_ids_and_returns_json(self):
        with patch.object(app, "request_on_koha_api", return_value=[]) as request_on_koha:
            response = self.client.get(
                "/api/v1/koha/biblios_items",
                query_string={"biblio_ids": "18614,invalid,18615"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"resa_button": "no button", "items": []},
        )
        self.assertEqual(
            request_on_koha.call_args_list,
            [call("18614"), call("18615")],
        )

    def test_missing_or_empty_ids_returns_error_without_calling_koha(self):
        with patch.object(app, "request_on_koha_api") as request_on_koha:
            for query_string in ({}, {"biblio_ids": ""}):
                with self.subTest(query_string=query_string):
                    response = self.client.get(
                        "/api/v1/koha/biblios_items",
                        query_string=query_string,
                    )

                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.get_json(), {"Erreur": "pas d'arguments"})

        request_on_koha.assert_not_called()


if __name__ == "__main__":
    unittest.main()
