from django.db import transaction
from rest_framework import serializers

from .constants import HOURS_FIELDS
from .models import Service, Store
from .utils import (
    normalize_country,
    normalize_services,
    normalize_state,
    validate_hours_value,
    validate_lat_lon,
    validate_phone,
    validate_postal_code,
    validate_store_id,
)


class StoreSerializer(serializers.ModelSerializer):
    services = serializers.ListField(child=serializers.CharField(), write_only=True, required=False)

    class Meta:
        model = Store
        fields = [
            "store_id",
            "name",
            "store_type",
            "status",
            "latitude",
            "longitude",
            "address_street",
            "address_city",
            "address_state",
            "address_postal_code",
            "address_country",
            "phone",
            "services",
            "hours_mon",
            "hours_tue",
            "hours_wed",
            "hours_thu",
            "hours_fri",
            "hours_sat",
            "hours_sun",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["services"] = [service.code for service in instance.services.all()]
        return data

    def validate(self, attrs):
        if "store_id" in attrs:
            validate_store_id(attrs["store_id"])

        if "latitude" in attrs or "longitude" in attrs:
            lat = float(attrs.get("latitude", getattr(self.instance, "latitude", 0)))
            lon = float(attrs.get("longitude", getattr(self.instance, "longitude", 0)))
            validate_lat_lon(lat, lon)

        if "phone" in attrs:
            validate_phone(str(attrs["phone"]))

        if "address_postal_code" in attrs:
            validate_postal_code(str(attrs["address_postal_code"]))

        if "address_state" in attrs:
            attrs["address_state"] = normalize_state(str(attrs["address_state"]))

        if "address_country" in attrs:
            attrs["address_country"] = normalize_country(str(attrs["address_country"]))

        for field in HOURS_FIELDS:
            if field in attrs:
                validate_hours_value(attrs[field])

        services = attrs.get("services")
        if services is not None:
            attrs["services"] = normalize_services(services)
        return attrs

    def create(self, validated_data):
        services = validated_data.pop("services", [])
        with transaction.atomic():
            store = Store.objects.create(**validated_data)
            self._set_services(store, services)
        return store

    def update(self, instance, validated_data):
        services = validated_data.pop("services", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if services is not None:
            self._set_services(instance, services)
        return instance

    def _set_services(self, store, service_codes):
        service_objs = []
        for code in service_codes:
            service, _ = Service.objects.get_or_create(code=code)
            service_objs.append(service)
        store.services.set(service_objs)
