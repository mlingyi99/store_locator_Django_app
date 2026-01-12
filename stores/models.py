from django.db import models
from django.db.models import Q

from .constants import STORE_STATUSES, STORE_TYPES


class Service(models.Model):
    code = models.CharField(max_length=50, unique=True)

    def __str__(self) -> str:
        return self.code


class Store(models.Model):
    store_id = models.CharField(max_length=10, primary_key=True)
    name = models.CharField(max_length=255)
    store_type = models.CharField(max_length=20, choices=[(v, v) for v in STORE_TYPES])
    status = models.CharField(max_length=30, choices=[(v, v) for v in STORE_STATUSES])
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    address_street = models.CharField(max_length=255)
    address_city = models.CharField(max_length=100)
    address_state = models.CharField(max_length=2)
    address_postal_code = models.CharField(max_length=10)
    address_country = models.CharField(max_length=3)
    phone = models.CharField(max_length=20)
    services = models.ManyToManyField(Service, through="StoreService", related_name="stores")
    hours_mon = models.CharField(max_length=20)
    hours_tue = models.CharField(max_length=20)
    hours_wed = models.CharField(max_length=20)
    hours_thu = models.CharField(max_length=20)
    hours_fri = models.CharField(max_length=20)
    hours_sat = models.CharField(max_length=20)
    hours_sun = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["latitude", "longitude"], name="stores_lat_lon_idx"),
            models.Index(fields=["status"], name="stores_active_status_idx", condition=Q(status="active")),
            models.Index(fields=["store_type"], name="stores_store_type_idx"),
            models.Index(fields=["address_postal_code"], name="stores_postal_code_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.store_id} - {self.name}"


class StoreService(models.Model):
    store = models.ForeignKey(Store, on_delete=models.CASCADE)
    service = models.ForeignKey(Service, on_delete=models.CASCADE)

    class Meta:
        unique_together = ("store", "service")

    def __str__(self) -> str:
        return f"{self.store.store_id}:{self.service.code}"
