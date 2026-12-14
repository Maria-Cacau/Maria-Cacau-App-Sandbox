from regression_api import scenario
from screens_deliveries import DATE, open_deliveries, pending_rows, query_day

DAY = '08/12/2026'  # order 90002,0 owes R$ 50,00


@scenario(start='deliveries-empty')
def test_pending_row_shows_order_customer_delivery_phone_and_value(ctx):
    ctx.step(open_deliveries, (DATE,))
    ctx.step(lambda a: {'day': query_day(a, DAY)})

    def row_details(app):
        rows = pending_rows(app, carrier=True)
        wanted = {'order': '90002,0', 'name': 'Cliente Dois', 'carrier': 'Motoboy', 'phone': '11 90000-0002', 'value': 'R$ 50,00'}
        return {'pending_row_details': rows == [wanted], 'rows': rows}

    ctx.step(row_details)
