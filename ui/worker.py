"""Collect system readings away from the GUI event loop."""
from threading import Event
import time

from PySide6.QtCore import QThread, Signal

from core.metrics import SystemMonitor, list_disks, list_processes, system_information


class MonitoringThread(QThread):
    metrics_updated = Signal(object)
    inventory_updated = Signal(object, object)
    system_updated = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.stop_event = Event()

    def run(self):
        monitor = SystemMonitor()
        self.system_updated.emit(system_information())
        first_sample = True
        next_inventory = time.monotonic()
        while not self.stop_event.wait(1):
            self.metrics_updated.emit(monitor.sample())
            now = time.monotonic()
            if first_sample or now >= next_inventory:
                self.inventory_updated.emit(list_disks(), list_processes())
                next_inventory = time.monotonic() + 3
                first_sample = False

    def stop(self):
        self.stop_event.set()
