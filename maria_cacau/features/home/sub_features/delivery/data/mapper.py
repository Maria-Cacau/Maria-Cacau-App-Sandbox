"""Mappers de HTTPResponse para domain models."""

from maria_cacau.core.network import HTTPResponse

from ..domain.models import DeliveriesSummary, DeliveryCount, PendentRowModel


class DeliveriesMapper:
    @staticmethod
    def from_response(response: HTTPResponse) -> DeliveriesSummary:
        data = response.json()
        deliveries = [DeliveryCount(**item) for item in data["deliveries"]]
        return DeliveriesSummary(
            unique=data["unique"],
            total=data["total"],
            deliveries=deliveries,
        )


class PaymentsMapper:
    @staticmethod
    def from_response(response: HTTPResponse) -> list[PendentRowModel]:
        data = response.json()
        return [
            PendentRowModel(
                number=order["number"],
                name=order["customer"]["name"],
                phone=order["customer"]["phone"],
                delivery_type=order["delivery"]["type"],
                amount_pendent=order["financial"]["amount_pendent"],
            )
            for order in data["orders"]
        ]
