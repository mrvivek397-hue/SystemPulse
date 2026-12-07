"""Read system metrics without depending on Qt."""
import ctypes
from dataclasses import dataclass
import platform
import sys
import time

import psutil


def read(function, *args, **kwargs):
    """Return None when the operating system cannot provide a reading."""
    try:
        return function(*args, **kwargs)
    except (psutil.Error, OSError, NotImplementedError):
        return None


@dataclass(frozen=True)
class Memory:
    percent: float
    available: int
    total: int


@dataclass(frozen=True)
class Battery:
    percent: float
    plugged_in: bool | None
    charging: bool | None = None


@dataclass(frozen=True)
class Disk:
    mount: str
    filesystem: str
    used: int | None
    total: int | None


@dataclass(frozen=True)
class Process:
    pid: int
    name: str | None
    resident_memory: int | None


@dataclass(frozen=True)
class Snapshot:
    timestamp: float
    cpu: float | None
    memory: Memory | None
    battery: Battery | None
    network: tuple[float, float] | None
    uptime: int | None


class NetworkRates:
    def __init__(self):
        self.previous = None

    def update(self, timestamp, counters):
        previous = self.previous
        self.previous = (timestamp, *counters) if counters is not None else None
        if previous is None or self.previous is None:
            return None
        elapsed = timestamp - previous[0]
        uploaded = counters[0] - previous[1]
        downloaded = counters[1] - previous[2]
        if elapsed <= 0 or uploaded < 0 or downloaded < 0:
            return None
        return uploaded / elapsed, downloaded / elapsed


def windows_power_status():
    """Read documented native Windows power fields without requesting privileges."""
    if sys.platform != "win32":
        return None

    class PowerStatus(ctypes.Structure):
        _fields_ = [
            ("ac_line_status", ctypes.c_ubyte),
            ("battery_flag", ctypes.c_ubyte),
            ("battery_life_percent", ctypes.c_ubyte),
            ("system_status_flag", ctypes.c_ubyte),
            ("battery_life_time", ctypes.c_uint32),
            ("battery_full_life_time", ctypes.c_uint32),
        ]

    status = PowerStatus()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        return None
    return status


def read_battery():
    sensor = getattr(psutil, "sensors_battery", None)
    battery = read(sensor) if sensor else None
    native = read(windows_power_status)
    valid = battery is not None and 0 <= battery.percent <= 100
    if native is None:
        return Battery(battery.percent, battery.power_plugged) if valid else None

    flags = native.battery_flag
    if flags != 255 and flags & 128:  # Windows explicitly reported no system battery.
        return None
    percent = battery.percent if valid else native.battery_life_percent
    if not 0 <= percent <= 100:  # 255 means the percentage is unknown.
        return None
    plugged = {0: False, 1: True}.get(native.ac_line_status)
    if plugged is None and valid:
        plugged = battery.power_plugged
    charging = None if flags == 255 else bool(flags & 8)
    return Battery(percent, plugged, charging)


class SystemMonitor:
    def __init__(self):
        self.network_rates = NetworkRates()
        self.cpu_ready = read(psutil.cpu_percent, interval=None) is not None
        self.boot_time = read(psutil.boot_time)

    def sample(self):
        cpu = read(psutil.cpu_percent, interval=None)
        cpu_ready = self.cpu_ready
        self.cpu_ready = cpu is not None
        memory = read(psutil.virtual_memory)
        network = read(psutil.net_io_counters, nowrap=False)
        timestamp = time.monotonic()
        counters = None if network is None else (network.bytes_sent, network.bytes_recv)
        uptime = None if self.boot_time is None else max(0, int(time.time() - self.boot_time))
        return Snapshot(
            timestamp=timestamp,
            cpu=cpu if cpu_ready else None,
            memory=Memory(memory.percent, memory.available, memory.total) if memory else None,
            battery=read_battery(),
            network=self.network_rates.update(timestamp, counters),
            uptime=uptime,
        )


def list_disks():
    partitions = read(psutil.disk_partitions, all=False)
    if partitions is None:
        return None
    disks = []
    for partition in partitions:
        usage = read(psutil.disk_usage, partition.mountpoint)
        disks.append(Disk(
            partition.mountpoint, partition.fstype,
            usage.used if usage else None,
            usage.total if usage else None,
        ))
    return tuple(disks)


def list_processes():
    def collect():
        rows = []
        for process in psutil.process_iter(["pid", "name", "memory_info"], ad_value=None):
            info = process.info
            memory = info["memory_info"]
            rows.append(Process(info["pid"], info["name"], memory.rss if memory else None))
        return tuple(rows)

    return read(collect)


def system_information():
    return {
        "Computer": platform.node() or None,
        "Platform": f"{platform.system()} {platform.release()}" if sys.platform == "win32" else platform.system() or None,
        "Operating system": platform.platform() or None,
        "Architecture": platform.machine() or None,
        "Processor": platform.processor() or None,
        "Logical processors": read(psutil.cpu_count),
    }
