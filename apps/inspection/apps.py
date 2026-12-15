from django.apps import AppConfig


class InspectionConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.inspection"
    verbose_name = "检测信息管理"

    def ready(self):
        # 注册操作记录信号
        from . import signals  # noqa: F401
