"""检测信息管理系统的业务视图。

角色通过 Django Group 控制：管理员 / 审核员 / 检测员。
- 查看：所有已登录用户
- 新增、编辑：管理员、检测员
- 删除：管理员
- 审批：管理员、审核员
- 操作日志：管理员、审核员
"""

from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.db.models import Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from . import cloud_sync
from .forms import InspectionRecordForm, InspectionReportForm, InspectorForm, RegistrationForm
from .middleware import get_client_ip
from .models import ApprovalRecord, InspectionRecord, InspectionReport, Inspector, OperationLog


APP_BUILD = "20261216-record-diameter-ui"


def version(request):
    """轻量构建标记接口，用于确认线上是否加载了最新代码。"""
    return JsonResponse({"build": APP_BUILD})


def roles_required(*roles):
    """基于用户组的角色授权装饰器。"""

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped(request, *args, **kwargs):
            if request.user.is_superuser or request.user.groups.filter(name__in=roles).exists():
                return view_func(request, *args, **kwargs)
            return render(request, "inspection/403.html", status=403)

        return _wrapped

    return decorator


def _log(request, action, module, obj, detail=""):
    """手动补记特殊操作（登录/登出/注册/审批由信号或专门逻辑记录）。"""
    OperationLog.objects.create(
        user=request.user,
        username=request.user.get_username(),
        action=action,
        module=module,
        object_repr=str(obj),
        detail=detail,
        ip=get_client_ip(request),
    )


# ---------------------------------------------------------------- 认证

def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    next_url = request.GET.get("next", "") or request.POST.get("next", "")
    if request.method == "POST":
        user = authenticate(
            request,
            username=request.POST.get("username"),
            password=request.POST.get("password"),
        )
        if user is not None:
            login(request, user)  # 触发 user_logged_in 信号，自动记操作日志
            messages.success(request, f"欢迎回来，{user.get_full_name() or user.username}！")
            return redirect(next_url or "dashboard")
        messages.error(request, "账号或密码错误，请重试。")
    return render(request, "inspection/login.html", {"next": next_url})


@login_required
def logout_view(request):
    logout(request)  # 触发 user_logged_out 信号
    messages.info(request, "您已安全退出。")
    return redirect("login")


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            group, _ = Group.objects.get_or_create(name="检测员")
            user.groups.add(group)
            OperationLog.objects.create(
                user=user,
                username=user.get_username(),
                action="register",
                module="系统",
                object_repr=user.get_username(),
                detail="用户注册并加入检测员组",
                ip=get_client_ip(request),
            )
            login(request, user)
            messages.success(request, "注册成功，已自动登录。")
            return redirect("dashboard")
    else:
        form = RegistrationForm()
    return render(request, "inspection/register.html", {"form": form})


# ---------------------------------------------------------------- 首页

@login_required
def dashboard(request):
    stats = {
        "inspectors": Inspector.objects.filter(is_active=True).count(),
        "records": InspectionRecord.objects.count(),
        "reports": InspectionReport.objects.count(),
        "pending": InspectionReport.objects.filter(approval_status="pending").count(),
        "approved": InspectionReport.objects.filter(approval_status="approved").count(),
        "defects": InspectionRecord.objects.aggregate(total=Sum("defect_count"))["total"] or 0,
    }
    recent_logs = OperationLog.objects.select_related("user")[:8]
    recent_reports = InspectionReport.objects.select_related("record").order_by("-created_at")[:5]
    return render(
        request,
        "inspection/dashboard.html",
        {"stats": stats, "recent_logs": recent_logs, "recent_reports": recent_reports},
    )


# ---------------------------------------------------------------- 检测人员

@login_required
def inspector_list(request):
    qs = Inspector.objects.all()
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(employee_no__icontains=q) | Q(certificate_no__icontains=q))
    return render(request, "inspection/inspector_list.html", {"inspectors": qs, "q": q})


@login_required
def inspector_detail(request, pk):
    inspector = get_object_or_404(Inspector, pk=pk)
    return render(request, "inspection/inspector_detail.html", {"inspector": inspector})


@roles_required("管理员", "检测员")
def inspector_form(request, pk=None):
    obj = get_object_or_404(Inspector, pk=pk) if pk else None
    if request.method == "POST":
        form = InspectorForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, "检测人员信息已保存。")
            return redirect("inspector_list")
    else:
        form = InspectorForm(instance=obj)
    return render(request, "inspection/form.html", {
        "form": form, "title": "编辑检测人员" if obj else "新增检测人员", "cancel_url": "inspector_list",
    })


@roles_required("管理员")
def inspector_delete(request, pk):
    obj = get_object_or_404(Inspector, pk=pk)
    if request.method == "POST":
        obj.delete()  # post_delete 信号自动记日志
        messages.success(request, "检测人员已删除。")
        return redirect("inspector_list")
    return render(request, "inspection/confirm_delete.html", {
        "object": obj, "cancel_url": "inspector_list",
    })


# ---------------------------------------------------------------- 检测记录

@login_required
def record_list(request):
    qs = InspectionRecord.objects.all()
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(record_no__icontains=q) | Q(pipeline_name__icontains=q))
    return render(request, "inspection/record_list.html", {"records": qs, "q": q})


@login_required
def record_detail(request, pk):
    record = get_object_or_404(InspectionRecord, pk=pk)
    return render(request, "inspection/record_detail.html", {"record": record})


