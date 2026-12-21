"""
CPU Monitor Pro
Live Hardware Sensor Service

Reads hardware data through PyLibreHardwareMonitor and system memory
through psutil. Sensor polling runs in the worker thread, not the UI thread.
"""

import math
from datetime import datetime

import psutil
from PyLibreHardwareMonitor import Computer


class SensorService:
    def __init__(self):
        print("Starting hardware monitoring engine...")
        self.computer = Computer(
            IsCpuEnabled=True,
            IsGpuEnabled=True,
            IsMotherboardEnabled=True,
            IsMemoryEnabled=True,
            IsStorageEnabled=True,
        )
        # Prime psutil's non-blocking CPU counter.
        psutil.cpu_percent(interval=None)
        print("Hardware monitoring engine initialized.")

    @staticmethod
    def valid_number(value):
        try:
            number = float(value)
            return number if math.isfinite(number) else None
        except (TypeError, ValueError):
            return None

    @staticmethod
    def first_device(data):
        if isinstance(data, dict) and data:
            return next(iter(data.values()))
        return {}

    @staticmethod
    def get_section(device, section):
        if isinstance(device, dict):
            result = device.get(section, {})
            return result if isinstance(result, dict) else {}
        return {}

    @classmethod
    def get_sensor(cls, device, section, name):
        return cls.valid_number(cls.get_section(device, section).get(name))

    def read_snapshot(self):
        """Read one fresh hardware snapshot."""
        cpu_data = self.computer.cpu or {}
        gpu_data = self.computer.gpu or {}
        storage_data = self.computer.storage or {}

        cpu = self.first_device(cpu_data)
        gpu = self.first_device(gpu_data)

        cpu_temps = self.get_section(cpu, "Temperature")
        cpu_temp = self.valid_number(cpu_temps.get("Core (Tctl/Tdie)"))
        if cpu_temp is not None and not (0 < cpu_temp < 125):
            cpu_temp = None

        core_temps = [
            value
            for name, raw in cpu_temps.items()
            if name.startswith("Core #")
            and (value := self.valid_number(raw)) is not None
            and 0 < value < 125
        ]
        if cpu_temp is None and core_temps:
            cpu_temp = sum(core_temps) / len(core_temps)

        cpu_load = self.get_sensor(cpu, "Load", "CPU Total")

        cpu_clocks = self.get_section(cpu, "Clock")
        core_clocks = [
            value
            for name, raw in cpu_clocks.items()
            if name.startswith("Core #")
            and (value := self.valid_number(raw)) is not None
            and value > 0
        ]
        cpu_clock = (
            sum(core_clocks) / len(core_clocks) if core_clocks else None
        )

        cpu_power = self.get_sensor(cpu, "Power", "Package")
        if cpu_power is not None and cpu_power <= 0:
            cpu_power = None

        gpu_load = self.get_sensor(gpu, "Load", "GPU Core")
        if gpu_load is None:
            gpu_load = self.get_sensor(gpu, "Load", "D3D 3D")
        gpu_clock = self.get_sensor(gpu, "Clock", "GPU Core")
        gpu_temp = self.get_sensor(gpu, "Temperature", "GPU Core")
        if gpu_temp is not None and not (0 < gpu_temp < 125):
            gpu_temp = None

        gpu_memory = self.get_section(gpu, "SmallData")
        gpu_memory_used = self.valid_number(
            gpu_memory.get("GPU Memory Used")
        )

        memory = psutil.virtual_memory()
        gib = 1024 ** 3

        storage_temperatures = []
        if isinstance(storage_data, dict):
            for drive_name, drive_data in storage_data.items():
                temperatures = self.get_section(
                    drive_data, "Temperature"
                )
                for sensor_name, raw_value in temperatures.items():
                    value = self.valid_number(raw_value)
                    if value is not None and 0 < value < 125:
                        storage_temperatures.append({
                            "drive": drive_name,
                            "sensor": sensor_name,
                            "temperature": value,
                        })

        return {
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "cpu": {
                "name": next(iter(cpu_data.keys()), "Unknown"),
                "temperature": cpu_temp,
                "load": cpu_load,
                "clock_mhz": cpu_clock,
                "power_w": cpu_power,
                "core_temperatures": core_temps,
            },
            "gpu": {
                "name": next(iter(gpu_data.keys()), "Unknown"),
                "temperature": gpu_temp,
                "load": gpu_load,
                "clock_mhz": gpu_clock,
                "memory_used_mb": gpu_memory_used,
            },
            "memory": {
                "used_gb": memory.used / gib,
                "total_gb": memory.total / gib,
                "available_gb": memory.available / gib,
                "load_percent": memory.percent,
            },
            "storage": storage_temperatures,
        }


if __name__ == "__main__":
    from pprint import pprint

    service = SensorService()
    print("\n===== LIVE HARDWARE SNAPSHOT =====\n")
    pprint(service.read_snapshot(), sort_dicts=False)
