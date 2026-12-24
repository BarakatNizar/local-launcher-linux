from __future__ import annotations

import json
import logging
import os
import re
import shlex
import shutil
import socket
import ipaddress
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import Qt, QThread, Signal, QObject, QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QPlainTextEdit, QSpinBox, QStackedWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget, QInputDialog, QSplitter, QGroupBox,
    QProgressBar, QCheckBox, QDialog, QDialogButtonBox,
)

from . import __version__
from .benchmark import run_http_benchmark, run_native
from .capabilities import parse_help_options
from .database import Database, utc_now
from .gguf import discover_shard_set, inspect_gguf
from .monitoring import fetch_server_metrics
from .paths import AppPaths
from .runtime import RuntimeBuilder, discover_external, tool_help
from .sessions import ManagedSession


APP_NAME = "Local Launcher Linux"


def button(text: str, primary: bool = False) -> QPushButton:
    item = QPushButton(text)
    item.setProperty("primary", primary)
    item.setMinimumHeight(34)
    return item


def make_table(headers: list[str]) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    return table


def cell(value: object) -> QTableWidgetItem:
    item = QTableWidgetItem(str(value if value is not None else ""))
    item.setFlags(item.flags() ^ Qt.ItemFlag.ItemIsEditable)
    return item


class RuntimeWorker(QThread):
    log_line = Signal(str)
    completed = Signal(dict)
    failed = Signal(str)

    def __init__(self, paths: AppPaths, backend: str, ref: str, jobs: int):
        super().__init__()
        self.paths, self.backend, self.ref, self.jobs = paths, backend, ref, jobs

    def run(self) -> None:
        try:
            result = RuntimeBuilder(self.paths).build(
                self.backend, self.ref, self.jobs, self.log_line.emit
            )
            self.completed.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class BenchmarkWorker(QThread):
    log_line = Signal(str)
    completed = Signal(dict)
    failed = Signal(str)

    def __init__(self, executable: str, model_path: str, output_path: Path,
                 repetitions: int, prompt_tokens: int, generation_tokens: int):
        super().__init__()
        self.executable, self.model_path, self.output_path = executable, model_path, output_path
        self.repetitions = repetitions
        self.prompt_tokens = prompt_tokens
        self.generation_tokens = generation_tokens

    def run(self) -> None:
        try:
            result = run_native(
                self.executable, self.model_path, self.output_path,
                repetitions=self.repetitions, prompt_tokens=self.prompt_tokens,
                generation_tokens=self.generation_tokens, output=self.log_line.emit)
            self.completed.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class HttpBenchmarkWorker(QThread):
    completed = Signal(dict)
    failed = Signal(str)

    def __init__(self, url: str, model: str, prompt: str, count: int, tokens: int,
                 concurrency: int = 1, streaming: bool = False):
        super().__init__()
        self.args = (url, model, prompt, count, tokens, concurrency, streaming)

    def run(self) -> None:
        try:
            self.completed.emit(run_http_benchmark(*self.args))
        except Exception as exc:
            self.failed.emit(str(exc))


class MetricsWorker(QThread):
    completed = Signal(dict)
    failed = Signal(str)

    def __init__(self, host: str, port: int, pid: int | None):
        super().__init__()
        self.host, self.port, self.pid = host, port, pid

    def run(self) -> None:
        try:
            self.completed.emit(fetch_server_metrics(self.host, self.port, self.pid))
        except Exception as exc:
            self.failed.emit(str(exc))


class SessionBridge(QObject):
    output = Signal(str)
    state = Signal(str)
    exited = Signal(int)


