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
    percent: float | None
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
        self.previous = (timestamp, counters) if counters else None
        if previous is None or self.previous is None:
            return None
        previous_time, previous_counters = previous
        elapsed = timestamp - previous_time
        if elapsed <= 0 or previous_counters.keys() != counters.keys():
            return None
        uploaded = downloaded = 0
        for name, (sent, received) in counters.items():
            last_sent, last_received = previous_counters[name]
            if sent < last_sent or received < last_received:
                return None
            uploaded += sent - last_sent
            downloaded += received - last_received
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


def windows_battery_state():
    """Read battery presence and charging even when no percentage is available."""
    if sys.platform != "win32":
        return None

    class SystemBatteryState(ctypes.Structure):
        _fields_ = [
            ("ac_online", ctypes.c_ubyte),
            ("battery_present", ctypes.c_ubyte),
            ("charging", ctypes.c_ubyte),
            ("discharging", ctypes.c_ubyte),
            ("reserved", ctypes.c_ubyte * 4),
            ("max_capacity", ctypes.c_uint32),
            ("remaining_capacity", ctypes.c_uint32),
            ("rate", ctypes.c_int32),
            ("estimated_time", ctypes.c_uint32),
            ("default_alert_1", ctypes.c_uint32),
            ("default_alert_2", ctypes.c_uint32),
        ]

    # POWER_INFORMATION_LEVEL.SystemBatteryState is 5. STATUS_SUCCESS is 0.
    state = SystemBatteryState()
    query = ctypes.windll.powrprof.CallNtPowerInformation
    if query(5, None, 0, ctypes.byref(state), ctypes.sizeof(state)) != 0:
        return None
    return state


def read_battery():
    native = read(windows_power_status)
    percent = plugged = charging = None
    if native is not None:
        flags = native.battery_flag
        if flags != 255 and flags & 128:
            return None
        if 0 <= native.battery_life_percent <= 100:
            percent = native.battery_life_percent
        plugged = {0: False, 1: True}.get(native.ac_line_status)
        charging = None if flags == 255 else bool(flags & 8)
        if percent is not None and plugged is not None and charging is not None:
            return Battery(percent, plugged, charging)

    state = read(windows_battery_state)
    if state is not None and state.battery_present:
        # MaxCapacity describes the battery when new, so don't derive a percentage from it.
        return Battery(percent, bool(state.ac_online) if plugged is None else plugged,
                       bool(state.charging) if charging is None else charging)
    if native is not None:
        return Battery(percent, plugged, charging) if percent is not None or flags != 255 else None
    if state is not None:
        return None

    sensor = getattr(psutil, "sensors_battery", None)
    battery = read(sensor) if sensor else None
    if battery is not None and 0 <= battery.percent <= 100:
        return Battery(battery.percent, battery.power_plugged)
    return None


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
        network = read(psutil.net_io_counters, pernic=True, nowrap=False)
        timestamp = time.monotonic()
        counters = {name: (network_io.bytes_sent, network_io.bytes_recv)
                    for name, network_io in (network or {}).items()}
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
