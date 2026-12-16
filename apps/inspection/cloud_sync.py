"""云数据库持久化同步引擎。

设计：本地 SQLite 作为主存储（保留 Django 的权限/审批/审计逻辑），
云端 im_data 表作为持久化镜像。每次业务增改自动 upsert 到云端；
沙箱启动时若云端已有数据则全量恢复到本地，从而"重新发布后数据不丢"。

服务端通过 publicConfig.publishableKey 作为 x-wb-webapp-access-key 头
访问云数据平面（服务端按 Origin 精确校验），仅使用公开字段，不下发任何密钥。
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from decimal import Decimal

from django.conf import settings

# 恢复期间抑制 signals 的反向推送，避免回环
_PULLING = False

# 实体同步与恢复顺序（依赖在前，子表在后）
ENTITY_ORDER = [
    "group", "user", "inspector", "inspectionrecord",
    "inspectionreport", "approvalrecord", "operationlog",
]
SYNC_SET = set(ENTITY_ORDER)


def _base():
    return settings.CLOUD_CONFIG["endpoint"].rstrip("/")


def _key():
    return settings.CLOUD_CONFIG["publishableKey"]


def _request(method, params=None, payload=None):
    url = _base() + "/.cloud/database/rest/im_data"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {
        "x-wb-webapp-access-key": _key(),
        "Origin": _base(),
        "Content-Type": "application/json",
    }
    if method == "POST":
        headers["Prefer"] = "resolution=merge-duplicates,return=representation"
    elif method == "DELETE":
        headers["Prefer"] = "return=minimal"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else []


def fetch_table(table, params=None):
    """服务端读取云端公共表，避免前端 SDK 受发布域名 Origin 限制。"""
    url = _base() + "/.cloud/database/rest/" + table
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {
        "x-wb-webapp-access-key": _key(),
        "Origin": _base(),
        "Content-Type": "application/json",
    }
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else []


def _val(v):
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    # FileField / FieldFile 等：存文件名字符串，避免不可序列化对象
    from django.core.files import File
    if isinstance(v, File):
        return v.name or ""
    return v


def serialize(obj):
    """把 Django 对象序列化为可存 JSONB 的字典。"""
    entity = obj._meta.model_name
    payload = {f.attname: _val(getattr(obj, f.attname)) for f in obj._meta.concrete_fields}
    if entity == "inspectionrecord":
        payload["inspector_ids"] = list(obj.inspectors.values_list("id", flat=True))
    elif entity == "user":
        payload["group_ids"] = list(obj.groups.values_list("id", flat=True))
    elif entity == "group":
        payload["permission_ids"] = list(obj.permissions.values_list("id", flat=True))
    return payload


def _sync_disabled():
    """seed 阶段禁用同步，避免演示数据覆盖云端真实数据。"""
    return os.environ.get("WB_CLOUD_SYNC_OFF") == "1"


def upsert(obj):
    """增量同步单个对象（post_save 钩子调用）。云端不可用时静默跳过，不影响本地操作。"""
    global _PULLING
    if _PULLING or _sync_disabled():
        return
    entity = obj._meta.model_name
    if entity not in SYNC_SET or obj.pk is None:
        return
    try:
        _request("POST", {"on_conflict": "entity,local_id"}, {
            "entity": entity,
            "local_id": str(obj.pk),
            "payload": serialize(obj),
        })
    except Exception:
        pass


def remove(obj):
    """删除云端对应行（post_delete 钩子调用）。"""
    if _PULLING or _sync_disabled():
        return
    entity = obj._meta.model_name
    if entity not in SYNC_SET or obj.pk is None:
        return
    try:
        _request("DELETE", {"entity": "eq." + entity, "local_id": "eq." + str(obj.pk)})
    except Exception:
        pass


def _models():
    from django.contrib.auth.models import Group, User
    from .models import (
        ApprovalRecord, InspectionRecord, InspectionReport, Inspector, OperationLog,
    )
    return {
        "group": Group,
        "user": User,
        "inspector": Inspector,
        "inspectionrecord": InspectionRecord,
        "inspectionreport": InspectionReport,
        "approvalrecord": ApprovalRecord,
        "operationlog": OperationLog,
    }


def push_all():
    """首次部署：把本地（seed 演示）数据全量推送到云端。"""
    models = _models()
    count = 0
    for entity in ENTITY_ORDER:
        model = models[entity]
        for obj in model.objects.all().iterator():
            _request("POST", {"on_conflict": "entity,local_id"}, {
                "entity": entity,
                "local_id": str(obj.pk),
                "payload": serialize(obj),
            })
            count += 1
    return count


def pull_all():
    """重新发布后：从云端全量恢复到本地 SQLite。返回恢复行数。"""
    global _PULLING
    models = _models()
    rows = _request("GET", {"select": "entity,local_id,payload", "limit": "2000"})
    if not rows:
        return 0
    grouped = {}
    for row in rows:
        grouped.setdefault(row["entity"], []).append(row)

    _PULLING = True
    try:
        # 反向清空本地表（先清子表，避免外键冲突）
        for entity in reversed(ENTITY_ORDER):
            models[entity].objects.all().delete()

        # 正向重建
        for entity in ENTITY_ORDER:
            batch = grouped.get(entity, [])
            if not batch:
                continue
            model = models[entity]
            allowed = {f.attname for f in model._meta.concrete_fields}
            auto_fields = [f.attname for f in model._meta.concrete_fields if getattr(f, "auto_now", False) or getattr(f, "auto_now_add", False)]
            if "date_joined" in allowed:
                auto_fields.append("date_joined")
            m2m_keys = {"inspector_ids": "inspectors", "group_ids": "groups", "permission_ids": "permissions"}

            objs, originals = [], {}
            for row in batch:
                payload = dict(row["payload"] or {})
                payload.pop("id", None)
                m2m_values = {k: payload.pop(k) for k in m2m_keys if k in payload}
                p = {k: v for k, v in payload.items() if k in allowed}
                obj = model(id=int(row["local_id"]), **p)
                objs.append(obj)
                originals[obj.pk] = (payload, m2m_values)

            created = model.objects.bulk_create(objs)
            # 修正 auto_now / default=now 字段为云端原始时间
            for obj in created:
                payload, m2m_values = originals[obj.pk]
                corrections = {k: payload[k] for k in auto_fields if k in payload}
                if corrections:
                    model.objects.filter(pk=obj.pk).update(**corrections)
                for key, values in m2m_values.items():
                    getattr(obj, m2m_keys[key]).set(values or [])
    finally:
        _PULLING = False
    return len(rows)


def bootstrap():
    """沙箱启动调用：云端为空则首次推送，否则从云端恢复。"""
    existing = _request("GET", {"select": "entity", "limit": "1"})
    if existing:
        return "restored:%d" % pull_all()
    return "seeded:%d" % push_all()
