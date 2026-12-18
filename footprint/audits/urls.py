from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "audits"

urlpatterns = [
    path("", views.home, name="home"),
    path("check/", views.check, name="check"),
    path("register/", views.register, name="register"),
    path("sign-in/", auth_views.LoginView.as_view(template_name="audits/login.html"), name="login"),
    path("sign-out/", auth_views.LogoutView.as_view(), name="logout"),
    path("reports/", views.reports, name="reports"),
    path("reports/<int:pk>/", views.report, name="report"),
    path("reports/<int:pk>/pin/", views.pin_report, name="pin_report"),
    path("reports/<int:pk>/delete/", views.delete_report, name="delete_report"),
    path("reports/<int:pk>/decision/", views.save_decision, name="decision"),
]
