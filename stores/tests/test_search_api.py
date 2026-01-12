from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from stores.tests.helpers import create_store


@override_settings(RATE_LIMITS={"SEARCH_PER_MINUTE": 1000, "SEARCH_PER_HOUR": 1000})
class SearchApiTests(TestCase):
    def setUp(self):
        cache.clear()
        create_store("S0001", 42.0, -71.0, store_type="regular", services=["pharmacy"], hours="00:00-24:00")
        create_store("S0002", 41.0, -72.0, store_type="outlet", services=["pickup"], hours="closed")

    def test_search_by_coordinates(self):
        client = APIClient()
        response = client.post(
            "/api/stores/search?radius_miles=100&services=pharmacy&store_types=regular",
            {"latitude": 42.0, "longitude": -71.0},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    @patch("stores.views.geocode_query")
    def test_search_by_postal_code(self, mock_geocode):
        mock_geocode.return_value = {"lat": 42.0, "lon": -71.0}
        client = APIClient()
        response = client.post("/api/stores/search", {"postal_code": "02114"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    @patch("stores.views.geocode_query")
    def test_search_by_address(self, mock_geocode):
        mock_geocode.return_value = {"lat": 42.0, "lon": -71.0}
        client = APIClient()
        response = client.post("/api/stores/search", {"address": "100 Main St, Boston, MA"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_open_now_filter(self):
        client = APIClient()
        response = client.post(
            "/api/stores/search?open_now=true",
            {"latitude": 42.0, "longitude": -71.0},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
