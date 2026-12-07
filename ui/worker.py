"""Collect system readings away from the GUI event loop."""
from threading import Condition
import time

from PySide6.QtCore import QThread, Signal

from core.metrics import SystemMonitor, list_disks, list_processes, system_information


class MonitoringThread(QThread):
    metrics_updated = Signal(object)
    inventory_updated = Signal(object, object)
    system_updated = Signal(object)

    def __init__(self, parent=None, interval=1.0):
        super().__init__(parent)
        self.condition = Condition()
        self.interval = interval
        self.stopping = False

    def run(self):
        monitor = SystemMonitor()
        self.system_updated.emit(system_information())
        last_sample = time.monotonic()
        next_inventory = last_sample
        while self.wait_for_sample(last_sample):
            last_sample = time.monotonic()
            self.metrics_updated.emit(monitor.sample())
            if last_sample >= next_inventory:
                self.inventory_updated.emit(list_disks(), list_processes())
                next_inventory = time.monotonic() + 3

    def wait_for_sample(self, last_sample):
        with self.condition:
            while not self.stopping:
                delay = last_sample + self.interval - time.monotonic()
                if delay <= 0:
                    return True
                self.condition.wait(delay)
            return False

    def set_interval(self, seconds):
        with self.condition:
            self.interval = seconds
            self.condition.notify_all()

    def stop(self):
        with self.condition:
            self.stopping = True
            self.condition.notify_all()
