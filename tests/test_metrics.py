from types import SimpleNamespace

import psutil

from core.metrics import NetworkRates, SystemMonitor, list_disks, list_processes


def test_network_rates_use_actual_elapsed_time_and_reset_baselines():
    rates = NetworkRates()
    assert rates.update(10, {"ethernet": (100, 1000)}) is None
    assert rates.update(12.5, {"ethernet": (600, 2000)}) == (200, 400)
    assert rates.update(13, {"ethernet": (10, 20)}) is None
    assert rates.update(14, {"ethernet": (10, 20)}) == (0, 0)
    assert rates.update(15, None) is None
    assert rates.update(16, {"ethernet": (20, 30)}) is None
    assert rates.update(16, {"ethernet": (20, 30)}) is None


def test_network_adapter_changes_discard_the_aggregate_sample():
    rates = NetworkRates()
    assert rates.update(0, {"ethernet": (0, 0)}) is None
    assert rates.update(1, {"ethernet": (5, 10), "wifi": (1000, 2000)}) is None
    assert rates.update(2, {"ethernet": (9, 20), "wifi": (1008, 2030)}) == (12, 40)
    assert rates.update(3, {"wifi": (1014, 2060)}) is None
    assert rates.update(4, {"wifi": (1024, 2070)}) == (10, 10)


def test_unsupported_metrics_stay_unavailable(monkeypatch):
    def unsupported(*args, **kwargs):
        raise NotImplementedError

    for name in ("cpu_percent", "virtual_memory", "sensors_battery", "net_io_counters", "boot_time"):
        monkeypatch.setattr(psutil, name, unsupported, raising=False)
    snapshot = SystemMonitor().sample()
    assert (snapshot.cpu, snapshot.memory, snapshot.battery, snapshot.network, snapshot.uptime) == (None,) * 5


def test_cpu_rewarms_after_read_error(monkeypatch):
    readings = iter((0.0, 42.0, None, 0.0, 15.0))

    def cpu_percent(interval):
        value = next(readings)
        if value is None:
            raise psutil.AccessDenied()
        return value

    monkeypatch.setattr(psutil, "cpu_percent", cpu_percent)
    monitor = SystemMonitor()
    assert [monitor.sample().cpu for _ in range(4)] == [42.0, None, None, 15.0]


def test_disk_list_keeps_inaccessible_volumes(monkeypatch):
    monkeypatch.setattr(psutil, "disk_partitions", lambda all: [
        SimpleNamespace(mountpoint="C:/", fstype="NTFS"),
        SimpleNamespace(mountpoint="D:/", fstype="FAT32"),
    ])

    def usage(path):
        if path == "D:/":
            raise PermissionError
        return SimpleNamespace(used=50, total=100)

    monkeypatch.setattr(psutil, "disk_usage", usage)
    disks = list_disks()
    assert [(d.mount, d.used, d.total) for d in disks] == [("C:/", 50, 100), ("D:/", None, None)]


def test_processes_keep_pid_when_other_details_are_hidden(monkeypatch):
    monkeypatch.setattr(psutil, "process_iter", lambda attrs, ad_value: [
        SimpleNamespace(info={"pid": 4, "name": None, "memory_info": None}),
        SimpleNamespace(info={"pid": 25, "name": "example.exe", "memory_info": SimpleNamespace(rss=8192)}),
    ])
    rows = list_processes()
    assert [(r.pid, r.name, r.resident_memory) for r in rows] == [
        (4, None, None), (25, "example.exe", 8192),
    ]


def test_windows_charging_flag_handles_unknown_and_absent_batteries(monkeypatch):
    from core import metrics

    power = SimpleNamespace(flag=8, success=True, percent=82, ac=1)

    def get_power_status(pointer):
        pointer._obj.battery_flag = power.flag
        pointer._obj.battery_life_percent = power.percent
        pointer._obj.ac_line_status = power.ac
        return power.success

    monkeypatch.setattr(metrics.sys, "platform", "win32")
    monkeypatch.setattr(metrics, "windows_battery_state", lambda: None)
    monkeypatch.setattr(metrics.ctypes, "windll", SimpleNamespace(
        kernel32=SimpleNamespace(GetSystemPowerStatus=get_power_status),
    ), raising=False)

    monkeypatch.setattr(psutil, "sensors_battery", lambda: None, raising=False)
    for flag, expected in ((9, True), (1, False), (255, None)):
        power.flag = flag
        assert metrics.read_battery() == metrics.Battery(82, True, expected)

    power.flag = 128
    assert metrics.read_battery() is None
    power.flag = 255
    power.percent = 255
    assert metrics.read_battery() is None
    power.flag = 8
    assert metrics.read_battery() == metrics.Battery(None, True, True)
    power.success = False
    assert metrics.read_battery() is None
    monkeypatch.setattr(psutil, "sensors_battery",
                        lambda: SimpleNamespace(percent=60, power_plugged=False))
    assert metrics.read_battery() == metrics.Battery(60, False)



def test_windows_extended_power_query_preserves_state_without_inferring_percentage(monkeypatch):
    from core import metrics

    response = SimpleNamespace(success=True, present=True, charging=True)

    def get_state(level, in_buffer, in_size, pointer, out_size):
        assert (level, in_buffer, in_size, out_size) == (5, None, 0, 32)
        state = pointer._obj
        state.battery_present = response.present
        state.ac_online = True
        state.charging = response.charging
        state.max_capacity = 50000
        state.remaining_capacity = 30000
        return 0 if response.success else -1

    monkeypatch.setattr(metrics.sys, "platform", "win32")
    monkeypatch.setattr(metrics, "windows_power_status", lambda: None)
    monkeypatch.setattr(psutil, "sensors_battery", lambda: None, raising=False)
    monkeypatch.setattr(metrics.ctypes, "windll", SimpleNamespace(
        powrprof=SimpleNamespace(CallNtPowerInformation=get_state),
    ), raising=False)
    assert metrics.read_battery() == metrics.Battery(None, True, True)
    response.charging = False
    assert metrics.read_battery() == metrics.Battery(None, True, False)
    response.present = False
    assert metrics.read_battery() is None
    response.present = True
    response.success = False
    assert metrics.read_battery() is None
