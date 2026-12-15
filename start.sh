#!/bin/sh
# 公网沙箱启动脚本：建库 -> 初始化演示数据 -> 收集静态文件 -> 启动服务
set -e
cd "$(dirname "$0")"

export DJANGO_SETTINGS_MODULE=config.settings.deployment

python manage.py migrate --noinput
python manage.py shell < seed_data.py || true
python manage.py collectstatic --noinput

exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:${PORT:-8000} \
  --workers 2 \
  --threads 2 \
  --timeout 60
