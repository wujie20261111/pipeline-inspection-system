from django.contrib import admin

from .models import ApprovalRecord, InspectionRecord, InspectionReport, Inspector, OperationLog


@admin.register(Inspector)
class InspectorAdmin(admin.ModelAdmin):
    list_display = ("name", "employee_no", "level", "department", "phone", "is_active")
    list_filter = ("level", "is_active", "department")
    search_fields = ("name", "employee_no", "certificate_no")


@admin.register(InspectionRecord)
class InspectionRecordAdmin(admin.ModelAdmin):
    list_display = ("record_no", "pipeline_name", "inspection_date", "method", "defect_count", "status")
    list_filter = ("method", "status")
    search_fields = ("record_no", "pipeline_name")
    filter_horizontal = ("inspectors",)


@admin.register(InspectionReport)
class InspectionReportAdmin(admin.ModelAdmin):
    list_display = ("report_no", "title", "record", "approval_status", "approved_by", "approved_at")
    list_filter = ("approval_status",)
    search_fields = ("report_no", "title")


@admin.register(ApprovalRecord)
class ApprovalRecordAdmin(admin.ModelAdmin):
    list_display = ("report", "approver", "action", "created_at")
    list_filter = ("action",)


@admin.register(OperationLog)
class OperationLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "username", "action", "module", "object_repr", "ip")
    list_filter = ("action", "module")
    search_fields = ("username", "object_repr")
    readonly_fields = ("user", "username", "action", "module", "object_repr", "detail", "ip", "created_at")
