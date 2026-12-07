import pytest

from ui.formatting import rate, size


@pytest.mark.parametrize(("value", "units", "expected"), [
    (None, "decimal", "Unavailable"),
    (float("nan"), "decimal", "Unavailable"),
    (0, "decimal", "0.0 B"),
    (999, "decimal", "999.0 B"),
    (1000, "decimal", "1.0 KB"),
    (1500, "decimal", "1.5 KB"),
    (999_999, "decimal", "1.0 MB"),
    (1_000_000, "decimal", "1.0 MB"),
    (1_000_000_000, "decimal", "1.0 GB"),
    (1_000_000_000_000, "decimal", "1.0 TB"),
    (1023, "binary", "1,023.0 B"),
    (1024, "binary", "1.0 KiB"),
    (1024**2, "binary", "1.0 MiB"),
    (1024**3, "binary", "1.0 GiB"),
    (1024**4, "binary", "1.0 TiB"),
    (1024**3, "decimal", "1.1 GB"),
])
def test_size(value, units, expected):
    assert size(value, units) == expected


def test_rate_uses_selected_units_and_preserves_unavailable():
    assert rate(1000) == "1.0 KB/s"
    assert rate(1000, "binary") == "1,000.0 B/s"
    assert rate(None) == "Unavailable"
