"""自动记录关键操作到 OperationLog，实现信息的及时收集与可追溯。"""

from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.db.models.signals import m2m_changed, post_delete, post_save
from django.dispatch import receiver

from .middleware import get_client_ip, get_current_request
from .models import InspectionRecord, InspectionReport, Inspector, OperationLog

TRACKED = (Inspector, InspectionRecord, InspectionReport)
MODULE_NAMES = {
    "Inspector": "检测人员",
    "InspectionRecord": "检测记录",
    "InspectionReport": "检测报告",
}


def _context():
    request = get_current_request()
    user = None
    if request is not None:
        maybe_user = getattr(request, "user", None)
        if maybe_user is not None and getattr(maybe_user, "is_authenticated", False):
            user = maybe_user
    return user, get_client_ip(request)


def _write(action, module, obj, user, ip, detail=""):
    if user is None:
        return
    OperationLog.objects.create(
        user=user,
        username=user.get_username(),
        action=action,
        module=module,
        object_repr=str(obj),
        detail=detail,
        ip=ip,
    )


@receiver(post_save)
def log_model_save(sender, instance, created, **kwargs):
    if not isinstance(instance, TRACKED):
        return
    user, ip = _context()
    _write("create" if created else "update", MODULE_NAMES.get(sender.__name__, sender.__name__), instance, user, ip)


@receiver(post_delete)
def log_model_delete(sender, instance, **kwargs):
    if not isinstance(instance, TRACKED):
        return
    user, ip = _context()
    _write("delete", MODULE_NAMES.get(sender.__name__, sender.__name__), instance, user, ip)


@receiver(m2m_changed, sender=InspectionRecord.inspectors.through)
def log_inspectors_change(sender, instance, action, **kwargs):
    if action not in ("post_add", "post_remove", "post_clear"):
        return
    user, ip = _context()
    _write("update", "检测记录", instance, user, ip, detail="变更检测人员关联")


@receiver(user_logged_in)
def log_login(sender, request, user, **kwargs):
    OperationLog.objects.create(
        user=user,
        username=user.get_username(),
        action="login",
        module="系统",
        object_repr=user.get_username(),
        detail="用户登录成功",
        ip=get_client_ip(request),
    )


@receiver(user_logged_out)
def log_logout(sender, request, user, **kwargs):
    OperationLog.objects.create(
        user=user,
        username=user.get_username() if user else "",
        action="logout",
        module="系统",
        object_repr=user.get_username() if user else "",
        detail="用户退出登录",
        ip=get_client_ip(request),
    )
