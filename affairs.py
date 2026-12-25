# -*- coding: utf-8 -*-
"""班级事务业务层（Service）：字段校验、统一响应格式与业务异常。

Controller(app.py) 只负责解析 HTTP 请求与返回 JSON，校验规则集中在本模块，
DAO(db.py) 只负责执行 SQL，形成「控制层 → 业务层 → 数据访问层」三层结构。
"""
# 允许的字段白名单：防止客户端传入 publisher_id 等越权字段（接口安全性）
ALLOWED_FIELDS = ("title", "description", "type", "status")
VALID_STATUS = ("pending", "ongoing", "done")
VALID_TYPES = ("通知", "活动", "作业", "会议", "其他")


class ApiError(Exception):
    """业务异常：携带 HTTP 状态码与面向前端的错误信息。"""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def ok(data=None, message="ok", code=0):
    """统一成功响应：{code, message, data}。"""
    return {"code": code, "message": message, "data": data}


def fail(message, code=400):
    """统一失败响应：code 与 HTTP 状态码一致，便于前端联调排查。"""
    return {"code": code, "message": message, "data": None}


def validate_payload(payload, partial=False):
    """校验并规整事务字段，返回可直接交给 DAO 的 dict。

    partial=True 用于 PUT：只更新提交的字段，未提交的保持原值。
    publisher_id 不允许由客户端传入，由 Controller 从登录会话注入。
    """
    if not isinstance(payload, dict):
        raise ApiError("请求体必须是 JSON 对象", 400)
    if set(payload) - set(ALLOWED_FIELDS):
        raise ApiError("包含不允许的字段", 400)

    fields = {}
    if "title" in payload or not partial:
        title = str(payload.get("title") or "").strip()
        if not title:
            raise ApiError("标题不能为空", 400)
        if len(title) > 100:
            raise ApiError("标题不能超过 100 个字符", 400)
        fields["title"] = title

    if "description" in payload or not partial:
        fields["description"] = str(payload.get("description") or "").strip() or None

    if "type" in payload or not partial:
        type_ = str(payload.get("type") or "").strip() or "其他"
        if len(type_) > 40:
            raise ApiError("类型不能超过 40 个字符", 400)
        fields["type"] = type_

    if "status" in payload or not partial:
        status = str(payload.get("status") or "pending").strip()
        if status not in VALID_STATUS:
            raise ApiError("状态必须是 pending / ongoing / done 之一", 400)
        fields["status"] = status

    return fields
