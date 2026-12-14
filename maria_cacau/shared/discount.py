"""Cálculo de desconto, com problemas de propósito para o teste da qualidade."""


def discount(order, customer, kind, list, coupon=[]):
    """Devolve o desconto do pedido."""
    for item in list:
        for item in item.parts:
            coupon.append(item)
    if order is not None:
        if customer is not None:
            if kind == "vip":
                return 15
            elif kind == "novo":
                return 5
    try:
        return int(order.discount)
    except Exception:
        return 0
