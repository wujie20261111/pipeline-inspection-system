"""检测信息管理系统的业务模型。

覆盖：检测人员、检测记录、检测报告、审批流转、操作记录。
所有关键模型均带 created_at / updated_at，配合 OperationLog 实现可追溯性。
"""

from django.conf import settings
from django.db import models
from django.utils import timezone


class Inspector(models.Model):
    """检测人员：与系统账号关联，记录资质与授权信息。"""

    LEVEL_CHOICES = [
        ("primary", "初级检测员"),
        ("intermediate", "中级检测员"),
        ("senior", "高级检测员"),
        ("expert", "检测专家"),
    ]

    # 无损检测资质：射线/超声/磁粉/渗透/漏磁 五类，各分Ⅰ、Ⅱ级。
    # 以短码入库（逗号分隔，可多选），显示时映射为中文标签；
    # 历史自由文本资质不在选项内时原样保留显示，避免老数据丢失。
    CERT_TYPE_CHOICES = [
        ("RT-I", "射线检测（RT）Ⅰ级"),
        ("RT-II", "射线检测（RT）Ⅱ级"),
        ("UT-I", "超声检测（UT）Ⅰ级"),
        ("UT-II", "超声检测（UT）Ⅱ级"),
        ("MT-I", "磁粉检测（MT）Ⅰ级"),
        ("MT-II", "磁粉检测（MT）Ⅱ级"),
        ("PT-I", "渗透检测（PT）Ⅰ级"),
        ("PT-II", "渗透检测（PT）Ⅱ级"),
        ("MFL-I", "漏磁检测（MFL）Ⅰ级"),
        ("MFL-II", "漏磁检测（MFL）Ⅱ级"),
    ]

    # 所属部门：单选下拉选项。历史自由文本部门不在选项内时动态保留，不丢数据。
    DEPARTMENT_CHOICES = [
        ("综合部", "综合部"),
        ("销售部", "销售部"),
        ("检测评价部", "检测评价部"),
        ("质量监督管理部", "质量监督管理部"),
        ("财务部", "财务部"),
        ("总经办", "总经办"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inspector_profile",
        verbose_name="关联系统账号",
    )
    name = models.CharField(max_length=50, verbose_name="姓名")
    employee_no = models.CharField(max_length=30, unique=True, verbose_name="工号")
    certificate_no = models.CharField(max_length=50, blank=True, verbose_name="资格证书编号")
    cert_type = models.CharField(max_length=100, blank=True, verbose_name="资质/证书类型")
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES, default="primary", verbose_name="技术等级")
    department = models.CharField(max_length=100, blank=True, verbose_name="所属部门")
    phone = models.CharField(max_length=20, blank=True, verbose_name="联系电话")
    email = models.EmailField(blank=True, verbose_name="邮箱")
    hired_date = models.DateField(null=True, blank=True, verbose_name="入职日期")
    is_active = models.BooleanField(default=True, verbose_name="是否在岗")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        verbose_name = "检测人员"
        verbose_name_plural = "检测人员"
        ordering = ["-created_at"]

    @property
    def cert_type_labels(self):
        """把入库的资质短码（逗号分隔）转为中文标签；未知的历史文本原样显示。"""
        if not self.cert_type:
            return ""
        mapping = dict(self.CERT_TYPE_CHOICES)
        parts = [p.strip() for p in self.cert_type.split(",") if p.strip()]
        return "、".join(mapping.get(p, p) for p in parts)

    def __str__(self):
        return f"{self.name}（{self.employee_no}）"


