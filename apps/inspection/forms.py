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

    资质/证书类型：提供 RT/UT/MT/PT 各Ⅰ、Ⅱ级共 8 个标准复选项（可多选），
    同时保留"其他资质"文本项，用于兼容/延续历史自由文本资质，确保老数据与
    用户新增的人员记录不因改为选项式而丢失。入库仍写入 cert_type 单字段
    （逗号分隔），不改变模型字段类型，云端镜像结构保持不变。
    """

    cert_types = forms.MultipleChoiceField(
        label="资质/证书类型（可多选）",
        choices=Inspector.CERT_TYPE_CHOICES,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="按检测方法选择对应等级，可多选；历史/自定义资质请在下方补充",
    )
    cert_other = forms.CharField(
        label="其他资质（原有/自定义，选填）",
        required=False,
        max_length=200,
        help_text="历史资质或不在上述选项中的资质填此处，多个用逗号分隔，将原样保留",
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
        # 已入库的资质按短码/历史文本拆分回填，编辑保存后旧值不会丢
        tokens = [p.strip() for p in (self.instance.cert_type or "").split(",") if p.strip()]
        allowed = {code for code, _ in Inspector.CERT_TYPE_CHOICES}
        self.fields["cert_types"].initial = [t for t in tokens if t in allowed]
        self.fields["cert_other"].initial = "、".join(t for t in tokens if t not in allowed)
        # 卡片式资质网格：仅 input 使用 form-check-input，避免外层容器被压缩。
        self.fields["cert_types"].widget.template_name = "inspection/widgets/cert_checkbox_grid.html"

    def save(self, commit=True):
        obj = super().save(commit=False)
        selected = list(self.cleaned_data.get("cert_types") or [])
        other = (self.cleaned_data.get("cert_other") or "").replace("，", ",")
        extra = [t.strip() for t in other.split(",") if t.strip()]
        obj.cert_type = ",".join(selected + extra)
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
