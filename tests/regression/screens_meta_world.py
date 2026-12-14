"""What the Meta phrases read from the simulated Meta."""

from netmock import SIMULATION


def meta_posts() -> list[dict]:
    """What Meta received."""
    return SIMULATION.meta_events()


def settle_posts(app, expected: int, seconds: float = 4) -> list[dict]:
    """The posts Meta received once no more arrive: waits for `expected`, then a moment more for an extra one to show."""
    app.until(lambda: len(meta_posts()) >= expected, 10)
    app.until(lambda: len(meta_posts()) > expected, seconds)
    return meta_posts()
