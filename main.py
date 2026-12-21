
"""
CPU MONITOR PRO
Advanced Windows Hardware Monitoring Dashboard

Requirements:
    PySide6
    pyqtgraph
    psutil
    pythonnet
    PyLibreHardwareMonitor
"""

import sys
import ctypes
from pathlib import Path
from PySide6.QtGui import QIcon
from collections import deque
from datetime import datetime

import pyqtgraph as pg

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QFrame,
    QScrollArea,
    QComboBox,
)

from sensor_service import SensorService

APP_ID = "com.soham.cpumonitorpro"

def set_windows_app_id():
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            APP_ID
        )

def get_icon_path():
    """
    Resolve the icon in both normal Python and PyInstaller onedir builds.
    PyInstaller 6 places --add-data files under _internal by default.
    """
    if getattr(sys, "frozen", False):
        candidates = [
            Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent)) / "icon.ico",
            Path(sys.executable).resolve().parent / "icon.ico",
        ]
    else:
        candidates = [Path(__file__).resolve().parent / "icon.ico"]

    for candidate in candidates:
        if candidate.is_file():
            return candidate

    return candidates[0]


# ============================================================
# COLOUR SYSTEM
# ============================================================

GREEN = "#22C55E"
YELLOW = "#FBBF24"
RED = "#EF4444"
BLUE = "#60A5FA"
PURPLE = "#A78BFA"

BACKGROUND = "#0B1020"
PANEL = "#141C2F"
PANEL_LIGHT = "#1B263B"
BORDER = "#26344D"
TEXT = "#F1F5F9"
MUTED = "#94A3B8"


def usage_color(value):
    """Dynamic traffic-light colours for percentage usage."""

    if value is None:
        return MUTED

    if value < 50:
        return GREEN

    if value < 70:
        return YELLOW

    return RED


def temperature_color(value):
    """Thermal status colours."""

    if value is None:
        return MUTED

    if value < 70:
        return GREEN

    if value < 85:
        return YELLOW

    return RED


def storage_color(value):
    if value is None:
        return MUTED

    if value < 50:
        return GREEN

    if value < 60:
        return YELLOW

    return RED


def status_text(value, mode="usage"):
    if value is None:
        return "UNAVAILABLE"

    if mode == "temperature":
        if value < 70:
            return "NORMAL"
        if value < 85:
            return "WARM"
        return "HOT"

    if mode == "storage":
        if value < 50:
            return "NORMAL"
        if value < 60:
            return "WARM"
        return "HOT"

    if value < 50:
        return "NORMAL"
    if value < 70:
        return "MODERATE"
    return "HIGH"


# ============================================================
# SENSOR WORKER
# ============================================================

class SensorWorker(QThread):

    data_received = Signal(dict)
    error_received = Signal(str)
    status_changed = Signal(str)

    def __init__(self):
        super().__init__()
        self.running = True

    def run(self):

        try:
            self.status_changed.emit("INITIALIZING SENSORS")

            service = SensorService()

            self.status_changed.emit("HARDWARE MONITORING ACTIVE")

            while self.running:

                try:
                    snapshot = service.read_snapshot()
                    self.data_received.emit(snapshot)

                except Exception as error:
                    self.error_received.emit(str(error))

                self.msleep(2000)

        except Exception as error:
            self.error_received.emit(str(error))
            self.status_changed.emit("SENSOR INITIALIZATION FAILED")

    def stop(self):
        self.running = False
        self.wait(5000)


# ============================================================
# METRIC CARD
# ============================================================

class MetricCard(QFrame):

    def __init__(self, title, description, unit=""):

        super().__init__()

        self.unit = unit

        self.setObjectName("metricCard")
        self.setMinimumHeight(155)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 17, 20, 17)
        layout.setSpacing(9)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("metricTitle")

        self.value_label = QLabel("--")
        self.value_label.setObjectName("metricValue")

        self.description_label = QLabel(description)
        self.description_label.setObjectName("mutedText")

        self.status_label = QLabel("WAITING FOR DATA")
        self.status_label.setObjectName("statusLabel")

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.description_label)
        layout.addStretch()
        layout.addWidget(self.status_label)

        self.set_value(None)

    def set_value(self, value, mode="usage", decimals=1):

        if value is None:
            self.value_label.setText("--")
            self.value_label.setStyleSheet(
                f"color: {MUTED}; font-size: 29px; font-weight: bold;"
            )
            self.status_label.setText("SENSOR UNAVAILABLE")
            self.status_label.setStyleSheet(
                f"color: {MUTED}; font-size: 10px; font-weight: bold;"
            )
            return

        color_functions = {
            "usage": usage_color,
            "temperature": temperature_color,
            "storage": storage_color,
            "neutral": lambda _: BLUE,
        }

        color = color_functions.get(mode, usage_color)(value)

        self.value_label.setText(
            f"{value:.{decimals}f}{self.unit}"
        )

        self.value_label.setStyleSheet(
            f"color: {color}; font-size: 29px; font-weight: bold;"
        )

        if mode == "neutral":
            self.status_label.setText("LIVE READING")
        else:
            self.status_label.setText(status_text(value, mode))

        self.status_label.setStyleSheet(
            f"color: {color}; font-size: 10px; font-weight: bold;"
        )


