from django.urls import path

from .views import AdminUserDetailView, AdminUserListCreateView, LoginView, LogoutView, RefreshView

urlpatterns = [
    path("auth/login", LoginView.as_view(), name="login"),
    path("auth/refresh", RefreshView.as_view(), name="refresh"),
    path("auth/logout", LogoutView.as_view(), name="logout"),
    path("admin/users", AdminUserListCreateView.as_view(), name="admin-users"),
    path("admin/users/<int:user_id>", AdminUserDetailView.as_view(), name="admin-user-detail"),
]