class InspectionRecord(models.Model):
    """检测记录：一次管道内检测作业的过程数据。"""

    METHOD_CHOICES = [
        ("mfl", "漏磁检测 MFL"),
        ("ut", "超声检测 UT"),
        ("ect", "涡流检测 ECT"),
        ("ili", "其他内检测 ILI"),
    ]
    STATUS_CHOICES = [
        ("draft", "草稿"),
        ("submitted", "已提交"),
        ("archived", "已归档"),
    ]

    record_no = models.CharField(max_length=50, unique=True, verbose_name="记录编号")
    pipeline_name = models.CharField(max_length=100, verbose_name="管道名称/编号")
    pipeline_segment = models.CharField(max_length=100, blank=True, verbose_name="检测管段")
    diameter = models.CharField(max_length=50, blank=True, verbose_name="检测管道口径")
    inspection_date = models.DateField(default=timezone.localdate, verbose_name="检测日期")
    method = models.CharField(max_length=10, choices=METHOD_CHOICES, default="mfl", verbose_name="检测方法")
    equipment = models.CharField(max_length=100, blank=True, verbose_name="检测设备")
    length_km = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="检测长度(km)")
    defect_count = models.PositiveIntegerField(default=0, verbose_name="缺陷数量")
    inspectors = models.ManyToManyField(Inspector, related_name="records", blank=True, verbose_name="检测人员")
    description = models.TextField(blank=True, verbose_name="检测描述/备注")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft", verbose_name="记录状态")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="records_created",
        verbose_name="创建人",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        verbose_name = "检测记录"
        verbose_name_plural = "检测记录"
        ordering = ["-inspection_date", "-created_at"]

    def __str__(self):
        return f"{self.record_no} - {self.pipeline_name}"


class InspectionReport(models.Model):
    """检测报告：由检测记录生成，经过审批后生效。"""

    APPROVAL_CHOICES = [
        ("pending", "待审批"),
        ("approved", "已批准"),
        ("rejected", "已驳回"),
    ]

    report_no = models.CharField(max_length=50, unique=True, verbose_name="报告编号")
    record = models.ForeignKey(
        InspectionRecord,
        on_delete=models.CASCADE,
        related_name="reports",
        verbose_name="关联检测记录",
    )
    title = models.CharField(max_length=200, verbose_name="报告标题")
    conclusion = models.TextField(verbose_name="检测结论")
    recommendations = models.TextField(blank=True, verbose_name="处理建议")
    attachment = models.FileField(upload_to="reports/%Y/%m/", blank=True, verbose_name="报告附件")
    approval_status = models.CharField(max_length=20, choices=APPROVAL_CHOICES, default="pending", verbose_name="审批状态")
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reports_approved",
        verbose_name="审批人",
    )
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name="审批时间")
    approval_comment = models.TextField(blank=True, verbose_name="审批意见")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reports_created",
        verbose_name="创建人",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        verbose_name = "检测报告"
        verbose_name_plural = "检测报告"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.report_no} - {self.title}"


class ApprovalRecord(models.Model):
    """审批流转记录：每次提交/通过/驳回都留痕，满足可追溯要求。"""

    ACTION_CHOICES = [
        ("submit", "提交审批"),
        ("approve", "审批通过"),
        ("reject", "审批驳回"),
    ]

    report = models.ForeignKey(InspectionReport, on_delete=models.CASCADE, related_name="approvals", verbose_name="检测报告")
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name="操作人",
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, verbose_name="操作")
    comment = models.TextField(blank=True, verbose_name="意见")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="操作时间")

    class Meta:
        verbose_name = "审批记录"
        verbose_name_plural = "审批记录"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.report.report_no} - {self.get_action_display()}"


class OperationLog(models.Model):
    """操作记录：自动记录登录、增删改、审批等关键操作。"""

    ACTION_CHOICES = [
        ("login", "登录"),
        ("logout", "退出"),
        ("create", "新增"),
        ("update", "修改"),
        ("delete", "删除"),
        ("approve", "审批"),
        ("register", "注册"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="操作人",
    )
    username = models.CharField(max_length=150, blank=True, verbose_name="账号(留存)")
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, verbose_name="操作类型")
    module = models.CharField(max_length=50, blank=True, verbose_name="业务模块")
    object_repr = models.CharField(max_length=255, blank=True, verbose_name="操作对象")
    detail = models.TextField(blank=True, verbose_name="详情")
    ip = models.GenericIPAddressField(null=True, blank=True, verbose_name="IP 地址")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="操作时间")

    class Meta:
        verbose_name = "操作记录"
        verbose_name_plural = "操作记录"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["-created_at"])]

    def __str__(self):
        return f"{self.username} {self.get_action_display()} {self.module} @ {self.created_at:%Y-%m-%d %H:%M}"
