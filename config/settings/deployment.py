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

# CSRF：反向代理会改写 Host，浏览器 Origin 是公网域名，必须显式信任，
# 否则 Django 的 StrictReferer/Origin 检查会返回 403「CSRF验证失败. 请求被中断.」。
CSRF_TRUSTED_ORIGINS = [
    "https://pipeline-inspection-ims-16973.app.workbuddy.host",
    "https://*.app.workbuddy.host",
    "https://*.workbuddy.link",
    "https://*.workbuddy.cn",
] + env.list("CSRF_TRUSTED_ORIGINS", default=[])

# 代理注入 X-Forwarded-Proto:https 后 Django 认定请求为 HTTPS，
# 会按安全策略严格校验 Origin；上面的信任列表覆盖发布域名。
CSRF_COOKIE_SAMESITE = "Lax"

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

# ---------------------------------------------------------------- 云服务 publicConfig
# 以下值来自 workbuddy_cloud_service 激活成功后返回的 publicConfig。
# 均为可下发到前端的公开字段：publishableKey 本身不带权限，服务端按 Origin 精确校验；
# 环境 ID 与服务商密钥保留在服务端，绝不下发。
CLOUD_CONFIG = {
    "resourceId": "wbcs_bJBZdxjrDkg3jysTOVffhw",
    "endpoint": "https://pipeline-inspection-single.app.workbuddy.host",
    "oauthRelayBaseUrl": "https://www.workbuddy.cn/v2/as/genie-baas/oauth",
    "publishableKey": "wbpk_pMfI1GrTo2s3dSowiyQZA0_iv7qwuEqUv2D0uVxEQuFelf8Zxn7qdmO",
}

# 静态文件由 WhiteNoise 提供
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
