"""Models utilizados no módulo de resumo de produtos."""

from dataclasses import dataclass, field

from maria_cacau.assets import strings
from maria_cacau.core.helpers import format_int


@dataclass(frozen=True)
class ProductRowModel:
    name: str
    quantity: int

    @property
    def quantity_label(self) -> str:
        """Quantidade com separador de milhar: 1234 → "1.234"."""
        return format_int(self.quantity)

    @property
    def total_label(self) -> str:
        """Quantidade com unidade, usada na tabela do período."""
        return strings.PRODUCTS_QUANTITY.format(quantity=self.quantity_label)


@dataclass
class OrderModel:
    number: str
    phone: str
    delivery_type: str
    delivery_date: str
    products: list[ProductRowModel] = field(default_factory=list)

    @property
    def number_label(self) -> str:
        """Número do pedido para exibição: "#26766"."""
        return strings.PRODUCTS_ORDER_NUMBER.format(number=self.number)


@dataclass
class DayModel:
    date: str
    orders: list[OrderModel]
    products: list[ProductRowModel]

    @property
    def orders_label(self) -> str:
        """Contagem de pedidos do dia: "3 pedido(s)"."""
        return strings.PRODUCTS_ORDERS_COUNT.format(count=len(self.orders))

    @property
    def summary_label(self) -> str:
        """Pedidos e itens do dia: "3 pedido(s) · 120 itens"."""
        items = format_int(sum(p.quantity for p in self.products))
        return strings.PRODUCTS_DAY_SUMMARY.format(orders=self.orders_label, items=items)


@dataclass(frozen=True)
class SummaryStatsModel:
    orders: int
    items: int
    unique_products: int

    @property
    def orders_label(self) -> str:
        return format_int(self.orders)

    @property
    def items_label(self) -> str:
        return format_int(self.items)

    @property
    def unique_products_label(self) -> str:
        return format_int(self.unique_products)

    @property
    def total_items_label(self) -> str:
        """Total geral de unidades para o rodapé da tabela do período."""
        return strings.PRODUCTS_TOTAL_QUANTITY.format(quantity=self.items_label)


@dataclass
class ProductsSummaryModel:
    start: str
    end: str
    stats: SummaryStatsModel
    products: list[ProductRowModel]
    days: list[DayModel]
    report: str

    @property
    def chart_products(self) -> list[ProductRowModel]:
        """Produtos do período do maior para o menor total, para o gráfico de barras."""
        return sorted(self.products, key=lambda p: (-p.quantity, p.name))
