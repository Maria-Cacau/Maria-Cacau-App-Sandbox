"""Rotas da Meta"""

from flask import Blueprint, request

from .service import MetaService

meta_bp = Blueprint("meta", __name__)
_service = MetaService()


@meta_bp.put("/meta")
def connect_meta():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    _service.connect(body.get("access_token"), body.get("settings"))
    return "", 204


@meta_bp.delete("/meta")
def disconnect_meta():
    _service.disconnect()
    return "", 204
