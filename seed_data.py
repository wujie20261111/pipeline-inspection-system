"""初始化演示数据：角色权限、账号、检测人员/记录/报告/审批/操作日志。

用法：python manage.py shell < seed_data.py
"""

from datetime import date, timedelta

from django.contrib.auth.models import Group, Permission, User
from django.utils import timezone

from apps.inspection.models import (
    ApprovalRecord,
    InspectionRecord,
    InspectionReport,
    Inspector,
    OperationLog,
)

APP = "inspection"

# ---------------------------------------------------------------- 角色与权限
all_perms = Permission.objects.filter(content_type__app_label=APP)
perm = {p.codename: p for p in all_perms}


def add_perms(group_name, codenames):
    group, _ = Group.objects.get_or_create(name=group_name)
    for code in codenames:
        if code in perm:
            group.permissions.add(perm[code])
    return group


add_perms(
    "检测员",
    ["add_inspector", "change_inspector", "view_inspector",
     "add_inspectionrecord", "change_inspectionrecord", "view_inspectionrecord",
     "add_inspectionreport", "change_inspectionreport", "view_inspectionreport"],
)
add_perms(
    "审核员",
    ["view_inspector", "view_inspectionrecord",
     "view_inspectionreport", "change_inspectionreport", "delete_inspectionreport"],
)
add_perms(
    "管理员",
    [p.codename for p in all_perms],
)

# ---------------------------------------------------------------- 用户
def ensure_user(username, password, full_name, email, group_name=None, superuser=False):
    user, created = User.objects.get_or_create(
        username=username,
        defaults={"first_name": full_name, "email": email, "is_staff": superuser, "is_superuser": superuser},
    )
    user.set_password(password)
    user.is_staff = superuser or user.is_staff
    user.is_superuser = superuser or user.is_superuser
    user.save()
    if group_name:
        user.groups.add(Group.objects.get(name=group_name))
    return user


admin = ensure_user("admin", "admin123456", "系统管理员", "admin@example.com", "管理员", superuser=True)
reviewer = ensure_user("reviewer", "review123456", "张审核", "reviewer@example.com", "审核员")
inspector_user = ensure_user("inspector1", "inspect123456", "李检测", "inspector1@example.com", "检测员")

# ---------------------------------------------------------------- 检测人员
if Inspector.objects.count() == 0:
    people = [
        ("李检测", "EMP001", "CERT-MFL-2021-001", "漏磁检测Ⅱ级", "intermediate", "检测一部", "13800000001"),
        ("王海", "EMP002", "CERT-UT-2020-018", "超声检测Ⅱ级", "intermediate", "检测一部", "13800000002"),
        ("赵强", "EMP003", "CERT-MFL-2019-007", "漏磁检测Ⅲ级", "senior", "检测二部", "13800000003"),
        ("陈静", "EMP004", "CERT-ECT-2022-011", "涡流检测Ⅱ级", "intermediate", "检测二部", "13800000004"),
        ("刘洋", "EMP005", "CERT-ILI-2018-003", "管道内检测专家", "expert", "技术部", "13800000005"),
    ]
    inspectors = []
    for name, emp, cert, cert_type, level, dept, phone in people:
        inspectors.append(Inspector.objects.create(
            name=name, employee_no=emp, certificate_no=cert, cert_type=cert_type,
            level=level, department=dept, phone=phone,
            hired_date=date(2019, 3, 1), is_active=True,
        ))
    inspectors[0].user = inspector_user
    inspectors[0].save()
else:
    inspectors = list(Inspector.objects.all())

