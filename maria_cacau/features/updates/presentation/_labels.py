from mc_designsystem.components import DSLabel

_TEXT_PADDING = 2


def fitted_width(label: DSLabel, text: str, floor: int = 0) -> int:
    """Largura que mostra `text` inteiro na fonte do rótulo, nunca menor que `floor`."""
    return max(floor, label.fontMetrics().horizontalAdvance(text) + _TEXT_PADDING)
