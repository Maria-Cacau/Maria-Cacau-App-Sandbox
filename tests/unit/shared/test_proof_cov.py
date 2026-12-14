import pytest

from maria_cacau.shared.proof_cov import classify_total


@pytest.mark.parametrize(("total", "band"), [(0, "vazio"), (5, "baixo"), (500, "medio"), (5000, "alto")])
def test_classify_total_returns_the_band(total, band):
    assert classify_total(total) == band


def test_classify_total_rejects_negative_totals():
    with pytest.raises(ValueError):
        classify_total(-1)