class MainWindow(QMainWindow):
    def __init__(self, paths: AppPaths, database: Database):
        super().__init__()
        self.paths = paths
        self.db = database
        self.runners: dict[str, ManagedSession] = {}
        self.bridges: dict[str, SessionBridge] = {}
        self.runtime_worker: RuntimeWorker | None = None
        self.benchmark_worker: BenchmarkWorker | None = None
        self.http_worker: HttpBenchmarkWorker | None = None
        self.metrics_worker: MetricsWorker | None = None
        self.current_session_id: str | None = None
        self.monitor_timer = QTimer(self)
        self.monitor_timer.setInterval(10_000)
        self.monitor_timer.timeout.connect(self._poll_active_server_sessions)
        self.monitor_index = 0
        self.setWindowTitle(APP_NAME)
        self.resize(1380, 900)
        self.setMinimumSize(1040, 680)
        self._build_shell()
        saved_interval = self.db.setting("monitor_interval_seconds", 10)
        if str(saved_interval) in {"5", "10", "15", "30", "60"}:
            self.monitor_interval.setCurrentText(str(saved_interval))
        monitoring_enabled = bool(self.db.setting("auto_monitoring_enabled", True))
        self.auto_monitor.setChecked(monitoring_enabled)
        self.refresh_all()
        if monitoring_enabled:
            self.monitor_timer.start()
        self._log("INFO", "application", "Application started")

    def _build_shell(self) -> None:
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(225)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 20, 16, 18)
        brand = QLabel("LOCAL LAUNCHER")
        brand.setObjectName("brand")
        side.addWidget(brand)
        subtitle = QLabel("Linux · llama.cpp manager")
        subtitle.setObjectName("muted")
        side.addWidget(subtitle)
        side.addSpacing(22)

        self.stack = QStackedWidget()
        self.pages: list[QWidget] = []
        self.nav_buttons: list[QPushButton] = []
        nav = [
            ("Dashboard", self._page_dashboard),
            ("Workspaces & Models", self._page_workspaces),
            ("Runtime Manager", self._page_runtimes),
            ("Configuration Studio", self._page_config),
            ("Sessions", self._page_sessions),
            ("Benchmark Lab", self._page_benchmarks),
            ("Logs & Diagnostics", self._page_logs),
        ]
        for index, (name, factory) in enumerate(nav):
            page = factory()
            self.pages.append(page)
            self.stack.addWidget(page)
            nav_button = QPushButton(name)
            nav_button.setObjectName("navButton")
            nav_button.setCheckable(True)
            nav_button.clicked.connect(lambda checked=False, i=index: self.navigate(i))
            side.addWidget(nav_button)
            self.nav_buttons.append(nav_button)
        side.addStretch(1)
        footer = QLabel(f"v{__version__} · Local llama.cpp manager")
        footer.setObjectName("muted")
        footer.setWordWrap(True)
        side.addWidget(footer)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(24, 20, 24, 20)
        content_layout.addWidget(self.stack)

        root.addWidget(sidebar)
        root.addWidget(content, 1)
        self.setCentralWidget(central)

        self.setStyleSheet("""
            QWidget { background: #111827; color: #e5e7eb; font-size: 13px; }
            #sidebar { background: #0b1220; border-right: 1px solid #263244; }
            #brand { color: #f8fafc; font-weight: 800; font-size: 18px; letter-spacing: 1px; }
            #muted { color: #94a3b8; font-size: 11px; }
            #pageTitle { font-size: 25px; font-weight: 750; color: #f8fafc; }
            #navButton { text-align: left; padding: 11px 12px; border: 0; border-radius: 8px; color: #aebbd0; }
            #navButton:hover { background: #172238; color: #ffffff; }
            #navButton:checked { background: #183a32; color: #9be6c3; font-weight: 700; }
            QPushButton { background: #253247; border: 1px solid #35455d; border-radius: 7px; padding: 7px 12px; }
            QPushButton:hover { background: #33455f; }
            QPushButton[primary="true"] { background: #087f5b; border-color: #087f5b; color: white; font-weight: 700; }
            QPushButton[primary="true"]:hover { background: #099268; }
            QPushButton:disabled { color: #64748b; background: #1b2636; }
            QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {
                background: #0b1220; border: 1px solid #334155; border-radius: 6px;
                padding: 7px; selection-background-color: #087f5b;
            }
            QComboBox QAbstractItemView { background: #111827; selection-background-color: #087f5b; }
            QTableWidget { background: #0b1220; alternate-background-color: #121d2e;
                border: 1px solid #29364a; border-radius: 7px; gridline-color: #253247; }
            QHeaderView::section { background: #1c293c; color: #aebbd0; border: 0; padding: 8px; }
            QGroupBox { border: 1px solid #2c3a4f; border-radius: 9px; margin-top: 12px;
                padding: 12px; font-weight: 700; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; color: #a7f3d0; }
            QProgressBar { border: 1px solid #334155; border-radius: 5px; text-align: center; }
            QProgressBar::chunk { background: #087f5b; }
            QFrame#card { background: #172235; border: 1px solid #2b3a50; border-radius: 10px; }
        """)
        self.navigate(0)

    def _page(self, title: str, description: str = "") -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        layout.addWidget(heading)
        if description:
            info = QLabel(description)
            info.setObjectName("muted")
            info.setWordWrap(True)
            layout.addWidget(info)
        return page, layout

    def _page_dashboard(self) -> QWidget:
        page, layout = self._page("Dashboard", "Local runtime, model, workspace, and execution overview.")
        self.dashboard_summary = QLabel()
        self.dashboard_summary.setObjectName("muted")
        layout.addWidget(self.dashboard_summary)
        row = QHBoxLayout()
        self.dashboard_cards = []
        for title in ("Workspaces", "Models", "Runtimes", "Active sessions"):
            card = QFrame()
            card.setObjectName("card")
            box = QVBoxLayout(card)
            value = QLabel("0")
            value.setStyleSheet("font-size: 27px; font-weight: 800; color: #a7f3d0;")
            label = QLabel(title)
            label.setObjectName("muted")
            box.addWidget(value)
            box.addWidget(label)
            row.addWidget(card)
            self.dashboard_cards.append(value)
        layout.addLayout(row)
        layout.addWidget(QLabel("Recent sessions"))
        self.dashboard_sessions = make_table(["Mode", "Workspace", "Status", "PID", "Started"])
        self.dashboard_sessions.setMaximumHeight(260)
        layout.addWidget(self.dashboard_sessions)
        layout.addWidget(QLabel("Recent events"))
        self.dashboard_events = QPlainTextEdit()
        self.dashboard_events.setReadOnly(True)
        layout.addWidget(self.dashboard_events, 1)
        refresh = button("Refresh dashboard")
        refresh.clicked.connect(self.refresh_dashboard)
        layout.addWidget(refresh, alignment=Qt.AlignmentFlag.AlignRight)
        return page

    def _page_workspaces(self) -> QWidget:
        page, layout = self._page("Workspaces & Models", "Register existing GGUF files. Model files remain at their original locations.")
        top = QHBoxLayout()
        self.workspace_combo = QComboBox()
        self.workspace_combo.currentIndexChanged.connect(self.refresh_models)
        top.addWidget(QLabel("Workspace"))
        top.addWidget(self.workspace_combo, 1)
        create = button("New workspace", True)
        rename = button("Rename")
        archive = button("Archive")
        restore = button("Restore archived")
        create.clicked.connect(self.create_workspace)
        rename.clicked.connect(self.rename_workspace)
        archive.clicked.connect(self.archive_workspace)
        restore.clicked.connect(self.restore_archived_workspace)
        add_model = button("Register GGUF")
        unlink_model = button("Unlink selected model")
        add_model.clicked.connect(self.add_model)
        unlink_model.clicked.connect(self.unlink_selected_model)
        top.addWidget(create)
        top.addWidget(rename)
        top.addWidget(archive)
        top.addWidget(restore)
        top.addWidget(add_model)
        top.addWidget(unlink_model)
        layout.addLayout(top)
        self.models_table = make_table(["Workspace label", "Architecture", "Context", "Assets", "Total size", "Primary path"])
        layout.addWidget(self.models_table, 1)
        model_actions = QHBoxLayout()
        manage_assets = button("Manage selected model assets")
        edit_model = button("Edit workspace label, notes & tags")
        manage_assets.clicked.connect(self.manage_selected_model_assets)
        edit_model.clicked.connect(self.edit_selected_workspace_model)
        delete_archived = button("Delete archived workspace")
        delete_archived.clicked.connect(self.delete_archived_workspace)
        model_actions.addWidget(manage_assets)
        model_actions.addWidget(edit_model)
        model_actions.addWidget(delete_archived)
        model_actions.addStretch(1)
        layout.addLayout(model_actions)
        note = QLabel("Models and companion assets are linked by path. Registration never copies, moves, renames, or deletes your original files.")
        note.setObjectName("muted")
        layout.addWidget(note)
        return page

    def _page_runtimes(self) -> QWidget:
        page, layout = self._page("Runtime Manager", "Install isolated CPU/Vulkan llama.cpp builds or register an existing external runtime.")
        controls = QHBoxLayout()
        self.runtime_ref = QLineEdit("master")
        self.runtime_jobs = QSpinBox()
        self.runtime_jobs.setRange(1, max(1, os.cpu_count() or 4))
        self.runtime_jobs.setValue(min(4, max(1, os.cpu_count() or 4)))
        controls.addWidget(QLabel("Source ref"))
        controls.addWidget(self.runtime_ref, 1)
        controls.addWidget(QLabel("Build jobs"))
        controls.addWidget(self.runtime_jobs)
        layout.addLayout(controls)
        actions = QHBoxLayout()
        self.build_cpu_button = button("Build CPU runtime", True)
        self.build_vulkan_button = button("Build Vulkan runtime")
        detect_button = button("Discover PATH tools")
        custom_button = button("Register executable paths")
        remove_runtime_button = button("Remove selected runtime")
        self.build_cpu_button.clicked.connect(lambda: self.build_runtime("cpu"))
        self.build_vulkan_button.clicked.connect(lambda: self.build_runtime("vulkan"))
        detect_button.clicked.connect(self.discover_runtimes)
        custom_button.clicked.connect(self.register_external_runtime)
        remove_runtime_button.clicked.connect(self.remove_selected_runtime)
        for item in (self.build_cpu_button, self.build_vulkan_button, detect_button,
                     custom_button, remove_runtime_button):
            actions.addWidget(item)
        layout.addLayout(actions)
        self.runtime_progress = QProgressBar()
        self.runtime_progress.setRange(0, 0)
        self.runtime_progress.hide()
        layout.addWidget(self.runtime_progress)
        self.runtime_log = QPlainTextEdit()
        self.runtime_log.setReadOnly(True)
        self.runtime_log.setMaximumHeight(180)
        layout.addWidget(self.runtime_log)
        self.runtimes_table = make_table(["Name", "Backend", "Managed", "Version", "Server", "CLI", "Status"])
        layout.addWidget(self.runtimes_table, 1)
        return page

    def _page_config(self) -> QWidget:
        page, layout = self._page("Configuration Studio", "Advanced configuration. Runtime-specific options are discovered from the selected executable; raw arguments remain available.")
        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        form = QFormLayout(left)
        self.config_workspace = QComboBox()
        self.config_workspace.currentIndexChanged.connect(self._refresh_config_models)
        self.config_model = QComboBox()
        self.config_runtime = QComboBox()
        self.config_mode = QComboBox()
        self.config_mode.addItems(["server", "cli"])
        self.config_mode.currentTextChanged.connect(self._mode_changed)
        self.cli_interactive = QCheckBox("Interactive PTY session")
        self.cli_interactive.setChecked(True)
        self.cli_interactive.setEnabled(False)
        self.cli_prompt = QLineEdit()
        self.cli_prompt.setPlaceholderText("Enter a one-shot prompt when interactive mode is disabled")
        self.cli_prompt.setEnabled(False)
        self.cli_interactive.toggled.connect(
            lambda checked: self.cli_prompt.setEnabled(
                self.config_mode.currentText() == "cli" and not checked
            )
        )
        self.profile_name = QLineEdit("Default profile")
        self.config_host = QLineEdit("127.0.0.1")
        self.config_port = QSpinBox()
        self.config_port.setRange(1, 65535)
        self.config_port.setValue(9090)
        self.config_context = QSpinBox()
        self.config_context.setRange(0, 1_048_576)
        self.config_context.setValue(4096)
        self.config_threads = QSpinBox()
        self.config_threads.setRange(0, 1024)
        self.config_threads.setValue(0)
        self.config_gpu_layers = QSpinBox()
        self.config_gpu_layers.setRange(0, 1000)
        self.config_gpu_layers.setValue(0)
        self.config_temp = QDoubleSpinBox()
        self.config_temp.setRange(0, 5)
        self.config_temp.setSingleStep(0.05)
        self.config_temp.setValue(0.8)
        self.config_top_p = QDoubleSpinBox()
        self.config_top_p.setRange(0, 1)
        self.config_top_p.setSingleStep(0.05)
        self.config_top_p.setValue(0.95)
        self.config_top_k = QSpinBox()
        self.config_top_k.setRange(0, 100000)
        self.config_top_k.setValue(40)
        self.config_predict = QSpinBox()
        self.config_predict.setRange(-2, 1_000_000)
        self.config_predict.setValue(256)
        for label, widget in (
            ("Workspace", self.config_workspace), ("Model", self.config_model),
            ("Runtime", self.config_runtime), ("Execution mode", self.config_mode),
            ("CLI mode", self.cli_interactive), ("One-shot prompt", self.cli_prompt),
            ("Profile name", self.profile_name), ("Server host", self.config_host),
            ("Server port", self.config_port), ("Context size", self.config_context),
            ("CPU threads (0=auto)", self.config_threads),
            ("GPU layers (0=CPU, 99=all)", self.config_gpu_layers),
            ("Temperature", self.config_temp), ("Top-p", self.config_top_p),
            ("Top-k", self.config_top_k), ("Prediction limit", self.config_predict),
        ):
            form.addRow(label, widget)
        left_box = QGroupBox("Profile and common parameters")
        left_box.setLayout(form)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(QLabel("Runtime-discovered parameter inputs"))
        self.parameter_search = QLineEdit()
        self.parameter_search.setPlaceholderText("Filter options by flag or description...")
        self.parameter_search.textChanged.connect(self._filter_parameter_rows)
        right_layout.addWidget(self.parameter_search)
        self.parameter_table = make_table(["Option", "Description", "Value"])
        self.parameter_table.setMinimumHeight(300)
        right_layout.addWidget(self.parameter_table, 3)
        right_layout.addWidget(QLabel("Additional raw arguments (for unclassified or advanced options)"))
        self.extra_arguments = QPlainTextEdit()
        self.extra_arguments.setPlaceholderText("--flash-attn on\\n--batch-size 512")
        right_layout.addWidget(self.extra_arguments, 1)
        right_layout.addWidget(QLabel("Raw executable help"))
        self.capability_text = QPlainTextEdit()
        self.capability_text.setReadOnly(True)
        self.capability_text.setMaximumHeight(150)
        right_layout.addWidget(self.capability_text)
        self.dynamic_options = []
        split.addWidget(left_box)
        split.addWidget(right)
        split.setSizes([580, 650])
        layout.addWidget(split, 1)
        buttons = QHBoxLayout()
        self.saved_profiles = QComboBox()
        self.saved_profiles.setMinimumWidth(210)
        self.saved_profiles.currentIndexChanged.connect(self.refresh_profile_revisions)
        self.saved_revisions = QComboBox()
        self.saved_revisions.setMinimumWidth(70)
        load = button("Load profile")
        save = button("Save profile", True)
        preview = button("Preview arguments")
        launch = button("Validate & launch")
        load.clicked.connect(self.load_profile)
        save.clicked.connect(self.save_profile)
        preview.clicked.connect(self.preview_command)
        launch.clicked.connect(self.launch_from_config)
        buttons.addWidget(QLabel("Saved profiles"))
        buttons.addWidget(self.saved_profiles)
        buttons.addWidget(QLabel("Revision"))
        buttons.addWidget(self.saved_revisions)
        buttons.addWidget(load)
        buttons.addStretch(1)
        buttons.addWidget(save)
        buttons.addWidget(preview)
        buttons.addWidget(launch)
        layout.addLayout(buttons)
        self.config_runtime.currentIndexChanged.connect(self._runtime_selection_changed)
        self.config_mode.currentTextChanged.connect(self.refresh_capabilities)
        self.config_model.currentIndexChanged.connect(self.refresh_capabilities)
        return page

    def _page_sessions(self) -> QWidget:
        page, layout = self._page("Sessions", "Managed server processes and interactive or one-shot CLI sessions.")
        actions = QHBoxLayout()
        refresh = button("Refresh")
        stop = button("Stop selected")
        stop_all = button("Stop all")
        refresh.clicked.connect(self.refresh_sessions)
        stop.clicked.connect(self.stop_selected_session)
        stop_all.clicked.connect(self.stop_all_sessions)
        actions.addWidget(refresh)
        actions.addWidget(stop)
        actions.addWidget(stop_all)
        actions.addStretch(1)
        layout.addLayout(actions)
        self.sessions_table = make_table(["Mode", "Workspace", "Model", "Status", "PID", "Endpoint", "Started", "Session ID"])
        self.sessions_table.itemSelectionChanged.connect(self.session_selected)
        layout.addWidget(self.sessions_table, 1)
        cli_group = QGroupBox("Interactive CLI input")
        cli_layout = QHBoxLayout(cli_group)
        self.cli_input = QLineEdit()
        self.cli_input.setPlaceholderText("Type a message and press Enter...")
        self.cli_send = button("Send")
        self.cli_send.clicked.connect(self.send_cli_input)
        self.cli_input.returnPressed.connect(self.send_cli_input)
        cli_layout.addWidget(self.cli_input, 1)
        cli_layout.addWidget(self.cli_send)
        layout.addWidget(cli_group)
        self.session_output = QPlainTextEdit()
        self.session_output.setReadOnly(True)
        self.session_output.setMaximumBlockCount(5000)
        layout.addWidget(self.session_output, 2)
        monitor_row = QHBoxLayout()
        self.metrics_button = button("Refresh selected server metrics")
        self.metrics_button.clicked.connect(self.refresh_selected_metrics)
        self.auto_monitor = QCheckBox("Automatic telemetry")
        self.auto_monitor.setChecked(True)
        self.auto_monitor.toggled.connect(self._toggle_automatic_monitoring)
        self.monitor_interval = QComboBox()
        self.monitor_interval.addItems(["5", "10", "15", "30", "60"])
        self.monitor_interval.setCurrentText("10")
        self.monitor_interval.currentTextChanged.connect(self._monitor_interval_changed)
        monitor_row.addWidget(self.metrics_button)
        monitor_row.addWidget(self.auto_monitor)
        monitor_row.addWidget(QLabel("Interval (seconds)"))
        monitor_row.addWidget(self.monitor_interval)
        monitor_row.addStretch(1)
        layout.addLayout(monitor_row)
        self.metrics_output = QPlainTextEdit()
        self.metrics_output.setReadOnly(True)
        self.metrics_output.setMaximumHeight(180)
        self.metrics_output.setPlaceholderText("Select a server session and refresh health, server metrics, slots, and /proc process information.")
        layout.addWidget(self.metrics_output)
        layout.addWidget(QLabel("Saved monitoring snapshots"))
        self.telemetry_history_table = make_table(
            ["Captured (UTC)", "Health", "Metrics", "Slots", "Process RSS"]
        )
        self.telemetry_history_table.setMaximumHeight(180)
        layout.addWidget(self.telemetry_history_table)
        return page

    def _page_benchmarks(self) -> QWidget:
        page, layout = self._page("Benchmark Lab", "Run native llama-bench tests or a sequential OpenAI-compatible server baseline.")
        native_group = QGroupBox("Native llama-bench")
        native_form = QFormLayout(native_group)
        self.bench_model = QComboBox()
        self.bench_runtime = QComboBox()
        self.bench_prompt = QSpinBox()
        self.bench_prompt.setRange(1, 100000)
        self.bench_prompt.setValue(512)
        self.bench_generation = QSpinBox()
        self.bench_generation.setRange(1, 100000)
        self.bench_generation.setValue(128)
        self.bench_repeats = QSpinBox()
        self.bench_repeats.setRange(1, 100)
        self.bench_repeats.setValue(3)
        native_form.addRow("Model", self.bench_model)
        native_form.addRow("Runtime", self.bench_runtime)
        native_form.addRow("Prompt tokens", self.bench_prompt)
        native_form.addRow("Generation tokens", self.bench_generation)
        native_form.addRow("Repetitions", self.bench_repeats)
        native_button = button("Run native benchmark", True)
        native_button.clicked.connect(self.run_native_benchmark)
        native_form.addRow(native_button)
        layout.addWidget(native_group)
        http_group = QGroupBox("HTTP server benchmark")
        http_form = QFormLayout(http_group)
        self.http_url = QLineEdit("http://127.0.0.1:9090")
        self.http_model_name = QLineEdit("local-model")
        self.http_prompt = QLineEdit("Explain what a local language model is.")
        self.http_count = QSpinBox()
        self.http_count.setRange(1, 100)
        self.http_count.setValue(3)
        self.http_tokens = QSpinBox()
        self.http_tokens.setRange(1, 4096)
        self.http_tokens.setValue(64)
        self.http_concurrency = QSpinBox()
        self.http_concurrency.setRange(1, 32)
        self.http_concurrency.setValue(1)
        self.http_streaming = QCheckBox("Stream responses (measure TTFT)")
        http_form.addRow("Base URL", self.http_url)
        http_form.addRow("API model name", self.http_model_name)
        http_form.addRow("Prompt", self.http_prompt)
        http_form.addRow("Requests", self.http_count)
        http_form.addRow("Max tokens", self.http_tokens)
        http_form.addRow("Concurrent requests", self.http_concurrency)
        http_form.addRow(self.http_streaming)
        http_button = button("Run HTTP benchmark")
        http_button.clicked.connect(self.run_http_benchmark)
        http_form.addRow(http_button)
        layout.addWidget(http_group)
        self.bench_output = QPlainTextEdit()
        self.bench_output.setReadOnly(True)
        layout.addWidget(self.bench_output, 1)
        history_header = QHBoxLayout()
        history_header.addWidget(QLabel("Saved benchmark history"))
        history_header.addStretch(1)
        refresh_history = button("Refresh history")
        refresh_history.clicked.connect(self.refresh_benchmark_history)
        history_header.addWidget(refresh_history)
        layout.addLayout(history_header)
        self.benchmark_history = make_table(["Started", "Type", "Status", "Workspace", "Model", "Runtime"])
        self.benchmark_history.setMaximumHeight(230)
        layout.addWidget(self.benchmark_history)
        return page

    def _page_logs(self) -> QWidget:
        page, layout = self._page("Logs & Diagnostics", "Application events and local machine diagnostics.")
        row = QHBoxLayout()
        refresh = button("Refresh events")
        backup = button("Back up database")
        diagnostics = button("Show diagnostics")
        restore = button("Restore database")
        refresh.clicked.connect(self.refresh_logs)
        backup.clicked.connect(self.backup_database)
        restore.clicked.connect(self.restore_database)
        diagnostics.clicked.connect(self.show_diagnostics)
        row.addWidget(refresh)
        row.addWidget(backup)
        row.addWidget(restore)
        row.addWidget(diagnostics)
        row.addStretch(1)
        layout.addLayout(row)
        self.logs_table = make_table(["Time (UTC)", "Level", "Category", "Message"])
        layout.addWidget(self.logs_table, 1)
        return page

    def navigate(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for i, item in enumerate(self.nav_buttons):
            item.setChecked(i == index)
        refreshers = {
            0: self.refresh_dashboard, 1: self.refresh_workspaces, 2: self.refresh_runtimes,
            3: self.refresh_config_choices, 4: self.refresh_sessions,
            5: self.refresh_benchmark_choices, 6: self.refresh_logs,
        }
        refreshers[index]()

    def _log(self, level: str, category: str, message: str, details: dict | None = None,
             session_id: str | None = None) -> None:
        try:
            self.db.event(level, category, message, details, session_id)
        except Exception:
            logging.exception("Failed to persist application event")

    def refresh_all(self) -> None:
        self.refresh_workspaces()
        self.refresh_runtimes()
        self.refresh_dashboard()
        self.refresh_sessions()
        self.refresh_logs()

    def refresh_dashboard(self) -> None:
        counts = [
            len(self.db.workspaces()), len(self.db.models()),
            len(self.db.runtimes()),
            len([s for s in self.db.sessions() if s["status"] in {"STARTING", "RUNNING", "STOPPING"}]),
        ]
        for label, value in zip(self.dashboard_cards, counts):
            label.setText(str(value))
        uname = " ".join(os.uname()[:3]) if hasattr(os, "uname") else sys.platform
        self.dashboard_summary.setText(f"System: {uname}  ·  Database: {self.paths.database}")
        rows = self.db.sessions(8)
        self.dashboard_sessions.setRowCount(len(rows))
        for r, item in enumerate(rows):
            workspace = next((w["name"] for w in self.db.workspaces() if w["id"] == item["workspace_id"]), "")
            values = [item["mode"], workspace, item["status"], item["pid"] or "", item["started_at"]]
            for c, value in enumerate(values):
                self.dashboard_sessions.setItem(r, c, cell(value))
        events = self.db.events(8)
        self.dashboard_events.setPlainText("\n".join(
            f'{e["timestamp"]}  [{e["level"]}] {e["category"]}: {e["message"]}' for e in events
        ))

    def refresh_workspaces(self) -> None:
        if not hasattr(self, "workspace_combo"):
            return
        current = self.workspace_combo.currentData()
        self.workspace_combo.blockSignals(True)
        self.workspace_combo.clear()
        for item in self.db.workspaces():
            self.workspace_combo.addItem(item["name"], item["id"])
        index = self.workspace_combo.findData(current)
        if index >= 0:
            self.workspace_combo.setCurrentIndex(index)
        self.workspace_combo.blockSignals(False)
        self.refresh_models()
        self._refresh_config_workspaces()

    def create_workspace(self) -> None:
        name, ok = QInputDialog.getText(self, "New workspace", "Workspace name:")
        if not ok or not name.strip():
            return
        try:
            self.db.create_workspace(name.strip())
            self.refresh_workspaces()
        except Exception as exc:
            QMessageBox.critical(self, "Workspace error", str(exc))

    def rename_workspace(self) -> None:
        workspace_id = self.workspace_combo.currentData()
        if not workspace_id:
            return
        current = self.workspace_combo.currentText()
        name, ok = QInputDialog.getText(self, "Rename workspace", "Workspace name:", text=current)
        if not ok or not name.strip():
            return
        try:
            self.db.rename_workspace(workspace_id, name)
            self.refresh_workspaces()
        except Exception as exc:
            QMessageBox.warning(self, "Rename failed", str(exc))

    def archive_workspace(self) -> None:
        workspace_id = self.workspace_combo.currentData()
        if not workspace_id:
            return
        answer = QMessageBox.question(
            self, "Archive workspace",
            "Archive this workspace? Its models, profiles, sessions, and history are retained.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.archive_workspace(workspace_id)
            self.refresh_workspaces()
        except Exception as exc:
            QMessageBox.warning(self, "Archive failed", str(exc))

    def restore_archived_workspace(self) -> None:
        archived = self.db.archived_workspaces()
        if not archived:
            QMessageBox.information(self, "No archived workspaces", "There are no archived workspaces to restore.")
            return
        labels = [f'{item["name"]} · {item["id"][:8]}' for item in archived]
        selected, ok = QInputDialog.getItem(
            self, "Restore workspace", "Select an archived workspace:", labels, 0, False
        )
        if not ok or not selected:
            return
        selected_id = archived[labels.index(selected)]["id"]
        try:
            self.db.restore_workspace(selected_id)
            self.refresh_workspaces()
        except Exception as exc:
            QMessageBox.warning(self, "Restore failed", str(exc))

    def delete_archived_workspace(self) -> None:
        archived = self.db.archived_workspaces()
        if not archived:
            QMessageBox.information(self, "No archived workspaces", "There are no archived workspaces to delete.")
            return
        labels = [f'{item["name"]} · {item["id"][:8]}' for item in archived]
        selected, ok = QInputDialog.getItem(
            self, "Delete archived workspace", "Select a workspace to permanently delete:",
            labels, 0, False
        )
        if not ok or not selected:
            return
        workspace_id = archived[labels.index(selected)]["id"]
        answer = QMessageBox.warning(
            self, "Permanently delete workspace",
            "The workspace link, workspace notes/tags and its profiles will be deleted. "
            "Global model registrations and model files are retained. "
            "Deletion is blocked when session or benchmark history exists. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.delete_archived_workspace(workspace_id)
            self.refresh_workspaces()
            self.refresh_config_choices()
            self.refresh_benchmark_choices()
        except Exception as exc:
            QMessageBox.warning(self, "Workspace deletion blocked", str(exc))

    def unlink_selected_model(self) -> None:
        workspace_id = self.workspace_combo.currentData()
        row = self.models_table.currentRow()
        if not workspace_id or row < 0:
            QMessageBox.information(self, "Select model", "Select a model row first.")
            return
        item = self.models_table.item(row, 0)
        model_id = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not model_id:
            return
        answer = QMessageBox.question(
            self, "Unlink model",
            "Remove this model from the selected workspace? The global model registration and file will remain.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.db.unlink_model(workspace_id, model_id)
        self.refresh_models()
        self.refresh_config_choices()

    def _selected_workspace_model(self) -> tuple[str, dict] | None:
        workspace_id = self.workspace_combo.currentData()
        row = self.models_table.currentRow()
        if not workspace_id or row < 0:
            return None
        item = self.models_table.item(row, 0)
        model_id = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not model_id:
            return None
        model = next((entry for entry in self.db.models(workspace_id)
                      if entry["id"] == model_id), None)
        return (workspace_id, model) if model else None

    def edit_selected_workspace_model(self) -> None:
        selected = self._selected_workspace_model()
        if not selected:
            QMessageBox.information(self, "Select model", "Select a model row first.")
            return
        workspace_id, model = selected
        dialog = QDialog(self)
        dialog.setWindowTitle("Workspace model details")
        dialog.resize(520, 360)
        form = QFormLayout(dialog)
        label_input = QLineEdit(model.get("label_override") or "")
        label_input.setPlaceholderText(model["label"])
        notes_input = QPlainTextEdit(model.get("notes") or "")
        notes_input.setMinimumHeight(120)
        try:
            tags = json.loads(model.get("tags_json") or "[]")
        except json.JSONDecodeError:
            tags = []
        tags_input = QLineEdit(", ".join(tags if isinstance(tags, list) else []))
        form.addRow("Workspace label (blank uses global label)", label_input)
        form.addRow("Notes", notes_input)
        form.addRow("Tags (comma-separated)", tags_input)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.db.update_workspace_model_metadata(
                workspace_id, model["id"], label_input.text(), notes_input.toPlainText(),
                [tag.strip() for tag in tags_input.text().split(",") if tag.strip()],
            )
            self.refresh_models()
        except Exception as exc:
            QMessageBox.warning(self, "Could not update model details", str(exc))

    @staticmethod
    def _asset_availability(asset: dict) -> str:
        path = Path(asset["file_path"])
        if not path.is_file():
            return "Missing"
        try:
            stat = path.stat()
        except OSError:
            return "Unavailable"
        if stat.st_size != asset["file_size"] or stat.st_mtime_ns != asset["mtime_ns"]:
            return "Changed"
        return "Available"

    def manage_selected_model_assets(self) -> None:
        selected = self._selected_workspace_model()
        if not selected:
            QMessageBox.information(self, "Select model", "Select a model row first.")
            return
        _, model = selected
        model_id = model["id"]
        dialog = QDialog(self)
        dialog.setWindowTitle(f'Model assets · {model.get("display_label") or model["label"]}')
        dialog.resize(940, 480)
        layout = QVBoxLayout(dialog)
        description = QLabel(
            "Assets are references only. Removing an asset here never deletes its original file."
        )
        description.setWordWrap(True)
        layout.addWidget(description)
        table = make_table(["Label", "Type", "Size", "Availability", "Path"])
        layout.addWidget(table, 1)
        controls = QHBoxLayout()
        asset_type = QComboBox()
        asset_type.addItem("Shard", "shard")
        asset_type.addItem("Multimodal projector", "mmproj")
        asset_type.addItem("LoRA adapter", "lora")
        asset_type.addItem("Vocabulary", "vocabulary")
        asset_type.addItem("Auxiliary", "auxiliary")
        add_asset = button("Add asset", True)
        edit_asset = button("Edit label / metadata")
        remove_asset = button("Unlink selected asset")
        close = button("Close")
        controls.addWidget(asset_type)
        controls.addWidget(add_asset)
        controls.addWidget(edit_asset)
        controls.addWidget(remove_asset)
        controls.addStretch(1)
        controls.addWidget(close)
        layout.addLayout(controls)

        def refresh_assets() -> None:
            assets = self.db.model_assets(model_id)
            table.setRowCount(len(assets))
            for index, asset in enumerate(assets):
                path = Path(asset["file_path"])
                values = [
                    asset.get("label") or path.stem, asset["asset_type"],
                    f'{asset["file_size"] / (1024 ** 2):.1f} MiB',
                    self._asset_availability(asset),
                    asset["file_path"],
                ]
                for column, value in enumerate(values):
                    table.setItem(index, column, cell(value))
                table.item(index, 0).setData(Qt.ItemDataRole.UserRole, asset["id"])
                if asset["asset_type"] == "primary":
                    table.item(index, 0).setToolTip("Primary GGUF asset; cannot be unlinked.")
            return

        def add_asset_file() -> None:
            filename, _ = QFileDialog.getOpenFileName(
                dialog, "Select companion asset", str(Path.home()), "All files (*)"
            )
            if not filename:
                return
            path = Path(filename).expanduser().resolve()
            metadata: dict = {}
            if path.suffix.lower() == ".gguf":
                try:
                    metadata = inspect_gguf(path)
                except (OSError, ValueError):
                    metadata = {}
            try:
                self.db.add_model_asset(
                    model_id, path, str(asset_type.currentData()), path.stem, metadata
                )
                refresh_assets()
                self.refresh_models()
            except Exception as exc:
                QMessageBox.warning(dialog, "Could not add asset", str(exc))

        def edit_asset_metadata() -> None:
            row = table.currentRow()
            if row < 0:
                QMessageBox.information(dialog, "Select asset", "Select an asset first.")
                return
            asset_id = table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            asset = next((item for item in self.db.model_assets(model_id)
                          if item["id"] == asset_id), None)
            if not asset:
                return
            label, ok = QInputDialog.getText(
                dialog, "Asset label", "Label:", text=asset.get("label") or ""
            )
            if not ok:
                return
            current_metadata = json.dumps(asset.get("metadata") or {}, indent=2, ensure_ascii=False)
            metadata_text, ok = QInputDialog.getMultiLineText(
                dialog, "Asset metadata", "JSON object:", current_metadata
            )
            if not ok:
                return
            try:
                metadata = json.loads(metadata_text or "{}")
                if not isinstance(metadata, dict):
                    raise ValueError("Asset metadata must be a JSON object.")
                self.db.update_model_asset(asset_id, label, metadata)
                refresh_assets()
            except Exception as exc:
                QMessageBox.warning(dialog, "Invalid asset metadata", str(exc))

        def remove_asset_reference() -> None:
            row = table.currentRow()
            if row < 0:
                QMessageBox.information(dialog, "Select asset", "Select an asset first.")
                return
            asset_id = table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            answer = QMessageBox.question(
                dialog, "Unlink asset",
                "Remove this asset reference from the model? The original file will remain unchanged.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            try:
                self.db.remove_model_asset(asset_id)
                refresh_assets()
                self.refresh_models()
            except Exception as exc:
                QMessageBox.warning(dialog, "Could not unlink asset", str(exc))

        add_asset.clicked.connect(add_asset_file)
        edit_asset.clicked.connect(edit_asset_metadata)
        remove_asset.clicked.connect(remove_asset_reference)
        close.clicked.connect(dialog.accept)
        refresh_assets()
        dialog.exec()

    def add_model(self) -> None:
        workspace_id = self.workspace_combo.currentData()
        if not workspace_id:
            QMessageBox.warning(self, "No workspace", "Create or select a workspace first.")
            return
        filename, _ = QFileDialog.getOpenFileName(
            self, "Register GGUF model", str(Path.home()), "GGUF models (*.gguf);;All files (*)"
        )
        if not filename:
            return
        path = Path(filename).expanduser().resolve()
        try:
            shard_paths = discover_shard_set(path)
            primary_path = shard_paths[0]
            metadata = inspect_gguf(primary_path)
            label = metadata.get("name") or primary_path.stem
            model_id = self.db.create_model(label, primary_path, metadata, workspace_id)
            for shard_path in shard_paths[1:]:
                self.db.add_model_asset(model_id, shard_path, "shard", shard_path.stem)
            self.refresh_models()
            self.refresh_config_choices()
            self.refresh_benchmark_choices()
            shard_note = f"\nShards registered: {len(shard_paths)}" if len(shard_paths) > 1 else ""
            QMessageBox.information(
                self, "Model registered",
                f"Registered {label}\nArchitecture: {metadata.get('architecture') or 'Unknown'}{shard_note}"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Model registration failed", str(exc))

    def refresh_models(self) -> None:
        if not hasattr(self, "models_table"):
            return
        workspace_id = self.workspace_combo.currentData()
        rows = self.db.models(workspace_id) if workspace_id else []
        self.models_table.setRowCount(len(rows))
        for r, item in enumerate(rows):
            values = [
                item.get("display_label") or item["label"], item["architecture"],
                item["context_length"] or "Unknown", item.get("asset_count", 1),
                f'{item.get("total_file_size", item["file_size"]) / (1024 ** 3):.2f} GiB',
                item["primary_path"],
            ]
            for c, value in enumerate(values):
                self.models_table.setItem(r, c, cell(value))
            self.models_table.item(r, 0).setData(Qt.ItemDataRole.UserRole, item["id"])

    def refresh_runtimes(self) -> None:
        if not hasattr(self, "runtimes_table"):
            return
        rows = self.db.runtimes()
        self.runtimes_table.setRowCount(len(rows))
        for r, item in enumerate(rows):
            values = [
                item["name"], item["backend"], "Managed" if item["managed"] else "External",
                item["version"][:55], Path(item["server_path"]).name if item["server_path"] else "—",
                Path(item["cli_path"]).name if item["cli_path"] else "—", item["status"],
            ]
            for c, value in enumerate(values):
                self.runtimes_table.setItem(r, c, cell(value))
            self.runtimes_table.item(r, 0).setData(Qt.ItemDataRole.UserRole, item["id"])
        self._refresh_config_runtimes()

    def remove_selected_runtime(self) -> None:
        row = self.runtimes_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select runtime", "Select a runtime row first.")
            return
        runtime_id = self.runtimes_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        runtime = next((item for item in self.db.runtimes() if item["id"] == runtime_id), None)
        if not runtime:
            QMessageBox.warning(self, "Runtime not found", "The selected runtime no longer exists.")
            return
        target_kind = "managed runtime files" if runtime["managed"] else "external runtime registration"
        answer = QMessageBox.question(
            self, "Remove runtime",
            f"Remove this {target_kind}?\n\n"
            + ("Its application-managed files will be deleted." if runtime["managed"]
               else "Only the registration will be removed. External files will not be touched."),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            active = self.db.active_sessions_for_runtime(runtime_id)
            if active:
                raise ValueError(
                    f"Stop {len(active)} session(s) using this runtime before removing it."
                )
            if runtime["managed"]:
                RuntimeBuilder(self.paths).remove(runtime)
            self.db.mark_runtime_removed(runtime_id)
            self.refresh_runtimes()
            self.refresh_dashboard()
            self._log("WARN", "runtime", "Runtime removed", {
                "runtime_id": runtime_id, "managed": bool(runtime["managed"])
            })
        except Exception as exc:
            QMessageBox.warning(self, "Runtime removal failed", str(exc))

    def discover_runtimes(self) -> None:
        found = discover_external()
        if not found:
            QMessageBox.information(self, "No external runtime",
                                    "No llama-server, llama-cli, or llama-bench executable was found on PATH.")
            return
        for item in found:
            try:
                self.db.register_runtime(item)
            except Exception as exc:
                QMessageBox.warning(self, "Runtime registration", str(exc))
        self.refresh_runtimes()
        self._log("INFO", "runtime", f"Discovered {len(found)} external runtime(s)")
        QMessageBox.information(self, "Discovery complete", f"Registered {len(found)} external runtime(s).")

    def register_external_runtime(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select llama.cpp executable", str(Path.home()))
        if not path:
            return
        selected = Path(path).expanduser().resolve()
        if not selected.is_file() or not os.access(selected, os.X_OK):
            QMessageBox.warning(self, "Invalid executable", "Select an executable file.")
            return
        name = selected.name
        server = str(selected) if name == "llama-server" else ""
        cli = str(selected) if name == "llama-cli" else ""
        bench = str(selected) if name == "llama-bench" else ""
        if not any((server, cli, bench)):
            QMessageBox.warning(self, "Unknown tool",
                                "Choose llama-server, llama-cli, or llama-bench so the role is unambiguous.")
            return
        parent = selected.parent
        for tool in ("llama-server", "llama-cli", "llama-bench"):
            candidate = parent / tool
            if candidate.is_file() and os.access(candidate, os.X_OK):
                if tool == "llama-server": server = str(candidate)
                if tool == "llama-cli": cli = str(candidate)
                if tool == "llama-bench": bench = str(candidate)
        from .runtime import tool_version
        self.db.register_runtime({
            "name": f"External: {parent}", "backend": "unknown", "managed": False,
            "root_path": str(parent), "server_path": server, "cli_path": cli, "bench_path": bench,
            "version": tool_version(str(selected)), "source_commit": "", "status": "READY",
            "manifest": {"origin": "manual registration"},
        })
        self.refresh_runtimes()

    def build_runtime(self, backend: str) -> None:
        if self.runtime_worker and self.runtime_worker.isRunning():
            QMessageBox.information(self, "Build in progress", "Wait for the current runtime build to finish.")
            return
        ref = self.runtime_ref.text().strip() or "master"
        jobs = self.runtime_jobs.value()
        self.runtime_log.clear()
        self.runtime_progress.show()
        self.build_cpu_button.setEnabled(False)
        self.build_vulkan_button.setEnabled(False)
        worker = RuntimeWorker(self.paths, backend, ref, jobs)
        worker.log_line.connect(self.runtime_log.appendPlainText)
        worker.completed.connect(self._runtime_build_complete)
        worker.failed.connect(self._runtime_build_failed)
        worker.finished.connect(self._runtime_worker_finished)
        self.runtime_worker = worker
        self._log("INFO", "runtime", f"Started {backend} runtime build for {ref}")
        worker.start()

    def _runtime_build_complete(self, runtime: dict) -> None:
        self.db.register_runtime(runtime)
        self.runtime_log.appendPlainText("Runtime validated and registered.")
        self.refresh_runtimes()
        self._log("INFO", "runtime", f"Runtime ready: {runtime['name']}")
        QMessageBox.information(self, "Runtime ready", f"{runtime['name']} is ready.")

    def _runtime_build_failed(self, message: str) -> None:
        self.runtime_log.appendPlainText("ERROR: " + message)
        self._log("ERROR", "runtime", "Runtime build failed", {"error": message})
        QMessageBox.critical(self, "Runtime build failed", message)

    def _runtime_worker_finished(self) -> None:
        self.runtime_progress.hide()
        self.build_cpu_button.setEnabled(True)
        self.build_vulkan_button.setEnabled(True)
        self.refresh_runtimes()

    def _refresh_config_workspaces(self) -> None:
        if not hasattr(self, "config_workspace"):
            return
        current = self.config_workspace.currentData()
        self.config_workspace.blockSignals(True)
        self.config_workspace.clear()
        for item in self.db.workspaces():
            self.config_workspace.addItem(item["name"], item["id"])
        idx = self.config_workspace.findData(current)
        if idx >= 0:
            self.config_workspace.setCurrentIndex(idx)
        self.config_workspace.blockSignals(False)
        self._refresh_config_models()

    def _refresh_config_models(self) -> None:
        if not hasattr(self, "config_model"):
            return
        current = self.config_model.currentData()
        workspace_id = self.config_workspace.currentData()
        self.config_model.clear()
        for item in (self.db.models(workspace_id) if workspace_id else []):
            self.config_model.addItem(item["label"], item["id"])
        idx = self.config_model.findData(current)
        if idx >= 0:
            self.config_model.setCurrentIndex(idx)
        self.refresh_capabilities()

    def _refresh_config_runtimes(self) -> None:
        if not hasattr(self, "config_runtime"):
            return
        current = self.config_runtime.currentData()
        self.config_runtime.clear()
        for item in self.db.runtimes():
            if item["status"] == "REMOVED":
                continue
            self.config_runtime.addItem(f'{item["name"]} · {item["backend"]}', item["id"])
        idx = self.config_runtime.findData(current)
        if idx >= 0:
            self.config_runtime.setCurrentIndex(idx)
        self.refresh_capabilities()

    def refresh_config_choices(self) -> None:
        self._refresh_config_workspaces()
        self._refresh_config_runtimes()
        self.refresh_saved_profiles()

    def _mode_changed(self, mode: str) -> None:
        server = mode == "server"
        self.config_host.setEnabled(server)
        self.config_port.setEnabled(server)
        self.cli_interactive.setEnabled(not server)
        self.cli_prompt.setEnabled(not server and not self.cli_interactive.isChecked())
        self.refresh_capabilities()

    def _selected_runtime(self) -> dict | None:
        ident = self.config_runtime.currentData()
        return next((r for r in self.db.runtimes() if r["id"] == ident), None)

    def _selected_model(self) -> dict | None:
        ident = self.config_model.currentData()
        return next((m for m in self.db.models() if m["id"] == ident), None)

    def _runtime_selection_changed(self) -> None:
        runtime = self._selected_runtime()
        if runtime and runtime["backend"] == "vulkan" and self.config_gpu_layers.value() == 0:
            self.config_gpu_layers.setValue(99)
        elif runtime and runtime["backend"] == "cpu":
            self.config_gpu_layers.setValue(0)
        self.refresh_capabilities()

    def refresh_capabilities(self) -> None:
        if not hasattr(self, "capability_text"):
            return
        self.parameter_table.setRowCount(0)
        self.dynamic_options = []
        runtime = self._selected_runtime()
        mode = self.config_mode.currentText()
        if not runtime:
            self.capability_text.setPlainText("Register or build a runtime to inspect executable capabilities.")
            return
        executable = runtime["server_path"] if mode == "server" else runtime["cli_path"]
        if not executable:
            self.capability_text.setPlainText(f"No {mode} executable is registered for this runtime.")
            return
        help_text = tool_help(executable)
        self.capability_text.setPlainText(help_text[:30000] or "Could not read executable help output.")
        managed = {
            "-m", "--model", "-c", "--ctx-size", "-t", "--threads",
            "-ngl", "--n-gpu-layers", "--host", "--port", "--temp",
            "--top-p", "--top-k", "-n", "--n-predict",
            "-i", "--interactive", "-p", "--prompt",
        }
        sensitive = {"--api-key", "--hf-token", "--token", "--password", "--secret", "-hft"}
        options = parse_help_options(help_text)
        self.parameter_table.setRowCount(len(options))
        for row, option in enumerate(options):
            self.parameter_table.setItem(row, 0, cell(", ".join(option.aliases)))
            self.parameter_table.setItem(row, 1, cell(option.description))
            if any(alias in managed for alias in option.aliases):
                editor = QLabel("Use the typed controls")
                editor.setObjectName("muted")
                self.parameter_table.setCellWidget(row, 2, editor)
            elif any(alias in sensitive for alias in option.aliases):
                editor = QLabel("Disabled: secure credential storage unavailable")
                editor.setObjectName("muted")
                self.parameter_table.setCellWidget(row, 2, editor)
            elif option.takes_value:
                editor = QLineEdit()
                editor.setPlaceholderText(option.value_hint or "Value")
                self.parameter_table.setCellWidget(row, 2, editor)
                self.dynamic_options.append((option, editor))
            else:
                editor = QCheckBox("Enable")
                self.parameter_table.setCellWidget(row, 2, editor)
                self.dynamic_options.append((option, editor))
        self._filter_parameter_rows(self.parameter_search.text())

    def _filter_parameter_rows(self, query: str) -> None:
        if not hasattr(self, "parameter_table"):
            return
        needle = query.casefold().strip()
        for row in range(self.parameter_table.rowCount()):
            flag = self.parameter_table.item(row, 0)
            description = self.parameter_table.item(row, 1)
            haystack = f"{flag.text() if flag else ''} {description.text() if description else ''}".casefold()
            self.parameter_table.setRowHidden(row, bool(needle) and needle not in haystack)

    @staticmethod
    def _supports(help_text: str, flag: str) -> bool:
        escaped = re.escape(flag)
        return bool(re.search(r"(?<![A-Za-z0-9_-])" + escaped + r"(?![A-Za-z0-9_-])", help_text))

    @staticmethod
    def _flag(help_text: str, candidates: tuple[str, ...]) -> str | None:
        return next((candidate for candidate in candidates if MainWindow._supports(help_text, candidate)), None)

    def _build_command(self, mode: str) -> tuple[list[str], dict, dict]:
        workspace_id = self.config_workspace.currentData()
        model = self._selected_model()
        runtime = self._selected_runtime()
        if not workspace_id:
            raise ValueError("Select a workspace.")
        if not model:
            raise ValueError("Register and select a GGUF model.")
        model_path = Path(model["primary_path"])
        if not model_path.is_file():
            raise ValueError(f"Model file is missing: {model_path}")
        model_assets = self.db.model_assets(model["id"])
        required_missing = [
            asset for asset in model_assets
            if asset["asset_type"] in {"primary", "shard"}
            and not Path(asset["file_path"]).is_file()
        ]
        if required_missing:
            missing_paths = "\\n".join(asset["file_path"] for asset in required_missing)
            raise ValueError(
                "The GGUF shard set is incomplete. Restore these required files before launch:\\n"
                + missing_paths
            )
        if not runtime:
            raise ValueError("Build or register a llama.cpp runtime.")
        executable = runtime["server_path"] if mode == "server" else runtime["cli_path"]
        if not executable or not Path(executable).is_file():
            raise ValueError(f"The selected runtime does not provide a valid {mode} executable.")
        help_text = tool_help(executable)
        args = [executable]
        model_flag = self._flag(help_text, ("-m", "--model"))
        if model_flag:
            args.extend([model_flag, str(model_path)])
        else:
            raise ValueError("The selected executable does not advertise a model path option.")

        if runtime["backend"] == "cpu" and self.config_gpu_layers.value() > 0:
            raise ValueError("GPU layers are not valid for a CPU-only runtime.")
        if mode == "server":
            host = self.config_host.text().strip()
            if not host:
                raise ValueError("Server host cannot be empty.")
            if host != "localhost":
                try:
                    ipaddress.ip_address(host)
                except ValueError as exc:
                    raise ValueError("Server host must be localhost or a valid IP address.") from exc

        config = {
            "workspace_id": workspace_id, "model_id": model["id"], "runtime_id": runtime["id"],
            "mode": mode, "profile_name": self.profile_name.text().strip() or "Default profile",
            "host": self.config_host.text().strip(), "port": self.config_port.value(),
            "context": self.config_context.value(), "threads": self.config_threads.value(),
            "gpu_layers": self.config_gpu_layers.value(), "temperature": self.config_temp.value(),
            "top_p": self.config_top_p.value(), "top_k": self.config_top_k.value(),
            "prediction_limit": self.config_predict.value(),
            "interactive": self.cli_interactive.isChecked(),
            "cli_prompt": self.cli_prompt.text(),
            "extra_arguments": self.extra_arguments.toPlainText(),
            "model_assets": [
                {
                    "asset_type": asset["asset_type"],
                    "label": asset.get("label") or Path(asset["file_path"]).name,
                    "path": asset["file_path"],
                    "file_size": asset["file_size"],
                    "mtime_ns": asset["mtime_ns"],
                }
                for asset in model_assets
            ],
        }
        asset_warnings = []
        for asset in model_assets:
            path = Path(asset["file_path"])
            if not path.is_file():
                asset_warnings.append(
                    f'{asset["asset_type"]}: {asset.get("label") or path.name} is missing: {path}'
                )
                continue
            try:
                stat = path.stat()
            except OSError as exc:
                asset_warnings.append(
                    f'{asset["asset_type"]}: cannot inspect {path}: {exc}'
                )
                continue
            if stat.st_size != asset["file_size"] or stat.st_mtime_ns != asset["mtime_ns"]:
                asset_warnings.append(
                    f'{asset["asset_type"]}: {asset.get("label") or path.name} changed since registration: {path}'
                )
        config["asset_warnings"] = asset_warnings

        def add(candidates: tuple[str, ...], value: object, enabled: bool = True) -> None:
            flag = self._flag(help_text, candidates)
            if enabled and flag and value is not None:
                args.extend([flag, str(value)])

        add(("--ctx-size", "-c"), config["context"], config["context"] > 0)
        add(("--threads", "-t"), config["threads"], config["threads"] > 0)
        add(("--n-gpu-layers", "-ngl"), config["gpu_layers"], config["gpu_layers"] > 0)
        if mode == "server":
            host_flag = self._flag(help_text, ("--host",))
            port_flag = self._flag(help_text, ("--port",))
            if not host_flag or not port_flag:
                raise ValueError("This server executable does not expose both --host and --port.")
            args.extend([host_flag, config["host"], port_flag, str(config["port"])])
            if self._flag(help_text, ("--metrics",)) and "--metrics" not in args:
                args.append("--metrics")
        else:
            if config["interactive"]:
                interactive_flag = self._flag(help_text, ("-i", "--interactive"))
                if not interactive_flag:
                    raise ValueError(
                        "The selected llama-cli executable does not advertise interactive input. "
                        "Disable Interactive PTY session and provide a one-shot prompt instead."
                    )
                args.append(interactive_flag)
            else:
                prompt_flag = self._flag(help_text, ("-p", "--prompt"))
                if not prompt_flag:
                    raise ValueError("The selected llama-cli executable does not advertise a prompt option.")
                if not config["cli_prompt"].strip():
                    raise ValueError("Enter a prompt for one-shot CLI execution.")
                args.extend([prompt_flag, config["cli_prompt"]])
        add(("--temp",), config["temperature"])
        add(("--top-p",), config["top_p"])
        add(("--top-k",), config["top_k"])
        if mode == "cli":
            add(("--n-predict", "-n"), config["prediction_limit"])
        dynamic_parameters = {}
        for option, editor in getattr(self, "dynamic_options", []):
            if isinstance(editor, QLineEdit):
                value = editor.text().strip()
                if value:
                    dynamic_parameters[option.canonical] = value
                    args.extend([option.canonical, value])
            elif isinstance(editor, QCheckBox) and editor.isChecked():
                dynamic_parameters[option.canonical] = True
                args.append(option.canonical)
        config["dynamic_parameters"] = dynamic_parameters
        if config["extra_arguments"].strip():
            extra = shlex.split(config["extra_arguments"], posix=True)
            reserved = {
                "-m", "--model", "--host", "--port", "-c", "--ctx-size",
                "-t", "--threads", "-ngl", "--n-gpu-layers", "--temp",
                "--top-p", "--top-k", "-n", "--n-predict",
                "-i", "--interactive", "-p", "--prompt",
            }
            sensitive = {"--api-key", "--hf-token", "--token", "--password", "--secret", "-hft"}
            if any(token.split("=", 1)[0] in reserved for token in extra):
                raise ValueError("This option is controlled by a typed field; remove the duplicate raw argument.")
            if any(token.split("=", 1)[0] in sensitive for token in extra):
                raise ValueError("Secret-valued raw arguments are blocked because secure credential storage is not implemented yet.")
            args.extend(extra)
        config["effective_command"] = args
        return args, config, {"runtime": runtime, "model": model, "workspace_id": workspace_id}

    def refresh_saved_profiles(self) -> None:
        if not hasattr(self, "saved_profiles"):
            return
        current = self.saved_profiles.currentData()
        self.saved_profiles.clear()
        for profile in self.db.profiles():
            label = f'{profile["name"]} · {profile["mode"]} · r{profile["revision"]}'
            self.saved_profiles.addItem(label, profile["id"])
        index = self.saved_profiles.findData(current)
        if index >= 0:
            self.saved_profiles.setCurrentIndex(index)
        self.refresh_profile_revisions()

    def refresh_profile_revisions(self) -> None:
        if not hasattr(self, "saved_revisions"):
            return
        profile_id = self.saved_profiles.currentData()
        revisions = self.db.profile_revisions(profile_id) if profile_id else []
        self.saved_revisions.blockSignals(True)
        self.saved_revisions.clear()
        for revision in revisions:
            self.saved_revisions.addItem(f'r{revision["revision"]}', revision["revision"])
        if revisions:
            self.saved_revisions.setCurrentIndex(len(revisions) - 1)
        self.saved_revisions.blockSignals(False)

    def load_profile(self) -> None:
        profile_id = self.saved_profiles.currentData()
        profile = next((p for p in self.db.profiles() if p["id"] == profile_id), None)
        if not profile:
            QMessageBox.information(self, "Select profile", "Choose a saved profile first.")
            return
        workspace_index = self.config_workspace.findData(profile["workspace_id"])
        if workspace_index >= 0:
            self.config_workspace.setCurrentIndex(workspace_index)
        model_index = self.config_model.findData(profile["model_id"])
        if model_index >= 0:
            self.config_model.setCurrentIndex(model_index)
        runtime_index = self.config_runtime.findData(profile["runtime_id"])
        if runtime_index >= 0:
            self.config_runtime.setCurrentIndex(runtime_index)
        self.config_mode.setCurrentText(profile["mode"])
        revision_number = self.saved_revisions.currentData()
        revisions = self.db.profile_revisions(profile_id)
        selected_revision = next(
            (item for item in revisions if item["revision"] == revision_number),
            revisions[-1] if revisions else None,
        )
        if selected_revision is None:
            QMessageBox.warning(self, "Missing revision", "The selected profile has no saved revisions.")
            return
        config = selected_revision["config"]
        self.profile_name.setText(profile["name"])
        self.config_host.setText(config.get("host", "127.0.0.1"))
        self.config_port.setValue(int(config.get("port", 9090)))
        self.config_context.setValue(int(config.get("context", 4096)))
        self.config_threads.setValue(int(config.get("threads", 0)))
        self.config_gpu_layers.setValue(int(config.get("gpu_layers", 0)))
        self.config_temp.setValue(float(config.get("temperature", 0.8)))
        self.config_top_p.setValue(float(config.get("top_p", 0.95)))
        self.config_top_k.setValue(int(config.get("top_k", 40)))
        self.config_predict.setValue(int(config.get("prediction_limit", 256)))
        self.cli_interactive.setChecked(bool(config.get("interactive", True)))
        self.cli_prompt.setText(str(config.get("cli_prompt", "")))
        self.extra_arguments.setPlainText(config.get("extra_arguments", ""))
        self.refresh_capabilities()
        dynamic = config.get("dynamic_parameters", {})
        for option, editor in self.dynamic_options:
            if option.canonical not in dynamic:
                continue
            value = dynamic[option.canonical]
            if isinstance(editor, QLineEdit):
                editor.setText(str(value))
            elif isinstance(editor, QCheckBox):
                editor.setChecked(bool(value))
        self._log("INFO", "configuration",
                  f'Loaded profile: {profile["name"]} revision {selected_revision["revision"]}')

    def save_profile(self) -> None:
        try:
            mode = self.config_mode.currentText()
            _, config, refs = self._build_command(mode)
            self.db.save_profile(refs["workspace_id"], refs["model"]["id"], refs["runtime"]["id"],
                                 config["profile_name"], mode, config)
            self.refresh_saved_profiles()
            QMessageBox.information(self, "Saved", "Configuration profile revision saved.")
        except Exception as exc:
            QMessageBox.warning(self, "Cannot save profile", str(exc))

    def preview_command(self) -> None:
        try:
            args, _, _ = self._build_command(self.config_mode.currentText())
            warnings = config.get("asset_warnings") or []
            preview = shlex.join(args)
            if warnings:
                preview = "MODEL ASSET WARNINGS\\n" + "\\n".join(warnings) + "\\n\\n" + preview
            self.session_output.setPlainText(preview)
            self.navigate(4)
        except Exception as exc:
            QMessageBox.warning(self, "Configuration invalid", str(exc))

    def launch_from_config(self) -> None:
        mode = self.config_mode.currentText()
        try:
            args, config, refs = self._build_command(mode)
            if config.get("asset_warnings"):
                answer = QMessageBox.warning(
                    self, "Model asset warnings",
                    "Some registered model assets are missing, unavailable or changed. "
                    "Confirm the model still works before continuing:\\n\\n"
                    + "\\n".join(config["asset_warnings"]),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
            if mode == "server":
                bind_host = "127.0.0.1" if config["host"] == "localhost" else config["host"]
                family = socket.AF_INET6 if ":" in bind_host else socket.AF_INET
                try:
                    with socket.socket(family, socket.SOCK_STREAM) as probe:
                        probe.bind((bind_host, config["port"]))
                except OSError as exc:
                    raise ValueError(
                        f"Port {config['port']} is not available on {config['host']}: {exc}"
                    ) from exc
            if mode == "server" and config["host"] not in {"127.0.0.1", "localhost", "::1"}:
                answer = QMessageBox.warning(
                    self, "Network exposure",
                    "This server will bind beyond loopback. Other devices may be able to connect. Continue?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
            self._start_session(args, config, refs)
            self.navigate(4)
        except Exception as exc:
            QMessageBox.critical(self, "Launch validation failed", str(exc))

    def _start_session(self, command: list[str], config: dict, refs: dict) -> None:
        session_id = self._new_session_id()
        log_path = self.paths.logs / f"session-{session_id}.log"
        mode = config["mode"]
        health_host = "127.0.0.1" if config["host"] == "0.0.0.0" else ("::1" if config["host"] == "::" else config["host"])
        if ":" in health_host and not health_host.startswith("["):
            health_host = f"[{health_host}]"
        health_url = f"http://{health_host}:{config['port']}/health" if mode == "server" else ""
        bridge = SessionBridge(self)
        bridge.output.connect(lambda text, sid=session_id: self._session_output(sid, text))
        bridge.state.connect(lambda status, sid=session_id: self._session_state(sid, status))
        bridge.exited.connect(lambda code, sid=session_id: self._session_exit(sid, code))
        runner = ManagedSession(
            command, log_path, bridge.output.emit, bridge.state.emit, bridge.exited.emit,
            interactive=(mode == "cli" and bool(config.get("interactive", True))),
            health_url=health_url,
        )
        self.db.create_session({
            "id": session_id, "workspace_id": refs["workspace_id"], "model_id": refs["model"]["id"],
            "runtime_id": refs["runtime"]["id"], "mode": mode, "pid": None,
            "host": config.get("host", ""), "port": config.get("port") if mode == "server" else None,
            "command": command, "config": config, "log_path": str(log_path),
        })
        try:
            pid = runner.start()
        except Exception:
            self.db.update_session(session_id, "FAILED")
            raise
        self.db.set_session_pid(session_id, pid)
        self.runners[session_id] = runner
        self.bridges[session_id] = bridge
        self.current_session_id = session_id
        self.db.update_session(session_id, "STARTING")
        self._log("INFO", "execution", f"Started {mode} process {pid}", {"command": command}, session_id)
        self.refresh_sessions()

    @staticmethod
    def _new_session_id() -> str:
        import uuid
        return str(uuid.uuid4())

    def _session_output(self, session_id: str, text: str) -> None:
        if self.current_session_id == session_id:
            cursor = self.session_output.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            cursor.insertText(text)
            self.session_output.setTextCursor(cursor)
            self.session_output.ensureCursorVisible()

    def _session_state(self, session_id: str, status: str) -> None:
        try:
            self.db.update_session(session_id, status)
        except Exception:
            logging.exception("Could not update session state")
        self.refresh_sessions()
        self.refresh_dashboard()

    def _session_exit(self, session_id: str, code: int) -> None:
        status = "STOPPED" if code == 0 else "CRASHED"
        self.db.update_session(session_id, status, code)
        self._log("INFO" if code == 0 else "ERROR", "execution",
                  f"Session exited with code {code}", session_id=session_id)
        self.refresh_sessions()
        self.refresh_dashboard()

    def refresh_sessions(self) -> None:
        if not hasattr(self, "sessions_table"):
            return
        rows = self.db.sessions(200)
        self.sessions_table.setRowCount(len(rows))
        workspaces = {w["id"]: w["name"] for w in self.db.workspaces()}
        models = {m["id"]: m["label"] for m in self.db.models()}
        for r, item in enumerate(rows):
            endpoint = ""
            if item["mode"] == "server" and item["port"]:
                host = item["host"] or "127.0.0.1"
                if host == "0.0.0.0":
                    host = "127.0.0.1"
                elif host == "::":
                    host = "::1"
                if ":" in host and not host.startswith("["):
                    host = f"[{host}]"
                endpoint = f"http://{host}:{item['port']}"
            values = [
                item["mode"], workspaces.get(item["workspace_id"], ""),
                models.get(item["model_id"], ""), item["status"], item["pid"] or "",
                endpoint or "—", item["started_at"], item["id"],
            ]
            for c, value in enumerate(values):
                self.sessions_table.setItem(r, c, cell(value))

    def session_selected(self) -> None:
        row = self.sessions_table.currentRow()
        if row < 0:
            return
        item = self.sessions_table.item(row, 7)
        if item:
            self.current_session_id = item.text()
            record = next((s for s in self.db.sessions(200) if s["id"] == self.current_session_id), None)
            if record and record["mode"] == "server":
                self.refresh_telemetry_history(self.current_session_id)
            if record and record["log_path"] and Path(record["log_path"]).is_file():
                try:
                    self.session_output.setPlainText(Path(record["log_path"]).read_text(
                        encoding="utf-8", errors="replace")[-100000:])
                except OSError:
                    pass

    def _toggle_automatic_monitoring(self, enabled: bool) -> None:
        self.db.set_setting("auto_monitoring_enabled", bool(enabled))
        if enabled:
            self.monitor_timer.start()
        else:
            self.monitor_timer.stop()

    def _monitor_interval_changed(self, value: str) -> None:
        try:
            seconds = int(value)
            if seconds not in {5, 10, 15, 30, 60}:
                raise ValueError("Unsupported telemetry interval.")
            self.monitor_timer.setInterval(seconds * 1000)
            self.db.set_setting("monitor_interval_seconds", seconds)
        except ValueError:
            self.monitor_timer.setInterval(10_000)

    def _poll_active_server_sessions(self) -> None:
        if self.metrics_worker and self.metrics_worker.isRunning():
            return
        active = [
            item for item in self.db.sessions(300)
            if item["mode"] == "server" and item["status"] == "RUNNING" and item["port"]
        ]
        if not active:
            return
        selected = active[self.monitor_index % len(active)]
        self.monitor_index += 1
        self._start_metrics_collection(selected, record_event=False)

    def refresh_selected_metrics(self) -> None:
        if self.metrics_worker and self.metrics_worker.isRunning():
            return
        if not self.current_session_id:
            QMessageBox.information(self, "Select session", "Select a server session first.")
            return
        record = next((s for s in self.db.sessions(300) if s["id"] == self.current_session_id), None)
        if not record or record["mode"] != "server" or not record["port"]:
            QMessageBox.information(self, "No server metrics", "The selected session is not a server session.")
            return
        self._start_metrics_collection(record, record_event=True)

    def _start_metrics_collection(self, record: dict, record_event: bool) -> None:
        session_id = record["id"]
        worker = MetricsWorker(
            record["host"] or "127.0.0.1", int(record["port"]), record.get("pid")
        )
        worker.completed.connect(
            lambda result, sid=session_id, log_event=record_event:
                self._metrics_complete(sid, result, record_event=log_event)
        )
        worker.failed.connect(
            lambda message: self.metrics_output.setPlainText("Metrics error: " + message)
            if self.current_session_id == session_id else None
        )
        self.metrics_worker = worker
        self.metrics_button.setEnabled(False)
        worker.finished.connect(lambda: self.metrics_button.setEnabled(True))
        worker.start()

    def _metrics_complete(self, session_id: str, result: dict,
                          record_event: bool = True) -> None:
        try:
            sample_id = self.db.save_telemetry(session_id, result)
            if record_event:
                self._log("INFO", "monitoring", "Saved server telemetry snapshot",
                          {"sample_id": sample_id, "endpoints": {
                              key: result.get(f"{key}_status")
                              for key in ("health", "metrics", "slots")
                          }}, session_id)
            if self.current_session_id == session_id:
                self.metrics_output.setPlainText(
                    json.dumps(result, indent=2, ensure_ascii=False)[:30000]
                )
                self.refresh_telemetry_history(session_id)
        except Exception as exc:
            if self.current_session_id == session_id:
                self.metrics_output.setPlainText(
                    "Metrics were collected but could not be saved: " + str(exc)
                )
            self._log("ERROR", "monitoring", "Could not persist telemetry",
                      {"error": str(exc)}, session_id)

    def refresh_telemetry_history(self, session_id: str) -> None:
        if not hasattr(self, "telemetry_history_table"):
            return
        rows = self.db.telemetry_history(session_id, 100)
        self.telemetry_history_table.setRowCount(len(rows))
        for index, item in enumerate(rows):
            measurements = item["measurements"]
            process = measurements.get("process") or {}
            values = [
                item["captured_at"],
                measurements.get("health_status", "Unavailable"),
                measurements.get("metrics_status", "Unavailable"),
                measurements.get("slots_status", "Unavailable"),
                process.get("VmRSS", "Unavailable"),
            ]
            for column, value in enumerate(values):
                self.telemetry_history_table.setItem(index, column, cell(value))

    def stop_selected_session(self) -> None:
        row = self.sessions_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select session", "Select a session first.")
            return
        ident = self.sessions_table.item(row, 7).text()
        runner = self.runners.get(ident)
        if not runner:
            QMessageBox.warning(self, "Not attached", "This session is not attached to the current application process.")
            return
        threading.Thread(target=runner.stop, daemon=True).start()

    def stop_all_sessions(self) -> None:
        answer = QMessageBox.question(self, "Stop all sessions",
                                      "Stop all sessions launched by this application?",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        for runner in list(self.runners.values()):
            threading.Thread(target=runner.stop, daemon=True).start()

    def send_cli_input(self) -> None:
        if not self.current_session_id:
            return
        runner = self.runners.get(self.current_session_id)
        if not runner or not runner.interactive:
            QMessageBox.information(self, "No interactive CLI", "Select a running CLI session.")
            return
        text = self.cli_input.text()
        if not text:
            return
        try:
            runner.send_input(text + "\n")
            self.cli_input.clear()
        except Exception as exc:
            QMessageBox.warning(self, "Input failed", str(exc))

    def refresh_benchmark_choices(self) -> None:
        self.refresh_benchmark_history()
        for combo in (getattr(self, "bench_model", None),):
            if combo is None:
                continue
            current = combo.currentData()
            combo.clear()
            for model in self.db.models():
                combo.addItem(model["label"], model["id"])
            idx = combo.findData(current)
            if idx >= 0:
                combo.setCurrentIndex(idx)
        self._refresh_benchmark_runtimes()

    def _refresh_benchmark_runtimes(self) -> None:
        if not hasattr(self, "bench_runtime"):
            return
        current = self.bench_runtime.currentData()
        self.bench_runtime.clear()
        for runtime in self.db.runtimes():
            if runtime["status"] == "REMOVED":
                continue
            self.bench_runtime.addItem(f'{runtime["name"]} · {runtime["backend"]}', runtime["id"])
        idx = self.bench_runtime.findData(current)
        if idx >= 0:
            self.bench_runtime.setCurrentIndex(idx)

    def run_native_benchmark(self) -> None:
        model_id, runtime_id = self.bench_model.currentData(), self.bench_runtime.currentData()
        model = next((m for m in self.db.models() if m["id"] == model_id), None)
        runtime = next((r for r in self.db.runtimes() if r["id"] == runtime_id), None)
        if not model or not runtime or not runtime["bench_path"]:
            QMessageBox.warning(self, "Missing benchmark runtime",
                                "Select a model and a runtime with llama-bench.")
            return
        if self.benchmark_worker and self.benchmark_worker.isRunning():
            return
        workspace = self.workspace_combo.currentData()
        if not workspace:
            QMessageBox.warning(self, "No workspace", "Create a workspace first.")
            return
        output_path = self.paths.logs / f"llama-bench-{datetime.now().strftime('%Y%m%d-%H%M%S')}.log"
        self.bench_output.clear()
        worker = BenchmarkWorker(
            runtime["bench_path"], model["primary_path"], output_path,
            self.bench_repeats.value(), self.bench_prompt.value(), self.bench_generation.value())
        worker.log_line.connect(self.bench_output.appendPlainText)
        worker.completed.connect(lambda result: self._native_benchmark_complete(
            result, workspace, model, runtime, output_path))
        worker.failed.connect(lambda error: QMessageBox.critical(self, "Benchmark failed", error))
        self.benchmark_worker = worker
        worker.start()

    def _native_benchmark_complete(self, result: dict, workspace: str,
                                   model: dict, runtime: dict, output_path: Path) -> None:
        self.db.save_benchmark({
            "workspace_id": workspace, "model_id": model["id"], "runtime_id": runtime["id"],
            "kind": "native", "status": "SUCCEEDED", "started_at": result["started_at"],
            "config": {"command": result["command"]}, "result": {"raw_output": result["raw_output"]},
            "output_path": str(output_path),
        })
        self.bench_output.appendPlainText(f"\nSaved: {output_path}")
        self._log("INFO", "benchmark", "Native benchmark completed")
        self.refresh_benchmark_history()

    def run_http_benchmark(self) -> None:
        parsed = urlparse(self.http_url.text().strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            QMessageBox.warning(self, "Invalid URL", "Enter an http:// or https:// base URL.")
            return
        if self.http_concurrency.value() > self.http_count.value():
            QMessageBox.warning(
                self, "Invalid concurrency",
                "Concurrent requests cannot exceed the total request count."
            )
            return
        if self.http_worker and self.http_worker.isRunning():
            return
        worker = HttpBenchmarkWorker(
            self.http_url.text().strip(), self.http_model_name.text().strip(),
            self.http_prompt.text(), self.http_count.value(), self.http_tokens.value(),
            self.http_concurrency.value(), self.http_streaming.isChecked(),
        )
        worker.completed.connect(self._http_benchmark_complete)
        worker.failed.connect(self._http_benchmark_failed)
        self.http_worker = worker
        worker.start()

    def _http_benchmark_complete(self, result: dict) -> None:
        self.bench_output.appendPlainText(json.dumps(result, indent=2, ensure_ascii=False))
        parsed = urlparse(result.get("endpoint", ""))
        loopback_hosts = {"127.0.0.1", "localhost", "::1"}
        local_bind_hosts = loopback_hosts | {"0.0.0.0", "::"}
        managed_session = next(
            (session for session in self.db.sessions(300)
             if parsed.hostname in loopback_hosts
             and session["mode"] == "server" and session["status"] == "RUNNING"
             and session["host"] in local_bind_hosts
             and session["port"] == parsed.port),
            None,
        )
        workspace_id = self.workspace_combo.currentData()
        model_id = self.bench_model.currentData()
        selected_model_in_workspace = next(
            (model for model in self.db.models(workspace_id)
             if model["id"] == model_id), None
        ) if workspace_id and model_id else None
        kind = (
            "server-http-streaming" if result.get("streaming")
            else "server-http-concurrent" if result.get("concurrency", 1) > 1
            else "server-http-sequential"
        )
        status = "SUCCEEDED" if result.get("failed_requests", 0) == 0 else "PARTIAL"
        if managed_session:
            workspace_id = managed_session["workspace_id"]
            model_id = managed_session["model_id"]
            runtime_id = managed_session["runtime_id"]
            kind = "managed-" + kind
        elif selected_model_in_workspace:
            runtime_id = None
            kind = "external-" + kind
        else:
            runtime_id = None
        if managed_session or selected_model_in_workspace:
            self.db.save_benchmark({
                "workspace_id": workspace_id, "model_id": model_id,
                "runtime_id": runtime_id, "kind": kind, "status": status,
                "started_at": result["started_at"],
                "config": {
                    "endpoint": result["endpoint"],
                    "model": self.http_model_name.text(),
                    "prompt": self.http_prompt.text(),
                    "requests": self.http_count.value(),
                    "max_tokens": self.http_tokens.value(),
                    "concurrency": self.http_concurrency.value(),
                    "streaming": self.http_streaming.isChecked(),
                },
                "result": result,
            })
            self.bench_output.appendPlainText("\nBenchmark results saved to history.")
            self.refresh_benchmark_history()
        else:
            self.bench_output.appendPlainText(
                "\nResults are displayed but not linked to history. Select the corresponding model "
                "in the current workspace to save external-server benchmarks."
            )
        self._log("INFO" if status == "SUCCEEDED" else "WARN",
                  "benchmark", "HTTP benchmark completed", {
                      "successes": result.get("successful_requests"),
                      "failures": result.get("failed_requests"),
                      "concurrency": result.get("concurrency"),
                      "streaming": result.get("streaming"),
                  })

    def _http_benchmark_failed(self, error: str) -> None:
        self._log("ERROR", "benchmark", "HTTP benchmark failed", {"error": error})
        QMessageBox.critical(self, "HTTP benchmark failed", error)

    def refresh_benchmark_history(self) -> None:
        if not hasattr(self, "benchmark_history"):
            return
        rows = self.db.benchmark_runs(100)
        self.benchmark_history.setRowCount(len(rows))
        for index, item in enumerate(rows):
            values = [
                item["started_at"], item["kind"], item["status"],
                item["workspace_name"], item["model_label"], item.get("runtime_name") or "—",
            ]
            for column, value in enumerate(values):
                self.benchmark_history.setItem(index, column, cell(value))

    def refresh_logs(self) -> None:
        if not hasattr(self, "logs_table"):
            return
        rows = self.db.events(500)
        self.logs_table.setRowCount(len(rows))
        for r, item in enumerate(rows):
            for c, value in enumerate((item["timestamp"], item["level"], item["category"], item["message"])):
                self.logs_table.setItem(r, c, cell(value))

    def backup_database(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(
            self, "Back up database", str(self.paths.backups / "local-launcher-backup.sqlite3"),
            "SQLite database (*.sqlite3)",
        )
        if not filename:
            return
        try:
            from pathlib import Path
            self.db.backup(Path(filename))
            QMessageBox.information(self, "Backup complete", f"Database backup saved to:\n{filename}")
        except Exception as exc:
            QMessageBox.critical(self, "Backup failed", str(exc))

    def restore_database(self) -> None:
        active = [
            runner for runner in self.runners.values()
            if runner.process and runner.process.poll() is None
        ]
        if active:
            QMessageBox.warning(
                self, "Cannot restore while sessions are running",
                "Stop application-managed sessions before restoring a database backup.",
            )
            return
        filename, _ = QFileDialog.getOpenFileName(
            self, "Restore database backup", str(self.paths.backups),
            "SQLite database (*.sqlite3 *.db);;All files (*)",
        )
        if not filename:
            return
        answer = QMessageBox.warning(
            self, "Restore database",
            "The selected backup will replace the current database. "
            "A recovery copy of the current database will be created automatically. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            recovery = self.db.restore(Path(filename))
            self.refresh_all()
            self.refresh_config_choices()
            self.refresh_benchmark_choices()
            QMessageBox.information(
                self, "Database restored",
                f"Backup restored successfully.\n\nPrevious database preserved at:\n{recovery}",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Database restore failed", str(exc))

    def show_diagnostics(self) -> None:
        info = {
            "application": "Local Launcher Linux",
            "version": __version__,
            "python": sys.version,
            "platform": sys.platform,
            "kernel": " ".join(os.uname()[:3]) if hasattr(os, "uname") else "",
            "architecture": os.uname().machine if hasattr(os, "uname") else "",
            "database": str(self.paths.database),
            "runtimes": self.db.runtimes(),
            "workspaces": len(self.db.workspaces()),
            "models": len(self.db.models()),
            "vulkan_header": Path("/usr/include/vulkan/vulkan.h").exists(),
            "vulkaninfo": shutil.which("vulkaninfo") or "",
            "cmake": shutil.which("cmake") or "",
            "git": shutil.which("git") or "",
            "ninja": shutil.which("ninja") or "",
        }
        QMessageBox.information(self, "System diagnostics", json.dumps(info, indent=2, ensure_ascii=False)[:12000])

    def closeEvent(self, event) -> None:
        if ((self.runtime_worker and self.runtime_worker.isRunning()) or
            (self.benchmark_worker and self.benchmark_worker.isRunning()) or
            (self.http_worker and self.http_worker.isRunning()) or
            (self.metrics_worker and self.metrics_worker.isRunning())):
            QMessageBox.information(self, "Operation in progress",
                                    "Wait for the active build or benchmark to finish before closing.")
            event.ignore()
            return
        active = [runner for runner in self.runners.values()
                  if runner.process and runner.process.poll() is None]
        if active:
            answer = QMessageBox.question(
                self, "Stop active sessions",
                f"{len(active)} session(s) are still running. Stop them before closing?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if answer == QMessageBox.StandardButton.No:
                event.ignore()
                return
            for runner in active:
                runner.stop(timeout=3)
        self.monitor_timer.stop()
        event.accept()
