from django.urls import path

from . import views

urlpatterns = [
    path("version/", views.version, name="version"),
    path("", views.dashboard, name="dashboard"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("register/", views.register, name="register"),

    path("inspectors/", views.inspector_list, name="inspector_list"),
    path("inspectors/new/", views.inspector_form, name="inspector_new"),
    path("inspectors/<int:pk>/", views.inspector_detail, name="inspector_detail"),
    path("inspectors/<int:pk>/edit/", views.inspector_form, name="inspector_edit"),
    path("inspectors/<int:pk>/delete/", views.inspector_delete, name="inspector_delete"),

    path("records/", views.record_list, name="record_list"),
    path("records/new/", views.record_form, name="record_new"),
    path("records/<int:pk>/", views.record_detail, name="record_detail"),
    path("records/<int:pk>/edit/", views.record_form, name="record_edit"),
    path("records/<int:pk>/delete/", views.record_delete, name="record_delete"),

    path("reports/", views.report_list, name="report_list"),
    path("reports/new/", views.report_form, name="report_new"),
    path("reports/<int:pk>/", views.report_detail, name="report_detail"),
    path("reports/<int:pk>/edit/", views.report_form, name="report_edit"),
    path("reports/<int:pk>/delete/", views.report_delete, name="report_delete"),
    path("reports/<int:pk>/submit/", views.report_submit, name="report_submit"),
    path("reports/<int:pk>/<str:action>/", views.report_approve, name="report_approve"),

    path("logs/", views.operation_log, name="operation_log"),

    path("cloud/standards/", views.cloud_standards, name="cloud_standards"),
]
