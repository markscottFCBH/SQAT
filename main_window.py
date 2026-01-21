"""
Main Window for Audio Quality Analysis Tool
Light-themed PyQt5 interface with tabbed cards and live results.
"""

import csv
import os
import numpy as np
import yaml
from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                            QLabel, QPushButton, QLineEdit, QTextEdit,
                            QComboBox, QGroupBox, QProgressBar, QCheckBox,
                            QApplication, QScrollArea, QFileDialog,
                            QTabWidget, QTableWidget, QTableWidgetItem,
                            QHeaderView, QMessageBox, QFrame, QSizePolicy,
                            QToolButton)
from PyQt5.QtCore import Qt, QThread, QTimer, QSettings, pyqtSignal, QEvent
from PyQt5.QtGui import QColor
from audio_analysis.processor import AudioProcessor
from audio_analysis.rating_engine import load_thresholds, evaluate_metrics, rollup_families
from utils.logger import Logger

class DropArea(QFrame):
    """Drag-and-drop area for file selection."""

    files_dropped = pyqtSignal(list)
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setObjectName("DropArea")
        self.setProperty("dragover", False)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setProperty("dragover", True)
            self.style().unpolish(self)
            self.style().polish(self)
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self.setProperty("dragover", False)
        self.style().unpolish(self)
        self.style().polish(self)
        event.accept()

    def dropEvent(self, event):
        self.setProperty("dragover", False)
        self.style().unpolish(self)
        self.style().polish(self)
        urls = [url.toLocalFile() for url in event.mimeData().urls()]
        self.files_dropped.emit(urls)
        event.acceptProposedAction()

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)

