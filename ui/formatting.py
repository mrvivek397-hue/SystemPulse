"""Format raw bytes and durations consistently across SystemPulse."""
import math

UNITS = {
    "decimal": (1000, ("B", "KB", "MB", "GB", "TB", "PB", "EB")),
    "binary": (1024, ("B", "KiB", "MiB", "GiB", "TiB", "PiB", "EiB")),
}


def size(value, units="decimal"):
    if value is None or not math.isfinite(value):
        return "Unavailable"
    base, labels = UNITS[units]
    amount = float(value)
    for unit in labels:
        if abs(round(amount, 1)) < base or unit == labels[-1]:
            return f"{amount:,.1f} {unit}"
        amount /= base


def rate(value, units="decimal"):
    formatted = size(value, units)
    return formatted if formatted == "Unavailable" else f"{formatted}/s"


def uptime(seconds):
    if seconds is None:
        return "Unavailable"
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes = remainder // 60
    return f"{days}d {hours:02}h {minutes:02}m"
