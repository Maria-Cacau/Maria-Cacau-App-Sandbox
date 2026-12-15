"""Models utilizados no módulo de resumo de entregas."""

from dataclasses import dataclass


@dataclass
class DeliveryCount:
    type: str
    count: int


@dataclass
class DeliveriesSummary:
    unique: int
    total: int
    deliveries: list[DeliveryCount]


@dataclass(frozen=True)
class PendentRowModel:
    number: str
    name: str
    phone: str
    delivery_type: str
    amount_pendent: float


@dataclass
class DeliveryModel:
    deliveries: DeliveriesSummary
    pendent_orders: list[PendentRowModel]


@dataclass(frozen=True)
class DeliveryStatsModel:
    total: int
    pendent: int
    carriers: int


@dataclass(frozen=True)
class PendentTableRowModel:
    number: str
    name: str
    carrier: str
    phone: str
    amount: str


@dataclass(frozen=True)
class CarrierRowModel:
    label: str
    value: int
    text: str


@dataclass
class DeliverySummaryModel:
    date: str
    date_label: str
    stats: DeliveryStatsModel
    carrier_rows: list[CarrierRowModel]
    pendent_rows: list[PendentTableRowModel]
    report: str