class MainWindow(QMainWindow):
    """Main application window with light theme"""
    
    def __init__(self):
        super().__init__()
        self.audio_processor = None
        self.processing_thread = None
        self.logger = Logger()
        self.settings = QSettings("AudioQA", "AudioQualityAnalyzer")
        self.results_by_file = {}
        self.results_cards = {}
        self.thresholds_path = "quality_thresholds.yml"
        self.thresholds_data = {}
        self.metrics_order = []
        self.metrics_labels = {}
        self.metrics_units = {}
        self.metrics_descriptions = {}
        self.family_groups = []
        self.family_metric_keys = {}
        self.family_checkboxes = {}
        self.metric_checkboxes = {}
        self.family_detail_containers = {}
        self.card_click_map = {}
        self.selected_files = []
        self.supported_extensions = {'.wav', '.mp3', '.flac', '.aac', '.ogg', '.m4a', '.opus'}
        
        self.setWindowTitle("Sound Quality Assessment Tool v1")
        self.setGeometry(50, 50, 1600, 1000)
        self.setMinimumSize(1400, 800)
        
        # Apply light theme
        self.apply_light_theme()
        
        # Setup UI
        self.setup_ui()
        
        # Connect signals
        self.connect_signals()
        
        # Show maximized for better visibility
        self.showMaximized()

        # Defer heavier initialization to keep startup snappy
        QTimer.singleShot(0, self._deferred_init)
        
    def apply_light_theme(self):
        """Apply light theme styling"""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f1f6f5;
                color: #1f2933;
            }
            
            QGroupBox {
                background-color: #ffffff;
                border: 1px solid #c7d9d6;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
                font-weight: bold;
                color: #1f2933;
            }
            
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            
            QLabel {
                color: #1f2933;
                background-color: transparent;
            }

            QLabel#TitleLabel {
                font-size: 26px;
                font-weight: bold;
                color: #0f766e;
                margin-bottom: 10px;
            }

            QLabel#DropSubtitle {
                color: #6b7280;
            }
            
            QLineEdit {
                background-color: #ffffff;
                border: 1px solid #c7d9d6;
                border-radius: 3px;
                padding: 5px;
                color: #1f2933;
            }
            
            QLineEdit:focus {
                border: 1px solid #0f766e;
            }
            
            QPushButton {
                background-color: #e0f2f1;
                border: 1px solid #99d5cf;
                border-radius: 3px;
                padding: 8px 16px;
                color: #1f2933;
                font-weight: bold;
            }
            
            QPushButton:hover {
                background-color: #c7ece8;
            }
            
            QPushButton:pressed {
                background-color: #b2e0db;
            }
            
            QPushButton:disabled {
                background-color: #eff4f4;
                color: #94a3b8;
            }

            QPushButton#SmallButton {
                background-color: #d1e7e5;
                padding: 4px 10px;
                font-size: 12px;
            }
            
            QTextEdit {
                background-color: #ffffff;
                border: 1px solid #c7d9d6;
                border-radius: 3px;
                color: #1f2933;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 10pt;
            }

            QPlainTextEdit {
                background-color: #ffffff;
                border: 1px solid #c7d9d6;
                border-radius: 3px;
                color: #1f2933;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 10pt;
            }

            QFrame#DropArea {
                border: 2px dashed #0f766e;
                border-radius: 10px;
                background-color: #f0fbf9;
            }

            QFrame#DropArea[dragover="true"] {
                border-color: #0d9488;
                background-color: #e6fffb;
            }

            QFrame#FileItem {
                background-color: #ffffff;
                border: 1px solid #d6e4e1;
                border-radius: 5px;
            }

            QFrame#ResultCard {
                background-color: #ffffff;
                border: 1px solid #d6e4e1;
                border-left: 4px solid #0f766e;
                border-radius: 6px;
            }

            QFrame#ResultCard[status="green"] {
                border-left: 4px solid #2e7d32;
            }

            QFrame#ResultCard[status="yellow"] {
                border-left: 4px solid #d97706;
            }

            QFrame#ResultCard[status="red"] {
                border-left: 4px solid #c62828;
            }

            QLabel#ResultTitle {
                font-weight: bold;
            }

            QLabel#ResultSummary {
                color: #4b5563;
            }

            QLabel#ResultDetail {
                color: #6b7280;
            }

            QLabel#StatusBadge {
                padding: 4px 10px;
                border-radius: 4px;
                font-weight: bold;
            }

            QLabel#StatusBadge[status="green"] {
                background-color: #2e7d32;
                color: #ffffff;
            }

            QLabel#StatusBadge[status="yellow"] {
                background-color: #f59e0b;
                color: #1f2933;
            }

            QLabel#StatusBadge[status="red"] {
                background-color: #c62828;
                color: #ffffff;
            }

            QLabel#StatusBadge[status="unknown"] {
                background-color: #94a3b8;
                color: #ffffff;
            }

            QLabel#FamilyBadge {
                padding: 3px 10px;
                border-radius: 4px;
                font-weight: bold;
            }

            QLabel#FamilyBadge[status="green"] {
                background-color: #2e7d32;
                color: #ffffff;
            }

            QLabel#FamilyBadge[status="yellow"] {
                background-color: #f59e0b;
                color: #1f2933;
            }

            QLabel#FamilyBadge[status="red"] {
                background-color: #c62828;
                color: #ffffff;
            }

            QLabel#FamilyBadge[status="unknown"] {
                background-color: #94a3b8;
                color: #ffffff;
            }
            
            QProgressBar {
                border: 1px solid #c7d9d6;
                border-radius: 3px;
                text-align: center;
                background-color: #e5e7eb;
                color: #1f2933;
            }
            
            QProgressBar::chunk {
                background-color: #0f766e;
                border-radius: 2px;
            }
            
            QComboBox {
                background-color: #ffffff;
                border: 1px solid #c7d9d6;
                border-radius: 3px;
                padding: 5px;
                color: #1f2933;
            }
            
            QComboBox::drop-down {
                border: none;
            }
            
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #1f2933;
            }
            
            QSpinBox, QDoubleSpinBox {
                background-color: #ffffff;
                border: 1px solid #c7d9d6;
                border-radius: 3px;
                padding: 5px;
                color: #1f2933;
            }
            
            QCheckBox {
                color: #1f2933;
            }
            
            QCheckBox::indicator {
                width: 13px;
                height: 13px;
            }
            
            QCheckBox::indicator:unchecked {
                background-color: #ffffff;
                border: 1px solid #c7d9d6;
            }
            
            QCheckBox::indicator:checked {
                background-color: #0f766e;
                border: 1px solid #0f766e;
            }
            
            QSplitter::handle {
                background-color: #c7d9d6;
            }

            QTabWidget::pane {
                border: 1px solid #c7d9d6;
                border-radius: 3px;
            }

            QTabBar::tab {
                background-color: #e1eeec;
                color: #1f2933;
                padding: 8px 14px;
                border: 1px solid #c7d9d6;
                border-bottom: none;
            }

            QTabBar::tab:selected {
                background-color: #ffffff;
                border: 1px solid #0f766e;
            }

            QTableWidget {
                background-color: #ffffff;
                color: #1f2933;
                gridline-color: #d9e5e3;
            }

            QHeaderView::section {
                background-color: #e1eeec;
                color: #1f2933;
                padding: 4px;
                border: 1px solid #c7d9d6;
            }
            
            QScrollArea {
                background-color: #f1f6f5;
                border: none;
            }
            
            QScrollBar:vertical {
                background-color: #e1eeec;
                width: 12px;
                border: 1px solid #c7d9d6;
                border-radius: 6px;
            }
            
            QScrollBar::handle:vertical {
                background-color: #b7cbc8;
                border: 1px solid #a9bfbb;
                border-radius: 5px;
                min-height: 20px;
            }
            
            QScrollBar::handle:vertical:hover {
                background-color: #9fb7b2;
            }
            
            QScrollBar::handle:vertical:pressed {
                background-color: #8ea8a2;
            }
            
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                background: #e1eeec;
                height: 12px;
                border: 1px solid #c7d9d6;
                subcontrol-origin: margin;
            }
            
            QScrollBar::add-line:vertical:hover, QScrollBar::sub-line:vertical:hover {
                background: #d3e4e1;
            }
            
            QScrollBar::up-arrow:vertical, QScrollBar::down-arrow:vertical {
                background: #b7cbc8;
                width: 6px;
                height: 6px;
            }
            
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: #f1f6f5;
            }
            
            QScrollBar:horizontal {
                background-color: #e1eeec;
                height: 12px;
                border: 1px solid #c7d9d6;
                border-radius: 6px;
            }
            
            QScrollBar::handle:horizontal {
                background-color: #b7cbc8;
                border: 1px solid #a9bfbb;
                border-radius: 5px;
                min-width: 20px;
            }
            
            QScrollBar::handle:horizontal:hover {
                background-color: #9fb7b2;
            }
            
            QScrollBar::handle:horizontal:pressed {
                background-color: #8ea8a2;
            }
        """)
        
    def setup_ui(self):
        """Setup the main user interface"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(10, 10, 10, 10)

        self.tabs = QTabWidget()
        self.tabs.addTab(self.create_main_tab(), "Main")
        self.tabs.addTab(self.create_detail_tab(), "Detail")
        self.tabs.addTab(self.create_thresholds_tab(), "Thresholds")
        main_layout.addWidget(self.tabs)

    def _deferred_init(self):
        self.load_thresholds_data()
        self.refresh_thresholds_view()
        self.update_file_list()
        self.validate_inputs()
        self.logger.info("UI ready.")

    def _get_last_dir(self):
        return self.settings.value("last_dir", os.path.expanduser("~"))

    def _set_last_dir(self, path):
        if path:
            self.settings.setValue("last_dir", path)
        
    def create_left_panel(self):
        """Create the left control panel"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setSpacing(10)
        
        # File Selection Group
        file_group = QGroupBox("File Selection")
        file_layout = QVBoxLayout(file_group)
        
        # Input folder selection
        self.folder_path = QLineEdit()
        self.folder_path.setPlaceholderText("Select input folder...")
        self.folder_path.setToolTip("Folder containing audio files to analyze (WAV, MP3, FLAC, AAC, OGG, M4A)")
        self.browse_button = QPushButton("Browse")
        self.browse_button.setMaximumWidth(80)
        self.browse_button.setToolTip("Browse for folder containing audio files to analyze")
        input_folder_label = QLabel("Input Folder:")
        input_folder_label.setToolTip("Folder containing audio files to analyze (WAV, MP3, FLAC, AAC, OGG, M4A)")
        folder_layout = QHBoxLayout()
        folder_layout.addWidget(input_folder_label)
        folder_layout.addWidget(self.folder_path)
        folder_layout.addWidget(self.browse_button)
        file_layout.addLayout(folder_layout)
        
        layout.addWidget(file_group)
        
        controls_group = QGroupBox("Controls")
        controls_layout = QVBoxLayout(controls_group)
        
        self.start_button = QPushButton("Start Analysis")
        self.start_button.setEnabled(False)
        self.start_button.setToolTip("Begin batch analysis of all audio files in the selected folder")
        controls_layout.addWidget(self.start_button)
        
        self.stop_button = QPushButton("Stop Analysis")
        self.stop_button.setEnabled(False)
        self.stop_button.setToolTip("Stop the current analysis process")
        controls_layout.addWidget(self.stop_button)
        
        self.clear_log_button = QPushButton("Clear Log")
        self.clear_log_button.setToolTip("Clear the analysis log display")
        controls_layout.addWidget(self.clear_log_button)
        
        self.refresh_button = QPushButton("Refresh State")
        self.refresh_button.setToolTip("Reset UI state if buttons are stuck")
        controls_layout.addWidget(self.refresh_button)
        
        layout.addWidget(controls_group)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # Add stretch to push everything to top
        layout.addStretch()
        
        return panel
        
    def create_main_tab(self):
        """Create main tab with upload-style layout"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        title = QLabel("Sound Quality Assessment Tool v1")
        title.setObjectName("TitleLabel")
        layout.addWidget(title)

        self.drop_area = DropArea()
        self.drop_area.setMinimumHeight(140)
        drop_layout = QVBoxLayout(self.drop_area)
        drop_layout.setContentsMargins(20, 20, 20, 20)
        drop_title = QLabel("Drag & Drop files here")
        drop_subtitle = QLabel("or click to browse")
        drop_subtitle.setObjectName("DropSubtitle")
        drop_layout.addWidget(drop_title, alignment=Qt.AlignCenter)
        drop_layout.addWidget(drop_subtitle, alignment=Qt.AlignCenter)

        button_row = QHBoxLayout()
        self.select_files_button = QPushButton("Select Files")
        self.select_folder_button = QPushButton("Select Folder")
        button_row.addStretch()
        button_row.addWidget(self.select_files_button)
        button_row.addWidget(self.select_folder_button)
        button_row.addStretch()
        drop_layout.addLayout(button_row)

        top_row = QHBoxLayout()
        top_row.addWidget(self.drop_area, 2)
        self.analysis_group = self.create_analysis_options_group()
        top_row.addWidget(self.analysis_group, 1)
        layout.addLayout(top_row)

        file_card = QGroupBox("Selected Files")
        file_card_layout = QVBoxLayout(file_card)
        self.file_list_area = QScrollArea()
        self.file_list_area.setWidgetResizable(True)
        self.file_list_widget = QWidget()
        self.file_list_layout = QVBoxLayout(self.file_list_widget)
        self.file_list_layout.addStretch()
        self.file_list_area.setWidget(self.file_list_widget)
        file_card_layout.addWidget(self.file_list_area)

        file_actions = QHBoxLayout()
        self.start_button = QPushButton("Start Analysis")
        self.start_button.setEnabled(False)
        self.stop_button = QPushButton("Stop Analysis")
        self.stop_button.setEnabled(False)
        self.clear_files_button = QPushButton("Clear")
        file_actions.addWidget(self.start_button)
        file_actions.addWidget(self.stop_button)
        file_actions.addWidget(self.clear_files_button)
        file_actions.addStretch()
        file_card_layout.addLayout(file_actions)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        file_card_layout.addWidget(self.progress_bar)

        layout.addWidget(file_card)

        output_tabs = QTabWidget()

        results_tab = QWidget()
        results_layout = QVBoxLayout(results_tab)
        self.results_area = QScrollArea()
        self.results_area.setWidgetResizable(True)
        self.results_widget = QWidget()
        self.results_layout = QVBoxLayout(self.results_widget)
        self.results_layout.addStretch()
        self.results_area.setWidget(self.results_widget)
        results_layout.addWidget(self.results_area)
        output_tabs.addTab(results_tab, "Results")

        log_tab = QWidget()
        log_layout = QVBoxLayout(log_tab)
        log_header = QHBoxLayout()
        log_header.addWidget(QLabel("Log"))
        log_header.addStretch()
        self.clear_log_button = QPushButton("Clear Log")
        self.clear_log_button.setObjectName("SmallButton")
        log_header.addWidget(self.clear_log_button)
        log_layout.addLayout(log_header)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        log_layout.addWidget(self.log_text)
        output_tabs.addTab(log_tab, "Processing Log")

        layout.addWidget(output_tabs)

        return tab

    def create_detail_tab(self):
        """Create detailed analysis tab"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        selector_layout = QHBoxLayout()
        selector_layout.addWidget(QLabel("File:"))
        self.detail_file_combo = QComboBox()
        selector_layout.addWidget(self.detail_file_combo)
        self.detail_overall_label = QLabel("Overall: -")
        selector_layout.addWidget(self.detail_overall_label)
        self.export_detail_button = QPushButton("Export Report")
        self.export_detail_button.setObjectName("SmallButton")
        self.export_detail_button.setToolTip("Export a CSV report for all analyzed files")
        selector_layout.addWidget(self.export_detail_button)
        selector_layout.addStretch()
        layout.addLayout(selector_layout)

        self.detail_table = QTableWidget()
        self.detail_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.detail_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.detail_table.setWordWrap(True)
        self.detail_table.setAlternatingRowColors(True)
        layout.addWidget(self.detail_table)

        return tab

    def create_analysis_options_group(self):
        group = QGroupBox("Analysis Options")
        group.setMinimumWidth(300)
        layout = QVBoxLayout(group)
        self.analysis_options_container = QWidget()
        self.analysis_options_layout = QVBoxLayout(self.analysis_options_container)
        self.analysis_options_layout.addStretch()
        layout.addWidget(self.analysis_options_container)
        return group

    def create_thresholds_tab(self):
        """Create thresholds editor tab"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        path_layout = QHBoxLayout()
        path_layout.addWidget(QLabel("Thresholds File:"))
        self.thresholds_path_edit = QLineEdit(self.thresholds_path)
        path_layout.addWidget(self.thresholds_path_edit)
        layout.addLayout(path_layout)

        button_layout = QHBoxLayout()
        self.reload_thresholds_button = QPushButton("Reload")
        self.save_thresholds_button = QPushButton("Save")
        self.apply_thresholds_button = QPushButton("Apply To Results")
        button_layout.addWidget(self.reload_thresholds_button)
        button_layout.addWidget(self.save_thresholds_button)
        button_layout.addWidget(self.apply_thresholds_button)
        button_layout.addStretch()
        layout.addLayout(button_layout)

        simple_group = QGroupBox("Metric Thresholds")
        simple_layout = QVBoxLayout(simple_group)
        self.simple_metrics_table = QTableWidget()
        self.simple_metrics_table.setWordWrap(True)
        self.simple_metrics_table.setAlternatingRowColors(True)
        simple_layout.addWidget(self.simple_metrics_table)
        layout.addWidget(simple_group)

        composite_group = QGroupBox("Composite Rules")
        composite_layout = QVBoxLayout(composite_group)
        self.composite_rules_table = QTableWidget()
        self.composite_rules_table.setWordWrap(True)
        self.composite_rules_table.setAlternatingRowColors(True)
        composite_layout.addWidget(self.composite_rules_table)

        composite_buttons = QHBoxLayout()
        self.add_composite_row_button = QPushButton("Add Condition")
        self.remove_composite_row_button = QPushButton("Remove Condition")
        composite_buttons.addWidget(self.add_composite_row_button)
        composite_buttons.addWidget(self.remove_composite_row_button)
        composite_buttons.addStretch()
        composite_layout.addLayout(composite_buttons)
        layout.addWidget(composite_group)

        messages_group = QGroupBox("Metric Messages (Yellow/Red)")
        messages_layout = QVBoxLayout(messages_group)
        self.metric_messages_table = QTableWidget()
        self.metric_messages_table.setWordWrap(True)
        self.metric_messages_table.setAlternatingRowColors(True)
        messages_layout.addWidget(self.metric_messages_table)
        layout.addWidget(messages_group)

        return tab

    def load_thresholds_data(self):
        """Load thresholds metadata for UI rendering"""
        try:
            self.thresholds_data = load_thresholds(self.thresholds_path)
        except Exception as e:
            self.logger.error(f"Failed to load thresholds YAML: {e}")
            self.thresholds_data = {}

        metrics = self.thresholds_data.get("metrics", {}) if isinstance(self.thresholds_data, dict) else {}
        self.metrics_order = list(metrics.keys())
        self.metrics_labels = {key: value.get("label", key) for key, value in metrics.items()}
        self.metrics_units = {key: value.get("unit", "") for key, value in metrics.items()}
        self.metrics_descriptions = {
            key: value.get("description", "") for key, value in metrics.items()
        }
        self._update_family_groups()
        self._build_analysis_options()

    def _update_family_groups(self):
        families_cfg = self.thresholds_data.get("families", {}) if isinstance(self.thresholds_data, dict) else {}
        groups_cfg = families_cfg.get("groups", {}) if isinstance(families_cfg, dict) else {}
        self.family_groups = []
        if isinstance(groups_cfg, dict):
            for family_key, cfg in groups_cfg.items():
                if not isinstance(cfg, dict):
                    continue
                label = cfg.get("label", family_key)
                metrics_list = cfg.get("metrics", []) if isinstance(cfg.get("metrics", []), list) else []
                self.family_groups.append((family_key, label, metrics_list))

    def _build_analysis_options(self):
        if not hasattr(self, "analysis_options_layout"):
            return

        while self.analysis_options_layout.count():
            item = self.analysis_options_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        self.family_metric_keys = {}
        self.family_checkboxes = {}
        self.metric_checkboxes = {}
        self.family_detail_containers = {}

        for family_key, label, metrics in self.family_groups:
            if not metrics:
                continue
            self.family_metric_keys[family_key] = list(metrics)

            header = QWidget()
            header_layout = QHBoxLayout(header)
            header_layout.setContentsMargins(0, 0, 0, 0)

            toggle_button = QToolButton()
            toggle_button.setArrowType(Qt.RightArrow)
            toggle_button.setCheckable(True)
            toggle_button.setChecked(False)
            toggle_button.setAutoRaise(True)

            family_checkbox = QCheckBox(label)
            family_checkbox.setTristate(True)

            header_layout.addWidget(toggle_button)
            header_layout.addWidget(family_checkbox)
            header_layout.addStretch()
            self.analysis_options_layout.addWidget(header)

            metrics_container = QWidget()
            metrics_layout = QVBoxLayout(metrics_container)
            metrics_layout.setContentsMargins(24, 0, 0, 0)
            metrics_container.setVisible(False)

            for metric_key in metrics:
                metric_label = self.metrics_labels.get(metric_key, metric_key)
                description = self.metrics_descriptions.get(metric_key, "")
                checkbox_label = metric_label
                default_checked = metric_key != "reverb_rt60_s"
                if metric_key == "reverb_rt60_s":
                    checkbox_label = f"{metric_label} (slow)"
                metric_checkbox = QCheckBox(checkbox_label)
                metric_checkbox.setChecked(default_checked)
                if description:
                    metric_checkbox.setToolTip(description)
                metric_checkbox.stateChanged.connect(
                    lambda _state, fk=family_key: self._sync_family_checkbox(fk)
                )
                metrics_layout.addWidget(metric_checkbox)
                self.metric_checkboxes[metric_key] = metric_checkbox

            metrics_layout.addStretch()
            self.analysis_options_layout.addWidget(metrics_container)

            toggle_button.toggled.connect(
                lambda checked, container=metrics_container, button=toggle_button: self._toggle_family_details(
                    checked, container, button
                )
            )
            family_checkbox.stateChanged.connect(
                lambda state, fk=family_key: self._family_toggle_changed(fk, state)
            )

            self.family_checkboxes[family_key] = family_checkbox
            self.family_detail_containers[family_key] = metrics_container
            self._sync_family_checkbox(family_key)

        self.analysis_options_layout.addStretch()

    def _toggle_family_details(self, checked, container, button):
        container.setVisible(checked)
        button.setArrowType(Qt.DownArrow if checked else Qt.RightArrow)

    def _family_toggle_changed(self, family_key, state):
        if state == Qt.PartiallyChecked:
            return
        metrics = self.family_metric_keys.get(family_key, [])
        if not metrics:
            return
        checked = state == Qt.Checked
        for metric_key in metrics:
            checkbox = self.metric_checkboxes.get(metric_key)
            if checkbox:
                checkbox.blockSignals(True)
                checkbox.setChecked(checked)
                checkbox.blockSignals(False)
        self._sync_family_checkbox(family_key)

    def _sync_family_checkbox(self, family_key):
        checkbox = self.family_checkboxes.get(family_key)
        metrics = self.family_metric_keys.get(family_key, [])
        if not checkbox or not metrics:
            return
        states = [self.metric_checkboxes[k].isChecked() for k in metrics if k in self.metric_checkboxes]
        if not states:
            return
        if all(states):
            state = Qt.Checked
        elif any(states):
            state = Qt.PartiallyChecked
        else:
            state = Qt.Unchecked
        checkbox.blockSignals(True)
        checkbox.setCheckState(state)
        checkbox.blockSignals(False)

    def _current_enabled_metrics(self):
        if not self.metric_checkboxes:
            return {}
        return {key: checkbox.isChecked() for key, checkbox in self.metric_checkboxes.items()}

    def refresh_thresholds_view(self):
        """Refresh thresholds editor content"""
        self._setup_detail_table()
        self._setup_simple_metrics_table()
        self._setup_composite_rules_table()
        self._setup_messages_table()
        self._populate_thresholds_tables()
        self._populate_messages_table()

    def _setup_detail_table(self):
        self.detail_table.setColumnCount(4)
        self.detail_table.setHorizontalHeaderLabels(["Metric", "Value", "Rating", "Reason"])
        header = self.detail_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)

    def _setup_simple_metrics_table(self):
        headers = [
            "Metric", "Direction", "Unit",
            "Green Max", "Green Min",
            "Yellow Max", "Yellow Min",
            "Red Max", "Red Min"
        ]
        self.simple_metrics_table.setColumnCount(len(headers))
        self.simple_metrics_table.setHorizontalHeaderLabels(headers)
        header = self.simple_metrics_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        for idx in range(3, len(headers)):
            header.setSectionResizeMode(idx, QHeaderView.ResizeToContents)

    def _setup_composite_rules_table(self):
        headers = ["Composite Metric", "Color", "Mode", "Metric", "Op", "Value"]
        self.composite_rules_table.setColumnCount(len(headers))
        self.composite_rules_table.setHorizontalHeaderLabels(headers)
        header = self.composite_rules_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)

    def _setup_messages_table(self):
        headers = ["Metric", "Yellow Message", "Red Message"]
        self.metric_messages_table.setColumnCount(len(headers))
        self.metric_messages_table.setHorizontalHeaderLabels(headers)
        header = self.metric_messages_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)

    def _populate_thresholds_tables(self):
        metrics = self.thresholds_data.get("metrics", {}) if isinstance(self.thresholds_data, dict) else {}
        simple_metrics = [(k, v) for k, v in metrics.items() if v.get("direction") != "composite"]
        composite_metrics = [(k, v) for k, v in metrics.items() if v.get("direction") == "composite"]

        self.simple_metrics_table.setRowCount(len(simple_metrics))
        for row, (key, cfg) in enumerate(simple_metrics):
            label = cfg.get("label", key)
            description = cfg.get("description", "")
            direction = cfg.get("direction", "")
            unit = cfg.get("unit", "")
            self._set_threshold_item(
                self.simple_metrics_table,
                row,
                0,
                label,
                key,
                editable=False,
                tooltip=description or None,
            )
            self._set_threshold_item(self.simple_metrics_table, row, 1, direction, None, editable=False)
            self._set_threshold_item(self.simple_metrics_table, row, 2, unit, None, editable=False)

            green = cfg.get("green", {}) if isinstance(cfg.get("green", {}), dict) else {}
            yellow = self._normalize_range_config(cfg.get("yellow"))
            red = self._normalize_range_config(cfg.get("red"))

            self._set_threshold_item(self.simple_metrics_table, row, 3, self._format_number(green.get("max")))
            self._set_threshold_item(self.simple_metrics_table, row, 4, self._format_number(green.get("min")))
            self._set_threshold_item(self.simple_metrics_table, row, 5, self._format_number(yellow.get("max")))
            self._set_threshold_item(self.simple_metrics_table, row, 6, self._format_number(yellow.get("min")))
            self._set_threshold_item(self.simple_metrics_table, row, 7, self._format_number(red.get("max")))
            self._set_threshold_item(self.simple_metrics_table, row, 8, self._format_number(red.get("min")))

        composite_rows = []
        for key, cfg in composite_metrics:
            logic = cfg.get("logic", [])
            for rule in logic:
                color = rule.get("color", "")
                mode = "any" if "any" in rule else "all"
                conditions = rule.get(mode, [])
                for condition in conditions:
                    composite_rows.append((key, color, mode, condition))

        self.composite_rules_table.setRowCount(len(composite_rows))
        for row, (key, color, mode, condition) in enumerate(composite_rows):
            composite_description = metrics.get(key, {}).get("description", "")
            self._set_threshold_item(
                self.composite_rules_table,
                row,
                0,
                key,
                tooltip=composite_description or None,
            )
            self._set_threshold_item(self.composite_rules_table, row, 1, color)
            self._set_threshold_item(self.composite_rules_table, row, 2, mode)
            metric_key = condition.get("metric", "")
            metric_description = metrics.get(metric_key, {}).get("description", "")
            self._set_threshold_item(
                self.composite_rules_table,
                row,
                3,
                metric_key,
                tooltip=metric_description or None,
            )
            self._set_threshold_item(self.composite_rules_table, row, 4, condition.get("op", ""))
            self._set_threshold_item(self.composite_rules_table, row, 5, self._format_number(condition.get("value")))

    def _populate_messages_table(self):
        metrics = self.thresholds_data.get("metrics", {}) if isinstance(self.thresholds_data, dict) else {}
        metric_items = list(metrics.items())
        self.metric_messages_table.setRowCount(len(metric_items))

        for row, (key, cfg) in enumerate(metric_items):
            label = cfg.get("label", key)
            description = cfg.get("description", "")
            messages = cfg.get("messages", {}) if isinstance(cfg.get("messages", {}), dict) else {}
            yellow_message = self._format_message_cell(messages.get("yellow", ""))
            red_message = self._format_message_cell(messages.get("red", ""))

            self._set_threshold_item(
                self.metric_messages_table,
                row,
                0,
                label,
                key,
                editable=False,
                tooltip=description or None,
            )
            self._set_threshold_item(self.metric_messages_table, row, 1, yellow_message)
            self._set_threshold_item(self.metric_messages_table, row, 2, red_message)

        self.metric_messages_table.resizeRowsToContents()

    def update_thresholds_path(self):
        self.thresholds_path = self.thresholds_path_edit.text().strip()
        self.load_thresholds_data()
        self.refresh_thresholds_view()

    def reload_thresholds(self):
        self.load_thresholds_data()
        self.refresh_thresholds_view()

    def save_thresholds(self):
        thresholds = self.read_thresholds_from_ui()
        try:
            with open(self.thresholds_path, "w", encoding="utf-8") as handle:
                yaml.safe_dump(thresholds, handle, sort_keys=False)
            self.logger.info(f"Saved thresholds to {self.thresholds_path}")
        except Exception as e:
            self.logger.error(f"Failed to save thresholds YAML: {e}")
            QMessageBox.warning(self, "Save Failed", str(e))
            return

        self.thresholds_data = thresholds
        self.load_thresholds_data()
        self.refresh_thresholds_view()

    def apply_thresholds_to_results(self):
        self.thresholds_data = self.read_thresholds_from_ui()
        metrics = self.thresholds_data.get("metrics", {}) if isinstance(self.thresholds_data, dict) else {}
        self.metrics_order = list(metrics.keys())
        self.metrics_labels = {key: value.get("label", key) for key, value in metrics.items()}
        self.metrics_units = {key: value.get("unit", "") for key, value in metrics.items()}
        self.metrics_descriptions = {
            key: value.get("description", "") for key, value in metrics.items()
        }
        self._update_family_groups()
        self._setup_detail_table()

        for result in self.results_by_file.values():
            measurements = result.get("measurements", {})
            if not measurements:
                continue
            enabled_metrics = self._current_enabled_metrics()
            if enabled_metrics:
                measurements = {
                    key: value for key, value in measurements.items()
                    if enabled_metrics.get(key, True)
                }
                result["measurements"] = measurements
            rating_result = evaluate_metrics(self.thresholds_data, measurements)
            result["ratings"] = {key: value.__dict__ for key, value in rating_result.per_metric.items()}
            result["overall_color"] = rating_result.overall_color
            result["overall_reason"] = rating_result.overall_reason
            result["overall_acceptable"] = rating_result.acceptable
            result["overall_pass"] = rating_result.acceptable
            normalized_measurements = result.get("normalized_measurements", {})
            if enabled_metrics and normalized_measurements:
                normalized_measurements = {
                    key: value for key, value in normalized_measurements.items()
                    if enabled_metrics.get(key, True)
                }
                result["normalized_measurements"] = normalized_measurements
            if normalized_measurements:
                normalized_rating = evaluate_metrics(self.thresholds_data, normalized_measurements)
                result["normalized_ratings"] = {
                    key: value.__dict__ for key, value in normalized_rating.per_metric.items()
                }
                result["normalized_overall_color"] = normalized_rating.overall_color
                result["normalized_overall_reason"] = normalized_rating.overall_reason
                result["normalized_overall_acceptable"] = normalized_rating.acceptable
            family_ratings, family_color, family_reason = rollup_families(
                self.thresholds_data, rating_result.per_metric
            )
            if family_ratings:
                overall_cfg = self.thresholds_data.get("overall", {})
                acceptable_colors = set(overall_cfg.get("acceptable_colors", ["green"]))
                result["family_ratings"] = family_ratings
                if family_color and family_reason:
                    result["overall_color"] = family_color
                    result["overall_reason"] = family_reason
                    result["overall_acceptable"] = family_color in acceptable_colors
                    result["overall_pass"] = result["overall_acceptable"]

        self.refresh_results_cards()
        self.update_detail_view()

    def read_thresholds_from_ui(self):
        thresholds = self.thresholds_data.copy() if isinstance(self.thresholds_data, dict) else {}
        thresholds.setdefault("version", 1)
        thresholds.setdefault("overall", {"rollup": "worst_case", "acceptable_colors": ["green", "yellow"]})
        thresholds.setdefault("metrics", {})

        metrics = thresholds.get("metrics", {})

        for row in range(self.simple_metrics_table.rowCount()):
            key_item = self.simple_metrics_table.item(row, 0)
            if not key_item:
                continue
            key = key_item.data(Qt.UserRole)
            if not key:
                continue
            metric_cfg = metrics.get(key, {})
            direction = metric_cfg.get("direction", "")

            green_max = self._parse_number(self.simple_metrics_table.item(row, 3))
            green_min = self._parse_number(self.simple_metrics_table.item(row, 4))
            yellow_max = self._parse_number(self.simple_metrics_table.item(row, 5))
            yellow_min = self._parse_number(self.simple_metrics_table.item(row, 6))
            red_max = self._parse_number(self.simple_metrics_table.item(row, 7))
            red_min = self._parse_number(self.simple_metrics_table.item(row, 8))

            if direction == "range":
                metric_cfg["green"] = self._build_range_dict(green_min, green_max)
                metric_cfg["yellow"] = [self._build_range_dict(yellow_min, yellow_max)]
                metric_cfg["red"] = [self._build_range_dict(red_min, red_max)]
            elif direction == "lower_is_better":
                metric_cfg["green"] = self._build_range_dict(None, green_max)
                metric_cfg["yellow"] = self._build_range_dict(None, yellow_max)
                metric_cfg["red"] = self._build_range_dict(red_min, None)
            elif direction == "higher_is_better":
                metric_cfg["green"] = self._build_range_dict(green_min, None)
                metric_cfg["yellow"] = self._build_range_dict(yellow_min, None)
                metric_cfg["red"] = self._build_range_dict(None, red_max)

            metrics[key] = metric_cfg

        composite_map = {}
        for row in range(self.composite_rules_table.rowCount()):
            key = self._table_text(self.composite_rules_table, row, 0)
            color = self._table_text(self.composite_rules_table, row, 1)
            mode = self._table_text(self.composite_rules_table, row, 2)
            metric_name = self._table_text(self.composite_rules_table, row, 3)
            op = self._table_text(self.composite_rules_table, row, 4)
            value = self._parse_number(self.composite_rules_table.item(row, 5))
            if not key or not color or not mode or not metric_name or not op or value is None:
                continue
            composite_map.setdefault(key, []).append({
                "color": color,
                "mode": mode,
                "condition": {"metric": metric_name, "op": op, "value": value}
            })

        for key, entries in composite_map.items():
            logic = []
            current = None
            for entry in entries:
                color = entry["color"]
                mode = entry["mode"]
                condition = entry["condition"]
                if current is None or current["color"] != color or current["mode"] != mode:
                    current = {"color": color, "mode": mode, "conditions": []}
                    logic.append(current)
                current["conditions"].append(condition)

            rules = []
            for item in logic:
                rule = {"color": item["color"], item["mode"]: item["conditions"]}
                rules.append(rule)
            if key in metrics:
                metrics[key]["logic"] = rules

        if hasattr(self, "metric_messages_table"):
            for row in range(self.metric_messages_table.rowCount()):
                key_item = self.metric_messages_table.item(row, 0)
                if not key_item:
                    continue
                key = key_item.data(Qt.UserRole)
                if not key or key not in metrics:
                    continue
                metric_cfg = metrics.get(key, {})
                messages = metric_cfg.get("messages", {}) if isinstance(metric_cfg.get("messages", {}), dict) else {}
                yellow_message = self._parse_message_cell(
                    self._table_text(self.metric_messages_table, row, 1)
                )
                red_message = self._parse_message_cell(
                    self._table_text(self.metric_messages_table, row, 2)
                )

                if yellow_message:
                    messages["yellow"] = yellow_message
                else:
                    messages.pop("yellow", None)
                if red_message:
                    messages["red"] = red_message
                else:
                    messages.pop("red", None)

                if messages:
                    metric_cfg["messages"] = messages
                else:
                    metric_cfg.pop("messages", None)
                metrics[key] = metric_cfg

        thresholds["metrics"] = metrics
        return thresholds

    def add_composite_condition(self):
        row = self.composite_rules_table.rowCount()
        self.composite_rules_table.insertRow(row)
        default_key = self._first_composite_key()
        self._set_threshold_item(self.composite_rules_table, row, 0, default_key)
        self._set_threshold_item(self.composite_rules_table, row, 1, "yellow")
        self._set_threshold_item(self.composite_rules_table, row, 2, "any")
        self._set_threshold_item(self.composite_rules_table, row, 3, "")
        self._set_threshold_item(self.composite_rules_table, row, 4, ">=")
        self._set_threshold_item(self.composite_rules_table, row, 5, "")

    def remove_composite_condition(self):
        row = self.composite_rules_table.currentRow()
        if row >= 0:
            self.composite_rules_table.removeRow(row)

    def refresh_results_cards(self):
        for result in self.results_by_file.values():
            self.update_result_card(result)

    def update_result_card(self, result):
        filename = result.get("filename", "")
        if not filename:
            return

        if filename not in self.results_cards:
            card = QFrame()
            card.setObjectName("ResultCard")
            card_layout = QVBoxLayout(card)
            header_layout = QHBoxLayout()
            chevron_label = QLabel(">")
            chevron_label.setObjectName("ResultDetail")
            name_label = QLabel(filename)
            name_label.setObjectName("ResultTitle")
            status_label = QLabel("")
            status_label.setObjectName("StatusBadge")
            header_layout.addWidget(chevron_label)
            header_layout.addWidget(name_label)
            header_layout.addStretch()
            header_layout.addWidget(status_label)
            card_layout.addLayout(header_layout)

            family_container = QWidget()
            family_layout = QVBoxLayout(family_container)
            family_layout.setContentsMargins(0, 0, 0, 0)
            family_layout.setSpacing(4)
            family_layout.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            family_message_container = QWidget()
            family_message_layout = QVBoxLayout(family_message_container)
            family_message_layout.setContentsMargins(0, 0, 0, 0)
            family_message_layout.setSpacing(4)
            extras_container = QWidget()
            extras_layout = QVBoxLayout(extras_container)
            extras_layout.setContentsMargins(0, 0, 0, 0)
            extras_layout.setSpacing(4)

            summary_label = QLabel("")
            summary_label.setObjectName("ResultSummary")
            detail_label = QLabel("")
            detail_label.setObjectName("ResultDetail")
            extras_layout.addWidget(summary_label)
            extras_layout.addWidget(detail_label)
            extras_layout.addWidget(family_container)
            extras_layout.addWidget(family_message_container)
            card_layout.addWidget(extras_container)

            button_container = QWidget()
            button_row = QHBoxLayout(button_container)
            button_row.setContentsMargins(0, 0, 0, 0)
            view_button = QPushButton("View Detail")
            view_button.setObjectName("SmallButton")
            view_button.clicked.connect(lambda checked=False, name=filename: self.open_detail_for_file(name))
            button_row.addWidget(view_button)
            button_row.addStretch()
            card_layout.addWidget(button_container)

            insert_index = max(0, self.results_layout.count() - 1)
            self.results_layout.insertWidget(insert_index, card)

            self.results_cards[filename] = {
                "card": card,
                "chevron_label": chevron_label,
                "status_label": status_label,
                "summary_label": summary_label,
                "detail_label": detail_label,
                "family_container": family_container,
                "family_layout": family_layout,
                "family_message_container": family_message_container,
                "family_message_layout": family_message_layout,
                "extras_container": extras_container,
                "button_container": button_container,
                "view_button": view_button,
                "expanded": False
            }

            self._register_card_click_targets(filename, [
                card,
                chevron_label,
                name_label,
                status_label,
                summary_label,
                detail_label,
                family_container,
                family_message_container,
            ])
            self._set_card_expanded(self.results_cards[filename], False)

        card_refs = self.results_cards[filename]
        overall_color = result.get("overall_color") or "unknown"
        overall_reason = result.get("overall_reason", "")
        status_text = overall_color.upper()
        card_refs["status_label"].setText(status_text)
        card_refs["status_label"].setProperty("status", overall_color)
        card_refs["status_label"].style().unpolish(card_refs["status_label"])
        card_refs["status_label"].style().polish(card_refs["status_label"])
        card_refs["card"].setProperty("status", overall_color)
        card_refs["card"].style().unpolish(card_refs["card"])
        card_refs["card"].style().polish(card_refs["card"])

        summary = f"Overall: {status_text}"
        if overall_reason:
            summary = f"{summary} ({overall_reason})"
        card_refs["summary_label"].setText(summary)

        duration = result.get("duration")
        sample_rate = result.get("sample_rate")
        legacy = result.get("legacy_overall_confidence")
        detail_parts = []
        if duration:
            detail_parts.append(f"Duration: {duration:.2f}s")
        if sample_rate:
            detail_parts.append(f"Sample Rate: {sample_rate} Hz")
        if legacy is not None:
            detail_parts.append(f"Legacy: {legacy:.3f}")
        flags = result.get("flags") or []
        if flags:
            detail_parts.append(f"Flags: {', '.join(flags)}")
        card_refs["detail_label"].setText(" | ".join(detail_parts))

        family_container = card_refs.get("family_container")
        family_layout = card_refs.get("family_layout")
        family_message_container = card_refs.get("family_message_container")
        family_message_layout = card_refs.get("family_message_layout")
        family_ratings = result.get("family_ratings") or {}
        ratings = result.get("ratings") or {}
        family_order = []
        if family_container and family_layout is not None:
            self._clear_layout(family_layout)
            if isinstance(family_ratings, dict) and family_ratings:
                used = set()
                if self.family_groups:
                    for family_key, label, _metrics in self.family_groups:
                        if family_key in family_ratings:
                            family_order.append((family_key, label))
                            used.add(family_key)
                for family_key in family_ratings.keys():
                    if family_key not in used:
                        family_order.append((family_key, family_key))

                for family_key, label in family_order:
                    family = family_ratings.get(family_key, {})
                    if not isinstance(family, dict):
                        continue
                    color = family.get("color", "unknown")
                    badge = QLabel(f"{label}: {str(color).upper()}")
                    badge.setObjectName("FamilyBadge")
                    badge.setProperty("status", color)
                    badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
                    badge.style().unpolish(badge)
                    badge.style().polish(badge)
                    family_layout.addWidget(badge)
                family_container.setVisible(True)
            else:
                family_container.setVisible(False)

        if family_message_container and family_message_layout is not None:
            self._clear_layout(family_message_layout)
            added_message = False
            if family_order:
                for family_key, label in family_order:
                    family = family_ratings.get(family_key, {})
                    if not isinstance(family, dict):
                        continue
                    color = family.get("color", "unknown")
                    message = self._family_message_for(family_key, color, family, ratings)
                    if not message:
                        continue
                    message_label = QLabel(f"{label}: {message}")
                    message_label.setObjectName("ResultDetail")
                    message_label.setProperty("status", color)
                    message_label.setWordWrap(True)
                    family_message_layout.addWidget(message_label)
                    added_message = True
            family_message_container.setVisible(added_message)

        if "extras_container" in card_refs:
            self._set_card_expanded(card_refs, card_refs.get("expanded", False))

    def open_detail_for_file(self, filename):
        index = self.detail_file_combo.findText(filename)
        if index >= 0:
            self.detail_file_combo.setCurrentIndex(index)
            self.tabs.setCurrentIndex(1)

    def _register_card_click_targets(self, filename, widgets):
        for widget in widgets:
            if widget is None:
                continue
            self.card_click_map[widget] = filename
            widget.installEventFilter(self)

    def _set_card_expanded(self, card_refs, expanded):
        card_refs["expanded"] = expanded
        extras = card_refs.get("extras_container")
        if extras:
            extras.setVisible(expanded)
        button_container = card_refs.get("button_container")
        if button_container:
            button_container.setVisible(expanded)
        chevron = card_refs.get("chevron_label")
        if chevron:
            chevron.setText("v" if expanded else ">")

    def toggle_result_card(self, filename):
        card_refs = self.results_cards.get(filename)
        if not card_refs:
            return
        self._set_card_expanded(card_refs, not card_refs.get("expanded", False))

    def _set_threshold_item(self, table, row, column, text, key=None, editable=True, tooltip=None):
        item = QTableWidgetItem(text if text is not None else "")
        if key is not None:
            item.setData(Qt.UserRole, key)
        if tooltip:
            item.setToolTip(tooltip)
        if not editable:
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        table.setItem(row, column, item)

    def _format_number(self, value):
        if value is None:
            return ""
        if isinstance(value, (int, float, np.floating)):
            return f"{value:.3f}"
        return str(value)

    def _format_message_cell(self, message):
        if isinstance(message, dict):
            parts = []
            low = message.get("low") or message.get("below")
            high = message.get("high") or message.get("above")
            default = message.get("default") or message.get("message")
            if low:
                parts.append(f"low: {low}")
            if high:
                parts.append(f"high: {high}")
            if not parts and default:
                parts.append(default)
            return "\n".join(parts)
        if message is None:
            return ""
        return str(message)

    def _parse_message_cell(self, text):
        if text is None:
            return ""
        text = text.strip()
        if not text:
            return ""
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        has_prefix = any(
            line.lower().startswith(("low:", "below:", "high:", "above:", "default:"))
            for line in lines
        )
        if not has_prefix:
            return text
        parsed = {}
        for line in lines:
            lower = line.lower()
            if lower.startswith(("low:", "below:")):
                parsed["low"] = line.split(":", 1)[1].strip()
            elif lower.startswith(("high:", "above:")):
                parsed["high"] = line.split(":", 1)[1].strip()
            elif lower.startswith("default:"):
                parsed["default"] = line.split(":", 1)[1].strip()
        return parsed if parsed else text

    def _normalize_range_config(self, cfg):
        if isinstance(cfg, list) and cfg:
            return cfg[0]
        if isinstance(cfg, dict):
            return cfg
        return {}

    def _build_range_dict(self, min_value, max_value):
        result = {}
        if min_value is not None:
            result["min"] = min_value
        if max_value is not None:
            result["max"] = max_value
        return result

    def _parse_number(self, item):
        if not item:
            return None
        text = item.text().strip()
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None

    def _table_text(self, table, row, column):
        item = table.item(row, column)
        return item.text().strip() if item else ""

    def _first_composite_key(self):
        metrics = self.thresholds_data.get("metrics", {}) if isinstance(self.thresholds_data, dict) else {}
        for key, cfg in metrics.items():
            if cfg.get("direction") == "composite":
                return key
        return ""

    def _family_message_for(self, family_key, color, family_rating, ratings):
        if color not in ("yellow", "red"):
            return ""
        primary_key, primary_message = self._primary_metric_message(family_key, ratings)
        if not primary_message:
            primary_message = self._family_message_fallback(family_key, color)
        if not primary_message:
            return ""
        secondary_message = self._secondary_metric_message(family_key, ratings, primary_key)
        if secondary_message:
            return f"{primary_message} Also: {secondary_message}"
        return primary_message

    def _family_message_fallback(self, family_key, color):
        families_cfg = self.thresholds_data.get("families", {}) if isinstance(self.thresholds_data, dict) else {}
        groups_cfg = families_cfg.get("groups", {}) if isinstance(families_cfg, dict) else {}
        cfg = groups_cfg.get(family_key, {}) if isinstance(groups_cfg, dict) else {}
        messages = cfg.get("messages", {}) if isinstance(cfg.get("messages", {}), dict) else {}
        return messages.get(color, "")

    def _primary_metric_message(self, family_key, ratings):
        priorities = self._family_metric_priorities().get(family_key, [])
        if not priorities:
            priorities = self.family_metric_keys.get(family_key, [])
        return self._find_metric_message(ratings, priorities, colors=("red", "yellow"))

    def _secondary_metric_message(self, family_key, ratings, primary_key):
        priorities = self._family_metric_priorities().get(family_key, [])
        if not priorities:
            priorities = self.family_metric_keys.get(family_key, [])
        return self._find_metric_message(
            ratings,
            priorities,
            colors=("red", "yellow"),
            skip_key=primary_key,
        )[1]

    def _find_metric_message(self, ratings, priorities, colors, skip_key=None):
        for color in colors:
            for key in priorities:
                if key == skip_key:
                    continue
                rating = ratings.get(key) if isinstance(ratings, dict) else None
                if not rating or rating.get("color") != color:
                    continue
                message = rating.get("message") or ""
                if message:
                    return key, message
        return None, ""

    def _family_metric_priorities(self):
        return {
            "amplitude": ["clipping_pct", "true_peak_dbfs", "peak_dbfs", "loudness_lufs"],
            "noise": ["hum_ratio", "plosive_event_count", "snr_db", "stationary_noise_db"],
            "reverb": ["reverb_ratio", "reverb_rt60_s"],
            "speech_clarity": [
                "speech_clarity_raw",
                "presence_ratio",
                "spectral_tilt",
                "modulation_depth",
                "speech_band_ratio",
            ],
            "frequency": ["muffled_ratio", "sibilance_ratio", "high_cutoff_hz", "low_cutoff_hz"],
            "mic_drive": ["mic_drive_harshness"],
        }

    def _family_groups_for_ratings(self, ratings):
        groups = []
        used = set()
        if self.family_groups:
            for _family_key, label, metrics in self.family_groups:
                filtered = [metric for metric in metrics if metric in ratings]
                if not filtered:
                    continue
                used.update(filtered)
                groups.append((label, filtered))

        remaining = [metric for metric in self.metrics_order if metric in ratings and metric not in used]
        if remaining:
            groups.append(("Other", remaining))

        if not groups:
            groups.append(("Metrics", [metric for metric in self.metrics_order if metric in ratings]))

        return groups

    def _set_family_header_row(self, row, label):
        header_text = f"{label} Metrics"
        item = QTableWidgetItem(header_text)
        font = item.font()
        font.setBold(True)
        item.setFont(font)
        item.setBackground(QColor(225, 238, 236))
        item.setForeground(QColor(31, 41, 51))
        self.detail_table.setItem(row, 0, item)
        for column in range(1, self.detail_table.columnCount()):
            filler = QTableWidgetItem("")
            filler.setBackground(QColor(225, 238, 236))
            filler.setFlags(filler.flags() & ~Qt.ItemIsSelectable)
            self.detail_table.setItem(row, column, filler)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            filename = self.card_click_map.get(obj)
            if filename:
                self.toggle_result_card(filename)
                return True
        return super().eventFilter(obj, event)

    def update_detail_view(self):
        filename = self.detail_file_combo.currentText()
        if not filename or filename not in self.results_by_file:
            self.detail_overall_label.setText("Overall: -")
            self.detail_table.setRowCount(0)
            return

        result = self.results_by_file[filename]
        overall_color = result.get("overall_color") or "unknown"
        overall_reason = result.get("overall_reason", "")
        legacy_confidence = result.get("legacy_overall_confidence")
        overall_text = f"Overall: {overall_color.upper()}"
        if overall_reason:
            overall_text = f"{overall_text} ({overall_reason})"
        if legacy_confidence is not None:
            overall_text = f"{overall_text} | Legacy: {legacy_confidence:.3f}"
        flags = result.get("flags") or []
        if flags:
            overall_text = f"{overall_text} | Flags: {', '.join(flags)}"
        self.detail_overall_label.setText(overall_text)

        ratings = result.get("ratings", {})
        grouped_metrics = self._family_groups_for_ratings(ratings)
        rows = []
        for label, metrics in grouped_metrics:
            rows.append(("family", label))
            for key in metrics:
                rows.append(("metric", key))

        self.detail_table.setRowCount(len(rows))
        row_index = 0
        for row_type, value in rows:
            if row_type == "family":
                self._set_family_header_row(row_index, value)
                row_index += 1
                continue

            key = value
            label = self.metrics_labels.get(key, key)
            description = self.metrics_descriptions.get(key, "")
            rating = ratings.get(key, {})
            value_num = rating.get("value")
            unit = self.metrics_units.get(key, "")
            value_text = self._format_metric_value(value_num, unit)
            if value_text:
                value_text = f"{value_text} {unit}".strip()
            color = rating.get("color", "")
            reason = rating.get("reason", "")
            display_reason = self._friendly_reason(key, rating)
            if not display_reason:
                display_reason = reason
            self._set_table_item(
                self.detail_table,
                row_index,
                0,
                label,
                tooltip=description or None,
            )
            self._set_table_item(self.detail_table, row_index, 1, value_text)
            self._set_table_item(self.detail_table, row_index, 2, color.upper(), color)
            tooltip = reason if reason and display_reason != reason else None
            self._set_table_item(self.detail_table, row_index, 3, display_reason, tooltip=tooltip)
            row_index += 1

        self.detail_table.resizeRowsToContents()

    def export_detail_report(self):
        if not self.results_by_file:
            QMessageBox.information(self, "Export Report", "No analysis results to export.")
            return

        start_dir = self._get_last_dir()
        default_name = "audio_quality_report.csv"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Report",
            os.path.join(start_dir, default_name),
            "CSV Files (*.csv)",
        )
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path = f"{path}.csv"
        self._set_last_dir(os.path.dirname(path))

        metric_to_family = {}
        if self.family_groups:
            for _family_key, label, metrics in self.family_groups:
                for metric in metrics:
                    metric_to_family[metric] = label

        metric_keys = list(self.metrics_order)
        for result in self.results_by_file.values():
            ratings = result.get("ratings") or {}
            for key in ratings.keys():
                if key not in metric_keys:
                    metric_keys.append(key)

        header = [
            "File",
            "Overall Rating",
            "Overall Reason",
            "Row Type",
            "Family",
            "Metric Key",
            "Metric",
            "Value",
            "Unit",
            "Rating",
            "Message",
            "Reason",
        ]

        rows = []
        for filename in sorted(self.results_by_file.keys()):
            result = self.results_by_file[filename]
            overall_color = (result.get("overall_color") or "").upper()
            overall_reason = result.get("overall_reason", "")
            ratings = result.get("ratings") or {}
            family_ratings = result.get("family_ratings") or {}
            if not ratings:
                rows.append([filename, overall_color, overall_reason, "", "", "", "", "", "", "", "", ""])
                continue

            if isinstance(family_ratings, dict) and family_ratings:
                family_order = []
                used = set()
                if self.family_groups:
                    for family_key, label, _metrics in self.family_groups:
                        if family_key in family_ratings:
                            family_order.append((family_key, label))
                            used.add(family_key)
                for family_key in family_ratings.keys():
                    if family_key not in used:
                        family = family_ratings.get(family_key, {})
                        label = family.get("label", family_key) if isinstance(family, dict) else family_key
                        family_order.append((family_key, label))

                for family_key, fallback_label in family_order:
                    family = family_ratings.get(family_key, {})
                    if not isinstance(family, dict):
                        continue
                    label = family.get("label", fallback_label)
                    color = (family.get("color") or "").upper()
                    score = family.get("score")
                    score_text = f"{score:.2f}" if isinstance(score, (int, float)) else ""
                    counts = family.get("counts", {}) if isinstance(family.get("counts", {}), dict) else {}
                    reason_parts = []
                    if score_text:
                        reason_parts.append(f"score={score_text}")
                    if counts:
                        reason_parts.append(
                            f"counts g/y/r={counts.get('green', 0)}/{counts.get('yellow', 0)}/{counts.get('red', 0)}"
                        )
                    reason = "; ".join(reason_parts)
                    message = self._family_message_for(family_key, family.get("color"), family, ratings)
                    rows.append([
                        filename,
                        overall_color,
                        overall_reason,
                        "family",
                        label,
                        "",
                        "",
                        score_text,
                        "score",
                        color,
                        message,
                        reason,
                    ])

            for key in metric_keys:
                if key not in ratings:
                    continue
                rating = ratings.get(key, {})
                label = self.metrics_labels.get(key, key)
                unit = self.metrics_units.get(key, "")
                value = rating.get("value")
                value_text = self._format_metric_value(value, unit)
                color = (rating.get("color") or "").upper()
                reason = rating.get("reason", "")
                message = rating.get("message", "")
                if not message and rating.get("color") in ("yellow", "red"):
                    message = self._friendly_reason(key, rating)
                rows.append([
                    filename,
                    overall_color,
                    overall_reason,
                    "metric",
                    metric_to_family.get(key, "Other"),
                    key,
                    label,
                    value_text,
                    unit,
                    color,
                    message,
                    reason,
                ])

        try:
            with open(path, "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(header)
                writer.writerows(rows)
            self.logger.info(f"Exported report to {path}")
            QMessageBox.information(self, "Export Report", f"Report saved to:\n{path}")
        except Exception as exc:
            self.logger.error(f"Failed to export report: {exc}")
            QMessageBox.warning(self, "Export Failed", str(exc))

    def _set_table_item(self, table, row, column, text, color_name=None, tooltip=None):
        item = QTableWidgetItem(text)
        if tooltip:
            item.setToolTip(tooltip)
        if color_name:
            color = self._rating_color(color_name)
            if color:
                item.setBackground(color)
                item.setForeground(self._rating_text_color(color_name))
        table.setItem(row, column, item)

    def _rating_color(self, color_name):
        name = (color_name or "").lower()
        if name == "green":
            return QColor(46, 125, 50)
        if name == "yellow":
            return QColor(245, 167, 0)
        if name == "red":
            return QColor(198, 40, 40)
        return None

    def _rating_text_color(self, color_name):
        name = (color_name or "").lower()
        if name == "yellow":
            return QColor(31, 41, 51)
        return QColor(255, 255, 255)

    def _format_metric_value(self, value, unit):
        if value is None:
            return ""
        if unit == "Hz":
            return f"{value:.0f}"
        if unit == "%":
            return f"{value:.2f}"
        if isinstance(value, (int, float, np.floating)):
            return f"{value:.2f}"
        return str(value)

    def _friendly_reason(self, key, rating):
        if not isinstance(rating, dict):
            return ""
        value = rating.get("value")
        reason = rating.get("reason", "")
        message = rating.get("message", "")
        if rating.get("color") in ("yellow", "red") and message:
            return message
        if value is None:
            return reason
        metrics = self.thresholds_data.get("metrics", {}) if isinstance(self.thresholds_data, dict) else {}
        cfg = metrics.get(key, {})
        direction = cfg.get("direction", "")
        unit = self.metrics_units.get(key, "")

        range_text = self._friendly_range_text(cfg, direction, unit)
        if not range_text:
            return reason

        value_text = self._format_metric_value(value, unit)
        if not value_text:
            return reason
        if unit:
            value_text = f"{value_text} {unit}"
        return f"{value_text} - {range_text}"

    def _friendly_range_text(self, cfg, direction, unit):
        if direction == "range":
            green = cfg.get("green", {}) if isinstance(cfg.get("green", {}), dict) else {}
            min_value = green.get("min")
            max_value = green.get("max")
            if min_value is not None and max_value is not None:
                min_text = self._format_metric_value(min_value, unit)
                max_text = self._format_metric_value(max_value, unit)
                if unit:
                    return f"Acceptable range is {min_text} to {max_text} {unit}"
                return f"Acceptable range is {min_text} to {max_text}"
            if min_value is not None:
                min_text = self._format_metric_value(min_value, unit)
                if unit:
                    return f"Acceptable is >= {min_text} {unit}"
                return f"Acceptable is >= {min_text}"
            if max_value is not None:
                max_text = self._format_metric_value(max_value, unit)
                if unit:
                    return f"Acceptable is <= {max_text} {unit}"
                return f"Acceptable is <= {max_text}"
            return ""

        if direction == "higher_is_better":
            green = cfg.get("green", {}) if isinstance(cfg.get("green", {}), dict) else {}
            min_value = green.get("min")
            if min_value is None:
                return ""
            min_text = self._format_metric_value(min_value, unit)
            if unit:
                return f"Acceptable is >= {min_text} {unit}"
            return f"Acceptable is >= {min_text}"

        if direction == "lower_is_better":
            green = cfg.get("green", {}) if isinstance(cfg.get("green", {}), dict) else {}
            max_value = green.get("max")
            if max_value is None:
                return ""
            max_text = self._format_metric_value(max_value, unit)
            if unit:
                return f"Acceptable is <= {max_text} {unit}"
            return f"Acceptable is <= {max_text}"

        return ""

    def handle_file_result(self, result):
        filename = result.get("filename")
        if not filename:
            return
        self.results_by_file[filename] = result
        if self.detail_file_combo.findText(filename) == -1:
            self.detail_file_combo.addItem(filename)
        self.update_result_card(result)
        self.update_detail_view()

    def reset_results_view(self):
        self.results_by_file = {}
        self.results_cards = {}
        self._clear_layout(self.results_layout)
        self.results_layout.addStretch()
        self.detail_file_combo.clear()
        self.update_detail_view()
        
    def connect_signals(self):
        """Connect UI signals to handlers"""
        self.select_files_button.clicked.connect(self.browse_files)
        self.select_folder_button.clicked.connect(self.browse_folder)
        self.clear_files_button.clicked.connect(self.clear_files)
        self.start_button.clicked.connect(self.start_analysis)
        self.stop_button.clicked.connect(self.stop_analysis)
        self.drop_area.files_dropped.connect(self.handle_drop)
        self.drop_area.clicked.connect(self.browse_files)
        self.clear_log_button.clicked.connect(self.clear_log)
        
        # Connect logger to log display
        self.logger.log_signal.connect(self.append_log)

        self.detail_file_combo.currentIndexChanged.connect(self.update_detail_view)
        self.export_detail_button.clicked.connect(self.export_detail_report)
        self.reload_thresholds_button.clicked.connect(self.reload_thresholds)
        self.save_thresholds_button.clicked.connect(self.save_thresholds)
        self.apply_thresholds_button.clicked.connect(self.apply_thresholds_to_results)
        self.thresholds_path_edit.editingFinished.connect(self.update_thresholds_path)
        self.add_composite_row_button.clicked.connect(self.add_composite_condition)
        self.remove_composite_row_button.clicked.connect(self.remove_composite_condition)
        
    def browse_files(self):
        """Browse for audio files"""
        start_dir = self._get_last_dir()
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Audio Files",
            start_dir,
            "Audio Files (*.wav *.mp3 *.flac *.aac *.ogg *.m4a *.opus)"
        )
        if files:
            self._set_last_dir(os.path.dirname(files[0]))
            self.set_selected_files(files, replace=True)

    def browse_folder(self):
        """Browse for input folder"""
        start_dir = self._get_last_dir()
        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Audio Input Folder",
            start_dir
        )
        if folder:
            self._set_last_dir(folder)
            files = self._collect_audio_files_from_folder(folder)
            self.set_selected_files(files, replace=True)

    def handle_drop(self, paths):
        files = []
        for path in paths:
            if os.path.isdir(path):
                files.extend(self._collect_audio_files_from_folder(path))
                self._set_last_dir(path)
            elif self._is_supported_file(path):
                files.append(path)
                self._set_last_dir(os.path.dirname(path))
        if files:
            self.set_selected_files(files, replace=False)

    def clear_files(self):
        self.set_selected_files([], replace=True)
        self.reset_results_view()

    def set_selected_files(self, files, replace=True):
        normalized = [os.path.abspath(path) for path in files if self._is_supported_file(path)]
        if normalized:
            self._set_last_dir(os.path.dirname(normalized[0]))
        if replace:
            self.selected_files = normalized
        else:
            existing = set(self.selected_files)
            for path in normalized:
                if path not in existing:
                    self.selected_files.append(path)
                    existing.add(path)
        self.update_file_list()
        self.validate_inputs()

    def validate_inputs(self):
        """Validate user inputs and enable/disable start button"""
        has_files = len(self.selected_files) > 0
        is_not_processing = not self.is_processing()
        should_enable = has_files and is_not_processing
        self.start_button.setEnabled(should_enable)

        if has_files and not should_enable:
            self.logger.debug(f"Start button disabled - Processing status: {self.is_processing()}")
        elif not has_files:
            self.logger.debug("Start button disabled - No files selected")

    def update_file_list(self):
        self._clear_layout(self.file_list_layout)
        if not self.selected_files:
            placeholder = QLabel("No files selected")
            placeholder.setObjectName("ResultDetail")
            self.file_list_layout.addWidget(placeholder)
            self.file_list_layout.addStretch()
            return
        for path in self.selected_files:
            item = QFrame()
            item.setObjectName("FileItem")
            item_layout = QHBoxLayout(item)
            item_layout.setContentsMargins(10, 5, 10, 5)
            filename = os.path.basename(path)
            size_text = self._format_file_size(path)
            label = QLabel(f"{filename} {size_text}")
            remove_button = QPushButton("Remove")
            remove_button.setObjectName("SmallButton")
            remove_button.clicked.connect(lambda checked=False, p=path: self.remove_selected_file(p))
            item_layout.addWidget(label)
            item_layout.addStretch()
            item_layout.addWidget(remove_button)
            self.file_list_layout.addWidget(item)
        self.file_list_layout.addStretch()

    def remove_selected_file(self, path):
        if path in self.selected_files:
            self.selected_files.remove(path)
            self.update_file_list()
            self.validate_inputs()

    def _format_file_size(self, path):
        try:
            size_mb = os.path.getsize(path) / (1024 * 1024)
            return f"({size_mb:.2f} MB)"
        except OSError:
            return ""

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    def _collect_audio_files_from_folder(self, folder):
        files = []
        for entry in os.listdir(folder):
            path = os.path.join(folder, entry)
            if os.path.isfile(path) and self._is_supported_file(path):
                files.append(path)
        return sorted(files)

    def _is_supported_file(self, path):
        _, ext = os.path.splitext(path)
        return ext.lower() in self.supported_extensions
        
    def is_processing(self):
        """Check if analysis is currently running"""
        thread_running = self.processing_thread and self.processing_thread.isRunning()
        processor_active = self.audio_processor is not None
        return thread_running or processor_active
        
    def start_analysis(self):
        """Start audio analysis process"""
        if self.is_processing():
            return

        if not self.selected_files:
            QMessageBox.warning(self, "No Files Selected", "Please select audio files to analyze.")
            return
            
        self.reset_results_view()

        # Get configuration
        config = self.get_analysis_config()
        
        # Start processing thread
        self.audio_processor = AudioProcessor(config, self.logger)
        self.processing_thread = QThread()
        self.audio_processor.moveToThread(self.processing_thread)
        
        # Connect thread signals
        self.processing_thread.started.connect(self.audio_processor.process_folder)
        self.audio_processor.progress_signal.connect(self.update_progress)
        self.audio_processor.file_result_signal.connect(self.handle_file_result)
        self.audio_processor.finished_signal.connect(self.analysis_finished)
        self.audio_processor.finished_signal.connect(self.processing_thread.quit)
        self.processing_thread.finished.connect(self.thread_finished)
        
        # Update UI state
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        # Start thread
        self.processing_thread.start()
        
        self.logger.info("Starting audio quality analysis...")
        self.logger.info("Please wait while processing files...")
        
    def stop_analysis(self):
        """Stop audio analysis process"""
        self.logger.info("Stopping analysis...")
        
        if self.audio_processor:
            self.audio_processor.stop()
        
        if self.processing_thread and self.processing_thread.isRunning():
            self.processing_thread.quit()
            self.processing_thread.wait(3000)  # Wait up to 3 seconds
            
        # Force cleanup if thread didn't stop gracefully
        if self.processing_thread and self.processing_thread.isRunning():
            self.processing_thread.terminate()
            self.processing_thread.wait()
            
        self.analysis_finished()
        self.logger.info("Analysis stopped by user.")
        
    def analysis_finished(self):
        """Handle analysis completion"""
        # Reset UI state immediately
        self.validate_inputs()
        self.stop_button.setEnabled(False)
        self.progress_bar.setVisible(False)
        self.progress_bar.setValue(0)
        
        # Log completion message with emphasis
        self.logger.info("")
        self.logger.info("=" * 80)
        self.logger.info("ANALYSIS COMPLETE - READY FOR NEXT SESSION")
        self.logger.info("=" * 80)
        self.logger.info("You can now start a new analysis or change settings.")
        
        # Force UI update
        self.start_button.update()
        self.stop_button.update()
        
    def thread_finished(self):
        """Handle thread cleanup when finished"""
        if self.processing_thread:
            self.processing_thread.deleteLater()
            self.processing_thread = None
        self.audio_processor = None
        
        # Ensure UI state is correct after cleanup
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.validate_inputs()
        
    def update_progress(self, value):
        """Update progress bar"""
        self.progress_bar.setValue(value)
        
    def get_analysis_config(self):
        """Get current analysis configuration"""
        input_folder = os.path.dirname(self.selected_files[0]) if self.selected_files else ""
        enabled_metrics = self._current_enabled_metrics()
        amplitude_keys = self.family_metric_keys.get("amplitude", [])
        noise_keys = self.family_metric_keys.get("noise", [])
        clarity_keys = self.family_metric_keys.get("speech_clarity", [])
        frequency_keys = self.family_metric_keys.get("frequency", [])
        mic_drive_keys = self.family_metric_keys.get("mic_drive", [])

        if not self.family_metric_keys:
            amplitude_enabled = True
            noise_enabled = True
            frequency_enabled = True
            speech_enabled = True
            rt60_enabled = False
            reverb_ratio_enabled = True
            reverb_enabled = True
        else:
            amplitude_enabled = any(enabled_metrics.get(key, True) for key in amplitude_keys + mic_drive_keys)
            noise_enabled = any(enabled_metrics.get(key, True) for key in noise_keys)
            frequency_enabled = any(enabled_metrics.get(key, True) for key in frequency_keys)
            speech_enabled = any(enabled_metrics.get(key, True) for key in clarity_keys)

            rt60_enabled = enabled_metrics.get("reverb_rt60_s", False)
            reverb_ratio_enabled = enabled_metrics.get("reverb_ratio", True)
            reverb_enabled = rt60_enabled or reverb_ratio_enabled

        return {
            'input_folder': input_folder,
            'input_files': list(self.selected_files),
            'confidence_threshold': 0.3,
            'thresholds_yaml_path': self.thresholds_path,
            'enabled_metrics': enabled_metrics,
            'normalized_noise_lufs_threshold': -32.0,
            'amplitude': {
                'enabled': amplitude_enabled,
                'min_db': -90,
                'max_db': 0,
                'target_lufs': -23
            },
            'reverb': {
                'enabled': reverb_enabled,
                'rt60_threshold': 1.5,
                'rt60_analysis': rt60_enabled,
                'reverb_ratio_analysis': reverb_ratio_enabled,
                'spectral_clarity_analysis': True,
                'reverb_ratio_downsample_hz': 8000,
                'reverb_ratio_bandpass_low_hz': 200,
                'reverb_ratio_bandpass_high_hz': 4000
            },
            'frequency': {
                'enabled': frequency_enabled,
                'low_cutoff': 20,
                'high_cutoff': 8000
            },
            'noise': {
                'enabled': noise_enabled,
                'snr_threshold': 10,
                'hum_peak_ratio_target': 50.0,
                'hum_persistence_min': 0.4,
                'hum_persistence_ratio_min': 0.5,
                'hum_stability_max_cv': 0.6,
                'plosive_target_sr': 16000,
                'plosive_frame_ms': 20.0,
                'plosive_hop_ms': 10.0,
                'plosive_ratio_min': 5.0,
                'plosive_low_db_min': -33.0,
                'plosive_broad_db_min': -42.0,
                'plosive_low_broad_ratio_min': 0.75,
                'plosive_mid_broad_ratio_max': 0.35,
                'plosive_min_gap_s': 0.08,
                'plosive_max_duration_s': 0.25,
                'plosive_attack_db': 6.0,
                'plosive_db_over_median': 12.0,
                'plosive_median_window_s': 0.6
            },
            'clarity': {
                'enabled': speech_enabled,
                'presence_target_ratio': 0.02,
                'tilt_min_db_per_oct': -20.0,
                'tilt_max_db_per_oct': -3.0,
                'vad_enabled': True,
                'vad_frame_ms': 30.0,
                'vad_hop_ms': 10.0,
                'vad_energy_db': -35.0,
                'vad_zcr_min': 0.02,
                'vad_zcr_max': 0.2,
                'vad_min_ratio': 0.2,
                'vad_min_frames': 5
            },
            'internal_mic': {
                'enabled': True,
                'reverb_ratio_min': 0.4,
                'peak_dbfs_min': 0.1,
                'clipping_pct_min': 0.01,
                'harshness_colors': ['yellow', 'red']
            }
        }
        
    def append_log(self, message):
        """Append message to log"""
        self.log_text.append(message)
        # Auto-scroll to bottom
        cursor = self.log_text.textCursor()
        cursor.movePosition(cursor.End)
        self.log_text.setTextCursor(cursor)
        
    def clear_log(self):
        """Clear the log display"""
        self.log_text.clear()
        self.logger.info("Log cleared.")
        
    def refresh_state(self):
        """Manually refresh UI state"""
        # Force cleanup of any stuck threads/processors
        if self.processing_thread and self.processing_thread.isRunning():
            self.processing_thread.quit()
            self.processing_thread.wait(1000)  # Wait 1 second
            
        if self.processing_thread:
            self.processing_thread.deleteLater()
            self.processing_thread = None
            
        self.audio_processor = None
        
        # Reset UI components
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.progress_bar.setVisible(False)
        self.progress_bar.setValue(0)
        
        # Revalidate inputs
        self.validate_inputs()
        
        self.logger.info("UI state refreshed - ready for analysis.")
        self.reset_results_view()
        
