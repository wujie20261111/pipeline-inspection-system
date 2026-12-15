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
    class Meta:
        model = Inspector
        fields = [
            "name", "employee_no", "certificate_no", "cert_type",
            "level", "department", "phone", "email", "hired_date", "is_active",
        ]
        widgets = {"hired_date": forms.DateInput(attrs={"type": "date"})}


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
