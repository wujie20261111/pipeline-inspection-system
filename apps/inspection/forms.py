"""业务表单：统一为控件加 Bootstrap 样式，便于界面一致。"""

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Inspector, InspectionRecord, InspectionReport


class StyledFormMixin:
    """给所有字段控件注入 form-control / form-select 样式。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            css = widget.attrs.get("class", "")
            if widget.__class__.__name__ in ("CheckboxSelectMultiple", "RadioSelect"):
                # 参考 zostera/django-bootstrap5：form-check-input 只能加在真正的
                # input 上，加到外层 div 会被 Bootstrap 缩成 1em 方块导致选项重叠。
                css = (css + " choice-inputs").strip()
            elif widget.__class__.__name__ == "CheckboxInput":
                css = (css + " form-check-input").strip()
            elif widget.__class__.__name__ == "Select":
                css = (css + " form-select").strip()
            else:
                css = (css + " form-control").strip()
            widget.attrs["class"] = css


class RegistrationForm(StyledFormMixin, UserCreationForm):
    """注册表单：新用户默认加入「检测员」组，由管理员再授予其它角色。"""

    email = forms.EmailField(label="邮箱", required=False)
    full_name = forms.CharField(label="姓名", max_length=50, required=True)

    class Meta:
        model = User
        fields = ("username", "full_name", "email", "password1", "password2")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data.get("email", "")
        user.first_name = self.cleaned_data.get("full_name", "")
        if commit:
            user.save()
        return user


class InspectorForm(StyledFormMixin, forms.ModelForm):
    """检测人员表单。

    资质/证书类型改为单选：RT/UT/MT/PT 各Ⅰ、Ⅱ级只能选一项，或选「其他」后填写。
    历史已存在多项资质时，未选中的旧值放入隐藏字段继续保留，避免人员记录丢失。
    """

    cert_type_choice = forms.ChoiceField(
        label="资质/证书类型（单选）",
        choices=list(Inspector.CERT_TYPE_CHOICES) + [("other", "其他（在下方填写）")],
        required=False,
        widget=forms.RadioSelect,
        help_text="请选择一项检测方法及等级；历史资质可选择「其他」并填写",
    )
    cert_other = forms.CharField(
        label="其他资质（选填）",
        required=False,
        max_length=200,
        help_text="选择「其他」时填写；多个资质用逗号分隔，将原样保留",
    )
    cert_legacy = forms.CharField(widget=forms.HiddenInput(), required=False)
    department = forms.ChoiceField(
        label="所属部门",
        choices=[("", "—— 请选择 ——")] + list(Inspector.DEPARTMENT_CHOICES),
        required=False,
        widget=forms.Select,
    )
    is_active = forms.TypedChoiceField(
        label="是否在岗",
        choices=(("1", "在岗"), ("0", "离岗")),
        coerce=lambda value: value == "1",
        widget=forms.RadioSelect,
        required=True,
    )

    class Meta:
        model = Inspector
        fields = [
            "name", "employee_no", "certificate_no",
            "level", "department", "phone", "email", "hired_date", "is_active",
        ]
        widgets = {"hired_date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tokens = [p.strip() for p in (self.instance.cert_type or "").split(",") if p.strip()]
        allowed = {code for code, _ in Inspector.CERT_TYPE_CHOICES}
        standard = next((t for t in tokens if t in allowed), None)
        if standard:
            choice = standard
            legacy = [t for t in tokens if t != standard]
            other_initial = ""
        elif tokens:
            choice = "other"
            legacy = []
            other_initial = "、".join(tokens)
        else:
            choice = ""
            legacy = []
            other_initial = ""
        self.fields["cert_type_choice"].initial = choice
        self.fields["cert_other"].initial = other_initial
        self.fields["cert_legacy"].initial = ",".join(legacy)
        self.fields["is_active"].initial = "1" if self.instance.is_active else "0"
        # 所属部门：历史自由文本若不在新选项内，追加到下拉，避免编辑老数据时丢失。
        old_dept = (self.instance.department or "").strip()
        dept_field = self.fields["department"]
        if old_dept and old_dept not in dict(Inspector.DEPARTMENT_CHOICES):
            dept_field.choices = list(dept_field.choices) + [(old_dept, old_dept + "（历史）")]
            dept_field.initial = old_dept
        # 单选卡片网格：radio input 自身使用样式类，外层容器只负责布局。
        self.fields["cert_type_choice"].widget.template_name = "inspection/widgets/cert_radio_grid.html"

    def save(self, commit=True):
        obj = super().save(commit=False)
        choice = self.cleaned_data.get("cert_type_choice") or ""
        other = (self.cleaned_data.get("cert_other") or "").replace("，", ",")
        extra = [t.strip() for t in other.split(",") if t.strip()]
        legacy = [t.strip() for t in (self.cleaned_data.get("cert_legacy") or "").split(",") if t.strip()]
        if choice == "other":
            values = extra + legacy
        elif choice:
            values = [choice] + legacy
        else:
            values = extra + legacy
        obj.cert_type = ",".join(values)
        if commit:
            obj.save()
        return obj


class InspectionRecordForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = InspectionRecord
        fields = [
            "record_no", "pipeline_name", "pipeline_segment", "inspection_date",
            "method", "equipment", "length_km", "defect_count", "inspectors",
            "description", "status",
        ]
        widgets = {
            "inspection_date": forms.DateInput(attrs={"type": "date"}),
            "inspectors": forms.CheckboxSelectMultiple,
        }


class InspectionReportForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = InspectionReport
        fields = ["report_no", "record", "title", "conclusion", "recommendations", "attachment"]
