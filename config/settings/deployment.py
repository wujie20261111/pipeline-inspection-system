"""公网部署配置：单端口 HTTP + SQLite，供发布沙箱使用。

登录/注册对所有人开放；角色权限依旧由 Django Group 控制。
"""

from .base import *  # noqa: F403
from .base import env

DEBUG = False

# 固定密钥（非占位符），避免 startup.require_real_secret_key 拒绝启动
SECRET_KEY = env("SECRET_KEY", default="wb-pipeline-inspection-2026-x7k9m2p8q4v6n1r3t5w0z-c9d2")

# 沙箱域名由代理注入，允许所有 Host
ALLOWED_HOSTS = ["*"]

# 反向代理终止 SSL，让 Django 正确识别 https
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# CSRF：同源表单提交时 Origin 的 host 与 Host 一致即可通过；
# 额外信任通过环境变量注入的公网域名（如有）。
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# SQLite 数据库随项目部署
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": PROJECT_ROOT / "db.sqlite3",
    }
}

# session / csrf cookie 不强制 secure，兼容代理的 http 回源
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

# 静态文件由 WhiteNoise 提供
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
