"""Rota de endereço — GET /address/<cep>."""

from flask import Blueprint, jsonify

from .service import AddressMapper, AddressService

address_bp = Blueprint("address", __name__)
_service = AddressService()


@address_bp.get("/address/<path:zip_code>")
def get_address(zip_code: str):
    return jsonify(AddressMapper.to_response(_service.lookup(zip_code))), 200
