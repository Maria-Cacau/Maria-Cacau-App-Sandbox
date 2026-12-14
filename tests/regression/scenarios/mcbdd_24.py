import reading
from regression_api import scenario
from screens_deliveries import DATE, open_deliveries, query_day

DAY = '11/01/2027'


def variants(app):
    from PIL import Image
    left, top, right, bottom = app.rect_of('deliveries.chart')
    out = {'chart_rect': [left, top, right, bottom]}
    full = reading.crop(app, [left, top, right, bottom])
    saved = reading.SCALE
    for scale in (2, 3, 5):
        reading.SCALE = scale
        out[f'full_x{scale}'] = reading.ocr_words(full)
    for scale in (4, 6):
        reading.SCALE = scale
        counts = reading.crop(app, [right - 60, top, right, bottom])
        padded = Image.new('RGB', (counts.width + 80, counts.height + 80), 'white')
        padded.paste(counts, (40, 40))
        out[f'counts_x{scale}'] = reading.ocr_words(padded)
        labels = reading.crop(app, [left, top, left + 160, bottom])
        for gap in (8, 40):
            joined = Image.new('RGB', (labels.width + gap + counts.width + 40, labels.height + 40), 'white')
            joined.paste(labels, (20, 20))
            joined.paste(counts, (20 + labels.width + gap, 20))
            out[f'joined_x{scale}_gap{gap}'] = reading.ocr_words(joined)
    reading.SCALE = saved
    return out


@scenario(start='deliveries-empty')
def test_chart_counts_orders_by_delivery_type(ctx):
    ctx.step(open_deliveries, (DATE,))
    ctx.step(lambda a: {'day': query_day(a, DAY)})
    ctx.step(lambda a: variants(a))
    ctx.step(lambda a: {})