# ---------------------------------------------------------------- 检测记录
if InspectionRecord.objects.count() == 0:
    records = []
    seeds = [
        ("REC-2026-001", "西气东输三线 K123+000~K135+000", "K123~K135", "Φ1219×14.3mm", "mfl", "漏磁内检测器 MFL-3000", 12.5, 37),
        ("REC-2026-002", "中石油某干线 A 段", "A1~A8", "Φ1016×12.7mm", "ut", "超声检测车 UT-200", 8.2, 12),
        ("REC-2026-003", "滨海管道复线 B 段", "B10~B22", "Φ711×9.5mm", "ect", "涡流检测仪 ECT-100", 6.0, 5),
        ("REC-2026-004", "长输管线 C 段内检测", "C1~C15", "Φ914×11.0mm", "mfl", "漏磁内检测器 MFL-3000", 15.8, 54),
    ]
    for idx, (no, name, seg, diameter, method, equip, length, defects) in enumerate(seeds):
        r = InspectionRecord.objects.create(
            record_no=no, pipeline_name=name, pipeline_segment=seg, diameter=diameter,
            inspection_date=date(2026, 11, 10) + timedelta(days=idx * 5),
            method=method, equipment=equip, length_km=length, defect_count=defects,
            description=f"按计划完成 {name} 内检测作业，采集数据完整，设备运行正常。",
            status="submitted", created_by=inspector_user,
        )
        r.inspectors.set(inspectors[: (idx % 3) + 2])
        records.append(r)
else:
    records = list(InspectionRecord.objects.all())

# ---------------------------------------------------------------- 检测报告 + 审批
if InspectionReport.objects.count() == 0:
    report_specs = [
        ("RPT-2026-001", records[0], "西气东输三线内检测报告", "检测发现 37 处金属损失缺陷，其中 3 处达到修理阈值，建议开挖验证。", "approved"),
        ("RPT-2026-002", records[1], "A 段超声检测报告", "未发现超标缺陷，管道状态良好，建议按周期复检。", "pending"),
        ("RPT-2026-003", records[3], "C 段漏磁检测报告", "发现 54 处缺陷，数据需复核，暂不批准。", "rejected"),
        ("RPT-2026-004", records[2], "B 段涡流检测报告", "检测数据完整，缺陷数量在可控范围。", "pending"),
    ]
    reports = []
    for i, (no, rec, title, conclusion, status) in enumerate(report_specs):
        report = InspectionReport.objects.create(
            report_no=no, record=rec, title=title, conclusion=conclusion,
            recommendations="建议按缺陷等级制定维修计划并跟踪复检。" if status != "pending" else "",
            approval_status=status, created_by=inspector_user,
        )
        ApprovalRecord.objects.create(report=report, approver=inspector_user, action="submit",
                                      comment="检测数据已整理完成，提交审批。")
        if status == "approved":
            report.approved_by = reviewer
            report.approved_at = timezone.now() - timedelta(days=2)
            report.save()
            ApprovalRecord.objects.create(report=report, approver=reviewer, action="approve", comment="结论清晰，同意。")
        elif status == "rejected":
            report.approved_by = reviewer
            report.approved_at = timezone.now() - timedelta(days=1)
            report.approval_comment = "缺陷清单需补充复核记录后重新提交。"
            report.save()
            ApprovalRecord.objects.create(report=report, approver=reviewer, action="reject",
                                          comment="缺陷清单需补充复核记录后重新提交。")
        reports.append(report)

# ---------------------------------------------------------------- 操作日志（演示）
if OperationLog.objects.count() == 0:
    samples = [
        (inspector_user, "login", "系统", "inspector1", "用户登录成功", "127.0.0.1"),
        (inspector_user, "create", "检测记录", "REC-2026-001 - 西气东输三线", "新增检测记录", "127.0.0.1"),
        (inspector_user, "create", "检测报告", "RPT-2026-001 - 西气东输三线内检测报告", "新增检测报告", "127.0.0.1"),
        (reviewer, "login", "系统", "reviewer", "用户登录成功", "127.0.0.1"),
        (reviewer, "approve", "检测报告", "RPT-2026-001", "审批通过：结论清晰，同意。", "127.0.0.1"),
        (admin, "login", "系统", "admin", "用户登录成功", "127.0.0.1"),
    ]
    for user, action, module, obj, detail, ip in samples:
        OperationLog.objects.create(
            user=user, username=user.get_username(), action=action, module=module,
            object_repr=obj, detail=detail, ip=ip,
        )

print("演示数据初始化完成")
print("  账号: admin / admin123456 (管理员)")
print("  账号: reviewer / review123456 (审核员)")
print("  账号: inspector1 / inspect123456 (检测员)")
print(f"  检测人员 {Inspector.objects.count()} 人，检测记录 {InspectionRecord.objects.count()} 条，"
      f"检测报告 {InspectionReport.objects.count()} 份，操作记录 {OperationLog.objects.count()} 条")