# ============================================================
# GRAPH PANEL
# ============================================================

class GraphPanel(QFrame):
    def __init__(self, title, subtitle, minimum=0, maximum=100):
        super().__init__()
        self.setObjectName("graphPanel")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(17, 15, 17, 15)
        layout.setSpacing(7)

        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        description = QLabel(subtitle)
        description.setObjectName("mutedText")
        layout.addWidget(heading)
        layout.addWidget(description)

        self.plot = pg.PlotWidget()
        self.plot.setBackground(PANEL)
        self.plot.setYRange(minimum, maximum)
        self.plot.showGrid(x=True, y=True, alpha=0.16)
        self.plot.getAxis("left").setTextPen(MUTED)
        self.plot.getAxis("bottom").setTextPen(MUTED)
        self.plot.getAxis("left").setPen(BORDER)
        self.plot.getAxis("bottom").setPen(BORDER)
        self.plot.setLabel("bottom", "Time (seconds)", color=MUTED)
        self.plot.setMouseEnabled(x=False, y=False)
        self.plot.addLegend(offset=(10, 8))
        self.plot.setMinimumHeight(210)
        layout.addWidget(self.plot)

        self.curves = {}

    def create_curve(self, key, color, width=2):
        self.curves[key] = self.plot.plot(
            [], [], pen=pg.mkPen(color=color, width=width), name=key
        )

    def update_curve(self, key, x_values, y_values):
        curve = self.curves.get(key)
        if curve is not None:
            curve.setData(x_values, y_values, connect="finite")


# ============================================================
# MAIN WINDOW
# ============================================================