@roles_required("管理员", "检测员")
def record_form(request, pk=None):
    obj = get_object_or_404(InspectionRecord, pk=pk) if pk else None
    if request.method == "POST":
        form = InspectionRecordForm(request.POST, instance=obj)
        if form.is_valid():
            instance = form.save(commit=False)
            if not instance.created_by_id:
                instance.created_by = request.user
            instance.save()
            form.save_m2m()
            messages.success(request, "检测记录已保存。")
            return redirect("record_list")
    else:
        form = InspectionRecordForm(instance=obj)
    return render(request, "inspection/form.html", {
        "form": form, "title": "编辑检测记录" if obj else "新增检测记录", "cancel_url": "record_list",
    })


@roles_required("管理员")
def record_delete(request, pk):
    obj = get_object_or_404(InspectionRecord, pk=pk)
    if request.method == "POST":
        obj.delete()
        messages.success(request, "检测记录已删除。")
        return redirect("record_list")
    return render(request, "inspection/confirm_delete.html", {
        "object": obj, "cancel_url": "record_list",
    })


# ---------------------------------------------------------------- 检测报告

@login_required
def report_list(request):
    qs = InspectionReport.objects.select_related("record").all()
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(report_no__icontains=q) | Q(title__icontains=q))
    status = request.GET.get("status", "")
    if status:
        qs = qs.filter(approval_status=status)
    return render(request, "inspection/report_list.html", {
        "reports": qs, "q": q, "status": status,
    })


@login_required
def report_detail(request, pk):
    report = get_object_or_404(InspectionReport, pk=pk)
    approvals = report.approvals.select_related("approver").all()
    return render(request, "inspection/report_detail.html", {
        "report": report, "approvals": approvals,
    })


@roles_required("管理员", "检测员")
def report_form(request, pk=None):
    obj = get_object_or_404(InspectionReport, pk=pk) if pk else None
    if request.method == "POST":
        form = InspectionReportForm(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            instance = form.save(commit=False)
            if not instance.created_by_id:
                instance.created_by = request.user
            instance.save()
            messages.success(request, "检测报告已保存，状态为待审批。")
            return redirect("report_detail", pk=instance.pk)
    else:
        form = InspectionReportForm(instance=obj)
    return render(request, "inspection/form.html", {
        "form": form, "title": "编辑检测报告" if obj else "新增检测报告", "cancel_url": "report_list",
    })


@roles_required("管理员")
def report_delete(request, pk):
    obj = get_object_or_404(InspectionReport, pk=pk)
    if request.method == "POST":
        obj.delete()
        messages.success(request, "检测报告已删除。")
        return redirect("report_list")
    return render(request, "inspection/confirm_delete.html", {
        "object": obj, "cancel_url": "report_list",
    })


@roles_required("管理员", "检测员")
def report_submit(request, pk):
    """提交审批（含驳回后重新提交），仅留痕。"""
    report = get_object_or_404(InspectionReport, pk=pk)
    if request.method == "POST":
        report.approval_status = "pending"
        report.approval_comment = ""
        report.save()
        ApprovalRecord.objects.create(report=report, approver=request.user, action="submit")
        messages.success(request, "报告已提交审批。")
        return redirect("report_detail", pk=pk)
    return render(request, "inspection/confirm_delete.html", {
        "object": report, "cancel_url": "report_detail", "action_name": "提交审批",
        "extra": "提交后将进入待审批状态，由审核员处理。",
    })


@roles_required("管理员", "审核员")
def report_approve(request, pk, action):
    """审批报告：通过或驳回，写入审批记录与操作日志。"""
    report = get_object_or_404(InspectionReport, pk=pk)
    if action not in ("approve", "reject"):
        return redirect("report_detail", pk=pk)
    if request.method == "POST":
        comment = request.POST.get("comment", "").strip()
        if action == "approve":
            report.approval_status = "approved"
            ApprovalRecord.objects.create(
                report=report, approver=request.user, action="approve", comment=comment,
            )
            _log(request, "approve", "检测报告", report, detail="审批通过：" + comment)
            messages.success(request, "报告审批通过。")
        else:
            report.approval_status = "rejected"
            report.approval_comment = comment
            ApprovalRecord.objects.create(
                report=report, approver=request.user, action="reject", comment=comment,
            )
            _log(request, "approve", "检测报告", report, detail="审批驳回：" + comment)
            messages.warning(request, "报告已驳回。")
        report.approved_by = request.user
        report.approved_at = timezone.now()
        report.save()
        return redirect("report_detail", pk=pk)
    return render(request, "inspection/report_approve.html", {
        "report": report, "action": action,
    })


# ---------------------------------------------------------------- 云服务（云端标准库 / LLM）

@login_required
def cloud_standards(request):
    """云端标准库页面：服务端读取云数据库 inspection_standards 表。"""
    rows, error = [], ""
    try:
        rows = cloud_sync.fetch_table("inspection_standards", {
            "select": "code,name,category,summary,created_at",
            "order": "created_at.desc",
        })
    except Exception as exc:  # 云端暂时不可用时仍渲染页面骨架
        error = str(exc)
    return render(request, "inspection/cloud_standards.html", {
        "standards": rows,
        "standards_error": error,
    })


# ---------------------------------------------------------------- 操作记录

@roles_required("管理员", "审核员")
def operation_log(request):
    qs = OperationLog.objects.select_related("user").all()
    action = request.GET.get("action", "")
    if action:
        qs = qs.filter(action=action)
    return render(request, "inspection/log_list.html", {
        "logs": qs, "action": action, "action_choices": OperationLog.ACTION_CHOICES,
    })
