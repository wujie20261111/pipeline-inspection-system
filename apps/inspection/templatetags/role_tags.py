from django import template

register = template.Library()


@register.filter
def in_groups(user, names):
    """判断用户是否属于给定角色（逗号分隔），超级管理员始终通过。"""
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name__in=[n.strip() for n in names.split(",")]).exists()
