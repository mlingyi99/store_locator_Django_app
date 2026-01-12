from datetime import datetime, timezone

from django.test import TestCase

from stores.utils import (
    ValidationError,
    calculate_bounding_box,
    distance_miles,
    is_open_now,
    parse_hours,
    validate_hours_value,
    validate_lat_lon,
)


class UtilsTests(TestCase):
    def test_bounding_box_calculation(self):
        min_lat, max_lat, min_lon, max_lon = calculate_bounding_box(0, 0, 10)
        self.assertAlmostEqual(min_lat, -10 / 69.0, places=4)
        self.assertAlmostEqual(max_lat, 10 / 69.0, places=4)
        self.assertLess(min_lon, 0)
        self.assertGreater(max_lon, 0)

    def test_distance_miles(self):
        miles = distance_miles(42.3601, -71.0589, 40.7128, -74.0060)
        self.assertAlmostEqual(miles, 190, delta=20)

    def test_hours_validation_allows_midnight(self):
        validate_hours_value("08:00-24:00")
        with self.assertRaises(ValidationError):
            validate_hours_value("24:00-01:00")

    def test_is_open_now(self):
        class DummyStore:
            hours_mon = "00:00-24:00"
            hours_tue = "00:00-24:00"
            hours_wed = "00:00-24:00"
            hours_thu = "00:00-24:00"
            hours_fri = "00:00-24:00"
            hours_sat = "00:00-24:00"
            hours_sun = "00:00-24:00"

        monday_noon = datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc)
        self.assertTrue(is_open_now(DummyStore(), monday_noon))

    def test_validate_lat_lon(self):
        with self.assertRaises(ValidationError):
            validate_lat_lon(91, 0)
        with self.assertRaises(ValidationError):
            validate_lat_lon(0, 181)
