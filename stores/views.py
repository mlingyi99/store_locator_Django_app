from decimal import Decimal
from io import StringIO

from django.conf import settings
from django.core.cache import cache
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import HasPermission
from .constants import HOURS_FIELDS, STORE_TYPES
from .importer import CsvImportError, import_stores_from_csv
from .models import Store
from .rate_limit import check_search_rate_limit
from .serializers import StoreSerializer
from .utils import (
    ValidationError,
    calculate_bounding_box,
    distance_miles,
    geocode_query,
    get_client_ip,
    is_open_now,
    normalize_services,
    validate_lat_lon,
)


class HealthCheckView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({"status": "ok"}, status=status.HTTP_200_OK)


class SearchStoresView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        client_ip = get_client_ip(request)
        rate_result = check_search_rate_limit(client_ip)
        if not rate_result.allowed:
            return Response(
                {"detail": "Rate limit exceeded."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers=rate_result.headers,
            )

        payload = request.data or {}
        query_params = request.query_params

        address = payload.get("address")
        postal = payload.get("postal_code")
        lat = payload.get("latitude") or payload.get("lat")
        lon = payload.get("longitude") or payload.get("lon")

        search_input = None
        if address:
            search_input = address
        elif postal:
            search_input = postal

        if search_input:
            coords = geocode_query(search_input)
            if not coords:
                return Response({"detail": "Unable to geocode search input."}, status=status.HTTP_400_BAD_REQUEST)
            lat = coords["lat"]
            lon = coords["lon"]
        elif lat is not None and lon is not None:
            try:
                lat = float(lat)
                lon = float(lon)
            except (TypeError, ValueError):
                return Response({"detail": "Invalid latitude/longitude."}, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({"detail": "Provide address, postal_code, or lat/lon."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            validate_lat_lon(float(lat), float(lon))
        except ValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        radius = query_params.get("radius_miles") or payload.get("radius_miles") or 10
        try:
            radius = float(radius)
        except (TypeError, ValueError):
            return Response({"detail": "Invalid radius_miles."}, status=status.HTTP_400_BAD_REQUEST)
        if radius <= 0:
            return Response({"detail": "radius_miles must be greater than 0."}, status=status.HTTP_400_BAD_REQUEST)
        if radius > 100:
            return Response({"detail": "radius_miles exceeds max of 100."}, status=status.HTTP_400_BAD_REQUEST)

        services = query_params.getlist("services") or query_params.getlist("services[]") or payload.get("services") or []
        store_types = (
            query_params.getlist("store_types") or query_params.getlist("store_types[]") or payload.get("store_types") or []
        )
        if isinstance(store_types, str):
            store_types = [value.strip() for value in store_types.split(",") if value.strip()]
        open_now_value = query_params.get("open_now") if "open_now" in query_params else payload.get("open_now")
        open_now = str(open_now_value).lower() in {"true", "1", "yes"}

        try:
            services = normalize_services(services)
        except ValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if store_types:
            invalid_types = [value for value in store_types if value not in STORE_TYPES]
            if invalid_types:
                return Response({"detail": f"Invalid store_types: {', '.join(invalid_types)}"}, status=status.HTTP_400_BAD_REQUEST)

        cache_key = None
        if not open_now:
            cache_key = (
                f"search:{lat}:{lon}:{radius}:"
                f"{','.join(sorted(services))}:{','.join(sorted(store_types))}"
            )
            cached = cache.get(cache_key)
            if cached:
                return Response(cached, status=status.HTTP_200_OK, headers=rate_result.headers)

        min_lat, max_lat, min_lon, max_lon = calculate_bounding_box(float(lat), float(lon), radius)
        queryset = Store.objects.filter(
            status="active",
            latitude__gte=Decimal(str(min_lat)),
            latitude__lte=Decimal(str(max_lat)),
            longitude__gte=Decimal(str(min_lon)),
            longitude__lte=Decimal(str(max_lon)),
        ).prefetch_related("services")

        if store_types:
            queryset = queryset.filter(store_type__in=store_types)
        for service in services:
            queryset = queryset.filter(services__code=service)
        queryset = queryset.distinct()

        results = []
        for store in queryset:
            distance = distance_miles(float(lat), float(lon), float(store.latitude), float(store.longitude))
            if distance > radius:
                continue
            open_flag = is_open_now(store)
            if open_now and not open_flag:
                continue
            store_data = StoreSerializer(store).data
            store_data.update(
                {
                    "distance_miles": round(distance, 3),
                    "is_open_now": open_flag,
                }
            )
            results.append(store_data)

        results.sort(key=lambda item: item["distance_miles"])

        response_payload = {
            "location": {
                "latitude": lat,
                "longitude": lon,
                "input": search_input or {"lat": lat, "lon": lon},
            },
            "filters": {
                "radius_miles": radius,
                "services": services,
                "store_types": store_types,
                "open_now": open_now,
            },
            "count": len(results),
            "results": results,
        }

        if cache_key:
            cache.set(cache_key, response_payload, timeout=settings.SEARCH_CACHE_TTL)

        return Response(response_payload, status=status.HTTP_200_OK, headers=rate_result.headers)


class AdminStoreListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasPermission]

    def get_permissions(self):
        if self.request.method == "GET":
            self.permission_code = "stores.view"
        else:
            self.permission_code = "stores.manage"
        return [permission() for permission in self.permission_classes]

    def get(self, request):
        page = int(request.query_params.get("page", 1))
        page_size = min(int(request.query_params.get("page_size", 20)), 100)
        queryset = Store.objects.order_by("store_id").prefetch_related("services")
        total = queryset.count()
        start = (page - 1) * page_size
        stores = queryset[start : start + page_size]
        serializer = StoreSerializer(stores, many=True)
        return Response(
            {"count": total, "page": page, "page_size": page_size, "results": serializer.data},
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        data = request.data.copy()
        if not data.get("latitude") or not data.get("longitude"):
            address_parts = [
                data.get("address_street"),
                data.get("address_city"),
                data.get("address_state"),
                data.get("address_postal_code"),
                data.get("address_country"),
            ]
            if not all(address_parts):
                return Response({"detail": "Address fields are required to geocode."}, status=status.HTTP_400_BAD_REQUEST)
            coords = geocode_query(
                f"{data['address_street']}, {data['address_city']}, {data['address_state']} {data['address_postal_code']}, {data['address_country']}"
            )
            if not coords:
                return Response({"detail": "Unable to geocode address."}, status=status.HTTP_400_BAD_REQUEST)
            data["latitude"] = coords["lat"]
            data["longitude"] = coords["lon"]

        serializer = StoreSerializer(data=data)
        if serializer.is_valid():
            store = serializer.save()
            return Response(StoreSerializer(store).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AdminStoreDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasPermission]

    def get_permissions(self):
        if self.request.method == "GET":
            self.permission_code = "stores.view"
        else:
            self.permission_code = "stores.manage"
        return [permission() for permission in self.permission_classes]

    def get(self, request, store_id: str):
        try:
            store = Store.objects.prefetch_related("services").get(store_id=store_id)
        except Store.DoesNotExist:
            return Response({"detail": "Store not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(StoreSerializer(store).data, status=status.HTTP_200_OK)

    def patch(self, request, store_id: str):
        try:
            store = Store.objects.prefetch_related("services").get(store_id=store_id)
        except Store.DoesNotExist:
            return Response({"detail": "Store not found."}, status=status.HTTP_404_NOT_FOUND)

        allowed_fields = {"name", "phone", "services", "status", *HOURS_FIELDS}
        payload = request.data.copy()

        if "hours" in payload and isinstance(payload["hours"], dict):
            for key, value in payload["hours"].items():
                payload[key] = value
            payload.pop("hours")

        invalid_fields = set(payload.keys()) - allowed_fields
        if invalid_fields:
            return Response(
                {"detail": f"Fields not allowed in PATCH: {', '.join(sorted(invalid_fields))}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = StoreSerializer(store, data=payload, partial=True)
        if serializer.is_valid():
            store = serializer.save()
            return Response(StoreSerializer(store).data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, store_id: str):
        try:
            store = Store.objects.get(store_id=store_id)
        except Store.DoesNotExist:
            return Response({"detail": "Store not found."}, status=status.HTTP_404_NOT_FOUND)
        store.status = "inactive"
        store.save(update_fields=["status"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class StoreImportView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasPermission]
    permission_code = "stores.import"

    def post(self, request):
        csv_file = request.FILES.get("file")
        if not csv_file:
            return Response({"detail": "CSV file is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            decoded = csv_file.read().decode("utf-8-sig")
            report = import_stores_from_csv(StringIO(decoded))
        except CsvImportError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if report["failed"]:
            return Response(report, status=status.HTTP_400_BAD_REQUEST)
        return Response(report, status=status.HTTP_200_OK)
