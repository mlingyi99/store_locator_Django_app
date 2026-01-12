from io import StringIO
from unittest.mock import patch

from django.test import TestCase

from stores.importer import CsvImportError, import_stores_from_csv
from stores.tests.helpers import create_store


class ImporterTests(TestCase):
    def test_header_validation(self):
        csv_data = "bad,header\n"
        with self.assertRaises(CsvImportError):
            import_stores_from_csv(StringIO(csv_data))

    @patch("stores.importer.geocode_query")
    def test_import_with_geocoding(self, mock_geocode):
        mock_geocode.return_value = {"lat": 42.0, "lon": -71.0}
        csv_data = (
            "store_id,name,store_type,status,latitude,longitude,address_street,address_city,address_state,address_postal_code,address_country,phone,services,hours_mon,hours_tue,hours_wed,hours_thu,hours_fri,hours_sat,hours_sun\n"
            "S0999,Test Store,regular,active,,,100 Main St,Boston,MA,02114,USA,617-555-0100,pharmacy,08:00-22:00,08:00-22:00,08:00-22:00,08:00-22:00,08:00-22:00,08:00-22:00,08:00-22:00\n"
        )
        report = import_stores_from_csv(StringIO(csv_data))
        self.assertTrue(report["committed"])
        self.assertEqual(report["created"], 1)

    def test_import_updates_existing_store(self):
        create_store("S0100", 42.0, -71.0, store_type="regular")
        csv_data = (
            "store_id,name,store_type,status,latitude,longitude,address_street,address_city,address_state,address_postal_code,address_country,phone,services,hours_mon,hours_tue,hours_wed,hours_thu,hours_fri,hours_sat,hours_sun\n"
            "S0100,Updated Store,regular,active,42.0,-71.0,100 Main St,Boston,MA,02114,USA,617-555-0100,pharmacy,08:00-22:00,08:00-22:00,08:00-22:00,08:00-22:00,08:00-22:00,08:00-22:00,08:00-22:00\n"
        )
        report = import_stores_from_csv(StringIO(csv_data))
        self.assertTrue(report["committed"])
        self.assertEqual(report["updated"], 1)
