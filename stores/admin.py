from django.contrib import admin

from .models import Service, Store, StoreService

admin.site.register(Store)
admin.site.register(Service)
admin.site.register(StoreService)
