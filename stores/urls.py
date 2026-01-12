from django.urls import path

from .views import AdminStoreDetailView, AdminStoreListCreateView, HealthCheckView, SearchStoresView, StoreImportView

urlpatterns = [
    path("health", HealthCheckView.as_view(), name="health"),
    path("stores/search", SearchStoresView.as_view(), name="store-search"),
    path("admin/stores", AdminStoreListCreateView.as_view(), name="admin-stores"),
    path("admin/stores/import", StoreImportView.as_view(), name="admin-stores-import"),
    path("admin/stores/<str:store_id>", AdminStoreDetailView.as_view(), name="admin-stores-detail"),
]