class MainWindow(QMainWindow):

    HISTORY_LENGTH = 450  # 15 minutes at a 2-second sampling interval

    def __init__(self):

        super().__init__()

        self.setWindowTitle("CPU Monitor Pro")
        self.resize(1450, 950)
        self.setMinimumSize(900, 650)

        self.time_points = deque(maxlen=self.HISTORY_LENGTH)
        self.sample_interval_ms = 2000

        self.cpu_temp_history = deque(maxlen=self.HISTORY_LENGTH)
        self.storage_temp_history = deque(maxlen=self.HISTORY_LENGTH)

        self.cpu_usage_history = deque(maxlen=self.HISTORY_LENGTH)
        self.gpu_usage_history = deque(maxlen=self.HISTORY_LENGTH)
        self.ram_usage_history = deque(maxlen=self.HISTORY_LENGTH)

        self.snapshot_count = 0
        self.last_snapshot = None

        self.setStyleSheet("""
            QMainWindow {
                background: #0B1020;
            }

            QWidget {
                color: #F1F5F9;
                font-family: 'Segoe UI';
                font-size: 13px;
            }

            QFrame#metricCard,
            QFrame#graphPanel,
            QFrame#infoPanel {
                background: #141C2F;
                border: 1px solid #26344D;
                border-radius: 13px;
            }

            QLabel#appTitle {
                font-size: 25px;
                font-weight: 800;
                color: #F8FAFC;
            }

            QLabel#metricTitle {
                color: #94A3B8;
                font-size: 11px;
                font-weight: bold;
                letter-spacing: 1px;
            }

            QLabel#metricValue {
                font-size: 29px;
                font-weight: bold;
            }

            QLabel#sectionTitle {
                font-size: 16px;
                font-weight: bold;
                color: #F8FAFC;
            }

            QLabel#mutedText {
                color: #94A3B8;
                font-size: 11px;
            }

            QLabel#statusLabel {
                font-size: 10px;
                font-weight: bold;
            }

            QScrollArea {
                border: none;
                background: transparent;
            }

            QScrollBar:vertical {
                background: #0B1020;
                width: 8px;
                margin: 0;
            }

            QScrollBar::handle:vertical {
                background: #334155;
                border-radius: 4px;
                min-height: 25px;
            }
        """)

        self.build_ui()
        self.start_monitoring()

    # --------------------------------------------------------
    # USER INTERFACE
    # --------------------------------------------------------

    def build_ui(self):

        central = QWidget()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(18)

        # HEADER

        header = QHBoxLayout()

        title_column = QVBoxLayout()

        app_title = QLabel("CPU MONITOR PRO")
        app_title.setObjectName("appTitle")

        subtitle = QLabel(
            "ADVANCED HARDWARE PERFORMANCE & THERMAL MONITORING"
        )
        subtitle.setObjectName("mutedText")

        title_column.addWidget(app_title)
        title_column.addWidget(subtitle)

        header.addLayout(title_column)
        header.addStretch()

        self.connection_label = QLabel("● CONNECTING")
        self.connection_label.setStyleSheet(
            f"color: {YELLOW}; font-weight: bold;"
        )

        self.clock_label = QLabel("--:--:--")
        self.clock_label.setStyleSheet(
            f"color: {MUTED}; font-size: 13px;"
        )

        header.addWidget(self.connection_label)
        header.addSpacing(20)
        header.addWidget(self.clock_label)

        root.addLayout(header)

        # SCROLLABLE DASHBOARD

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        content = QWidget()
        content.setObjectName("dashboardContent")
        dashboard = QVBoxLayout(content)
        dashboard.setContentsMargins(2, 5, 8, 5)
        dashboard.setSpacing(17)

        # OVERVIEW

        overview_title = QLabel("SYSTEM OVERVIEW")
        overview_title.setObjectName("sectionTitle")

        dashboard.addWidget(overview_title)

        cards_grid = QGridLayout()
        cards_grid.setSpacing(12)

        self.cpu_temp_card = MetricCard(
            "CPU TEMPERATURE",
            "AMD Ryzen 5 3500U",
            "°C"
        )

        self.cpu_usage_card = MetricCard(
            "CPU UTILIZATION",
            "Processor load",
            "%"
        )

        self.gpu_usage_card = MetricCard(
            "GPU UTILIZATION",
            "Radeon Vega 8",
            "%"
        )

        self.ram_usage_card = MetricCard(
            "MEMORY UTILIZATION",
            "System RAM",
            "%"
        )

        self.cpu_clock_card = MetricCard(
            "CPU CLOCK",
            "Average core frequency",
            " GHz"
        )

        self.cpu_power_card = MetricCard(
            "CPU PACKAGE POWER",
            "Processor power consumption",
            " W"
        )

        cards = [
            self.cpu_temp_card,
            self.cpu_usage_card,
            self.gpu_usage_card,
            self.ram_usage_card,
            self.cpu_clock_card,
            self.cpu_power_card,
        ]

        for index, card in enumerate(cards):
            cards_grid.addWidget(
                card,
                index // 3,
                index % 3
            )

        dashboard.addLayout(cards_grid)

        # GRAPH SECTION

        graph_title = QLabel("LIVE PERFORMANCE ANALYTICS")
        graph_title.setObjectName("sectionTitle")

        graph_toolbar = QHBoxLayout()
        graph_toolbar.addWidget(graph_title)
        graph_toolbar.addStretch()
        history_label = QLabel("HISTORY")
        history_label.setObjectName("mutedText")
        graph_toolbar.addWidget(history_label)
        self.history_selector = QComboBox()
        self.history_selector.addItem("1 minute", 60)
        self.history_selector.addItem("5 minutes", 300)
        self.history_selector.addItem("15 minutes", 900)
        self.history_selector.setCurrentIndex(1)
        self.history_selector.currentIndexChanged.connect(self.draw_graphs)
        graph_toolbar.addWidget(self.history_selector)
        dashboard.addLayout(graph_toolbar)

        self.performance_graph = GraphPanel(
            "System Utilization",
            "Green < 50%  |  Yellow 50–69%  |  Red ≥ 70%",
            0,
            100,
        )

        self.thermal_graph = GraphPanel(
            "Thermal History",
            "CPU and storage temperature in °C",
            0,
            110,
        )

        self.performance_graph.create_curve("CPU", YELLOW)
        self.performance_graph.create_curve("GPU", BLUE)
        self.performance_graph.create_curve("RAM", PURPLE)
        self.thermal_graph.create_curve("CPU", GREEN)
        self.thermal_graph.create_curve("STORAGE MAX", BLUE)

        dashboard.addWidget(self.performance_graph)
        dashboard.addWidget(self.thermal_graph)

        # STORAGE SECTION

        storage_title = QLabel("STORAGE TEMPERATURES")
        storage_title.setObjectName("sectionTitle")

        dashboard.addWidget(storage_title)

        self.storage_panel = QFrame()
        self.storage_panel.setObjectName("infoPanel")

        self.storage_layout = QVBoxLayout(self.storage_panel)
        self.storage_layout.setContentsMargins(18, 15, 18, 15)

        self.storage_labels = []

        for _ in range(4):

            label = QLabel("Waiting for storage sensors...")
            label.setStyleSheet(f"color: {MUTED};")

            self.storage_layout.addWidget(label)
            self.storage_labels.append(label)

        dashboard.addWidget(self.storage_panel)

        # HARDWARE INFORMATION

        info_title = QLabel("HARDWARE INFORMATION")
        info_title.setObjectName("sectionTitle")

        dashboard.addWidget(info_title)

        self.hardware_info = QLabel(
            "Detecting hardware..."
        )

        self.hardware_info.setWordWrap(True)
        self.hardware_info.setObjectName("mutedText")

        info_panel = QFrame()
        info_panel.setObjectName("infoPanel")

        info_layout = QVBoxLayout(info_panel)
        info_layout.setContentsMargins(18, 15, 18, 15)
        info_layout.addWidget(self.hardware_info)

        dashboard.addWidget(info_panel)

        # FOOTER

        self.footer = QLabel(
            "Waiting for first hardware snapshot..."
        )
        self.footer.setObjectName("mutedText")

        dashboard.addWidget(self.footer)

        scroll.setWidget(content)
        root.addWidget(scroll)

    # --------------------------------------------------------
    # MONITORING
    # --------------------------------------------------------

    def start_monitoring(self):

        self.worker = SensorWorker()

        self.worker.data_received.connect(self.update_dashboard)
        self.worker.error_received.connect(self.show_error)
        self.worker.status_changed.connect(self.update_status)

        self.worker.start()

    def update_status(self, message):

        self.connection_label.setText("● " + message)

        if "ACTIVE" in message:
            color = GREEN
        elif "FAILED" in message:
            color = RED
        else:
            color = YELLOW

        self.connection_label.setStyleSheet(
            f"color: {color}; font-weight: bold;"
        )

    def show_error(self, message):

        self.footer.setText(
            "Sensor warning: " + message[:180]
        )

    # --------------------------------------------------------
    # GRAPH HELPERS
    # --------------------------------------------------------

    @staticmethod
    def valid_value(value):

        if value is None:
            return None

        try:
            value = float(value)

            if value != value or abs(value) == float("inf"):
                return None

            return value

        except (TypeError, ValueError):
            return None

    def draw_graphs(self, *_):
        if not self.time_points:
            return

        selected_seconds = self.history_selector.currentData() if hasattr(self, "history_selector") else 300
        selected_seconds = int(selected_seconds or 300)

        x_all = list(self.time_points)
        cutoff = max(0, x_all[-1] - selected_seconds)
        start_index = next(
            (i for i, value in enumerate(x_all) if value >= cutoff), 0
        )
        x = x_all[start_index:]

        series = {
            "CPU": list(self.cpu_usage_history)[start_index:],
            "GPU": list(self.gpu_usage_history)[start_index:],
            "RAM": list(self.ram_usage_history)[start_index:],
        }
        for name, values in series.items():
            self.performance_graph.update_curve(name, x, values)

        self.thermal_graph.update_curve(
            "CPU", x, list(self.cpu_temp_history)[start_index:]
        )
        self.thermal_graph.update_curve(
            "STORAGE MAX", x, list(self.storage_temp_history)[start_index:]
        )

    # --------------------------------------------------------
    # DASHBOARD UPDATE
    # --------------------------------------------------------

    def update_dashboard(self, data):

        self.last_snapshot = data
        self.snapshot_count += 1

        timestamp = datetime.now()

        self.clock_label.setText(
            timestamp.strftime("%H:%M:%S")
        )

        cpu = data.get("cpu", {})
        gpu = data.get("gpu", {})
        memory = data.get("memory", {})

        cpu_temp = self.valid_value(
            cpu.get("temperature")
        )

        cpu_load = self.valid_value(
            cpu.get("load")
        )

        gpu_load = self.valid_value(
            gpu.get("load")
        )

        ram_load = self.valid_value(
            memory.get("load_percent")
        )

        cpu_clock = self.valid_value(
            cpu.get("clock_mhz")
        )

        cpu_power = self.valid_value(
            cpu.get("power_w")
        )

        # CARDS

        self.cpu_temp_card.set_value(
            cpu_temp,
            "temperature"
        )
        if cpu_temp is not None and cpu_temp >= 85:
            self.cpu_temp_card.status_label.setText("HOT - CHECK COOLING")
        elif cpu_temp is not None and cpu_temp >= 70:
            self.cpu_temp_card.status_label.setText("WARM - ELEVATED")


        self.cpu_usage_card.set_value(
            cpu_load,
            "usage"
        )

        self.gpu_usage_card.set_value(
            gpu_load,
            "usage"
        )

        self.ram_usage_card.set_value(
            ram_load,
            "usage"
        )

        self.cpu_clock_card.set_value(
            cpu_clock / 1000 if cpu_clock is not None else None,
            mode="neutral",
            decimals=2
        )

        self.cpu_power_card.set_value(
            cpu_power,
            mode="neutral",
            decimals=2
        )

        # HISTORY

        self.time_points.append(self.snapshot_count * 2)

        self.cpu_temp_history.append(cpu_temp)
        self.cpu_usage_history.append(cpu_load)
        self.gpu_usage_history.append(gpu_load)
        self.ram_usage_history.append(ram_load)

        storage = data.get("storage", [])

        storage_values = [
            self.valid_value(item.get("temperature"))
            for item in storage
        ]

        storage_values = [
            value for value in storage_values
            if value is not None
        ]

        storage_max = (
            max(storage_values)
            if storage_values else None
        )

        self.storage_temp_history.append(storage_max)

        # STORAGE DETAILS

        for index, label in enumerate(self.storage_labels):

            if index < len(storage):

                item = storage[index]

                name = item.get("drive", "Unknown")
                sensor = item.get("sensor", "Temperature")
                temperature = self.valid_value(
                    item.get("temperature")
                )

                if temperature is not None:

                    color = storage_color(temperature)

                    label.setText(
                        f"{name}  |  {sensor}  |  "
                        f"{temperature:.1f} °C"
                    )

                    label.setStyleSheet(
                        f"color: {color}; font-weight: bold;"
                        "padding: 5px;"
                    )

                else:
                    label.setText(f"{name} | Unavailable")
                    label.setStyleSheet(f"color: {MUTED};")

            else:

                label.setText("No additional storage sensor")
                label.setStyleSheet(f"color: {MUTED};")

        # HARDWARE DETAILS

        self.hardware_info.setText(
            f"CPU: {cpu.get('name', 'Unknown')}\n"
            f"GPU: {gpu.get('name', 'Unknown')}\n"
            f"RAM: {memory.get('used_gb', 0):.2f} GB / "
            f"{memory.get('total_gb', 0):.2f} GB\n"
            f"GPU memory: "
            f"{gpu.get('memory_used_mb') or 'Unavailable'} MB"
        )

        # GRAPHS

        self.draw_graphs()

        self.footer.setText(
            f"Monitoring active  |  "
            f"Refresh: 2 seconds  |  "
            f"Snapshots: {self.snapshot_count}  |  "
            f"Last update: {data.get('timestamp', '--')}"
        )

        self.update_status("HARDWARE MONITORING ACTIVE")

    # --------------------------------------------------------
    # SHUTDOWN
    # --------------------------------------------------------

    def closeEvent(self, event):

        if hasattr(self, "worker") and self.worker.isRunning():
            self.worker.stop()

        event.accept()


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

def main():
    set_windows_app_id()

    app = QApplication(sys.argv)
    app.setApplicationName("CPU Monitor Pro")

    icon_path = get_icon_path()
    app_icon = QIcon(str(icon_path)) if icon_path.is_file() else QIcon()
    app.setWindowIcon(app_icon)

    pg.setConfigOptions(
        antialias=True,
        background=PANEL,
        foreground=TEXT,
    )

    window = MainWindow()
    window.setWindowIcon(app_icon)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()