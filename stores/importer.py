import csv
from decimal import Decimal

from django.db import transaction

from .constants import CSV_HEADERS, HOURS_FIELDS, STORE_STATUSES, STORE_TYPES
from .models import Service, Store
from .utils import (
    ValidationError,
    geocode_query,
    normalize_country,
    normalize_services,
    normalize_state,
    validate_hours_value,
    validate_lat_lon,
    validate_phone,
    validate_postal_code,
    validate_store_id,
)


class CsvImportError(Exception):
    pass


def _normalize_headers(fieldnames):
    if not fieldnames:
        return []
    headers = [name.strip() for name in fieldnames]
    if headers and headers[0].startswith("\ufeff"):
        headers[0] = headers[0].lstrip("\ufeff")
    return headers


def _build_address(row):
    return f"{row['address_street']}, {row['address_city']}, {row['address_state']} {row['address_postal_code']}, {row['address_country']}"


def _clean_row(row):
    row = {key: (value.strip() if isinstance(value, str) else value) for key, value in row.items()}
    for key in CSV_HEADERS:
        if key not in row:
            raise CsvImportError(f"Missing column '{key}'.")

    required = [
        "store_id",
        "name",
        "store_type",
        "status",
        "address_street",
        "address_city",
        "address_state",
        "address_postal_code",
        "address_country",
        "phone",
    ]
    for field in required:
        if not row.get(field):
            raise CsvImportError(f"Missing required field '{field}'.")

    if row["store_type"] not in STORE_TYPES:
        raise CsvImportError("Invalid store_type.")
    if row["status"] not in STORE_STATUSES:
        raise CsvImportError("Invalid status.")

    services = normalize_services(row.get("services", ""))

    validate_store_id(row["store_id"])
    validate_phone(row["phone"])
    validate_postal_code(row["address_postal_code"])
    row["address_state"] = normalize_state(row["address_state"])
    row["address_country"] = normalize_country(row["address_country"])

    for field in HOURS_FIELDS:
        validate_hours_value(row.get(field) or "")

    lat_value = row.get("latitude")
    lon_value = row.get("longitude")

    if lat_value and lon_value:
        lat = float(lat_value)
        lon = float(lon_value)
    else:
        coords = geocode_query(_build_address(row))
        if not coords:
            raise CsvImportError("Unable to geocode address.")
        lat = coords["lat"]
        lon = coords["lon"]

    validate_lat_lon(lat, lon)

    return {
        "store_id": row["store_id"],
        "name": row["name"],
        "store_type": row["store_type"],
        "status": row["status"],
        "latitude": Decimal(str(lat)),
        "longitude": Decimal(str(lon)),
        "address_street": row["address_street"],
        "address_city": row["address_city"],
        "address_state": row["address_state"],
        "address_postal_code": row["address_postal_code"],
        "address_country": row["address_country"],
        "phone": row["phone"],
        "services": services,
        "hours_mon": row["hours_mon"],
        "hours_tue": row["hours_tue"],
        "hours_wed": row["hours_wed"],
        "hours_thu": row["hours_thu"],
        "hours_fri": row["hours_fri"],
        "hours_sat": row["hours_sat"],
        "hours_sun": row["hours_sun"],
    }


def import_stores_from_csv(file_obj):
    reader = csv.DictReader(file_obj)
    headers = _normalize_headers(reader.fieldnames)
    if headers != CSV_HEADERS:
        raise CsvImportError("CSV headers do not match required format.")

    report = {
        "total_rows": 0,
        "created": 0,
        "updated": 0,
        "failed": [],
        "committed": False,
    }

    with transaction.atomic():
        for index, row in enumerate(reader, start=2):
            report["total_rows"] += 1
            try:
                cleaned = _clean_row(row)
                services = cleaned.pop("services", [])
                store, created = Store.objects.update_or_create(
                    store_id=cleaned["store_id"],
                    defaults=cleaned,
                )
                if services:
                    service_objs = []
                    for code in services:
                        service, _ = Service.objects.get_or_create(code=code)
                        service_objs.append(service)
                    store.services.set(service_objs)
                if created:
                    report["created"] += 1
                else:
                    report["updated"] += 1
            except (CsvImportError, ValidationError) as exc:
                report["failed"].append({"row": index, "error": str(exc)})
            except Exception as exc:
                report["failed"].append({"row": index, "error": f"Unexpected error: {exc}"})

        if report["failed"]:
            transaction.set_rollback(True)
            return report

    report["committed"] = True
    return report
