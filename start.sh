#!/bin/sh
# 公网沙箱启动脚本：建库 -> 初始化演示数据 -> 收集静态文件 -> 启动服务
# build: 20261216-dept-select-ui2 （变更：所属部门选项更新为 综合/销售/检测评价/质量监督管理/财务/总经办）
set -e
cd "$(dirname "$0")"

# 重新发布时先结束旧版本进程，避免沙箱复用旧代码快照
pkill -f "gunicorn config.wsgi:application" || true

export DJANGO_SETTINGS_MODULE=config.settings.deployment

python manage.py migrate --noinput
# seed 阶段关闭云同步，避免演示数据覆盖云端真实数据
WB_CLOUD_SYNC_OFF=1 python manage.py shell < seed_data.py || true
# 云数据库持久化：云端已有数据则恢复到本地覆盖，为空则把 seed 数据首次推送上云
python manage.py cloud_bootstrap || true
python manage.py collectstatic --noinput

exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:${PORT:-8000} \
  --workers 2 \
  --threads 2 \
  --timeout 60
