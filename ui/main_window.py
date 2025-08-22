# ui/main_window.py

"""
Defines the main window and user interface for the AI Image Upscaler application.

This module contains the ESRGAN_GUI class, which is the central QMainWindow that
assembles all UI components, handles user interactions, manages application state,
and orchestrates the background processing threads.
"""

import os
from pathlib import Path
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QListWidget,
    QLabel, QLineEdit, QFileDialog, QComboBox, QProgressBar, QFrame,
    QSlider, QGroupBox, QCheckBox, QAction, QSpinBox, QScrollArea, QListWidgetItem, QMenu
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QPixmap, QFont, QKeySequence, QIcon, QColor
from utils import validate_image_file, get_system_theme, interpolate_color, resource_path, load_stylesheet
from config import AppSettings
from ui.performance_monitor import PerformanceMonitor, PSUTIL_AVAILABLE, GPUTIL_AVAILABLE
from ui.bordered_progress_bar import BorderedTextProgressBar
from core.upscale_worker import UpscaleThread
from ui.comparison_widget import ComparisonSlider
from ui.dialogs import HelpDialog, ShortcutEditorDialog


# =============================================================================
# Custom List Item Widget
# =============================================================================

class FileListItemWidget(QWidget):
    """A custom widget for displaying a file path and a remove button."""
    remove_requested = pyqtSignal(QListWidgetItem)

    def __init__(self, text, list_item, parent=None):
        super().__init__(parent)
        self.list_item = list_item

        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)

        file_name = Path(text).name
        self.label = QLabel(file_name)
        self.label.setToolTip(text)

        # Make the remove button smaller
        self.remove_btn = QPushButton(" ")
        self.remove_btn.setFixedSize(10, 10)
        self.remove_btn.setObjectName("removeButton")
        self.remove_btn.setCursor(Qt.PointingHandCursor)
        self.remove_btn.hide()
        self.remove_btn.clicked.connect(self.emit_remove_request)

        layout.addWidget(self.label, 1)
        layout.addWidget(self.remove_btn)

    def set_validity(self, is_valid):
        """Sets the text color based on file validity."""
        if not is_valid:
            # Apply red color only to invalid items
            self.label.setStyleSheet("color: #dc3545;")
        else:
            # Ensure valid items have no special color (reverts to theme default)
            self.label.setStyleSheet("")

    def emit_remove_request(self):
        self.remove_requested.emit(self.list_item)

    def enterEvent(self, event):
        self.remove_btn.show()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.remove_btn.hide()
        super().leaveEvent(event)


# =============================================================================
# Main Application Window Class
# =============================================================================

class ESRGAN_GUI(QMainWindow):
    """
    The main application window, inheriting from QMainWindow.
    It orchestrates the entire user interface and application logic.
    """

    def __init__(self):
        """Initializes the main window, settings, UI, and event connections."""
        super().__init__()
        self.setWindowTitle("AI Image Upscaler v1")
        self.setWindowIcon(QIcon(resource_path("icon.ico")))
        self.setAcceptDrops(True)  # Enable drag-and-drop functionality.

        # --- Core Components ---
        # Manages persistent application settings (e.g., recent files, window size).
        self.settings = AppSettings()
        # A background thread for monitoring system performance (CPU, GPU, etc.).
        self.performance_monitor = PerformanceMonitor()

        # --- State Variables ---
        # Stores the path of the currently loaded input image.
        self.input_path = ""
        # Detects and stores the current system theme ('light' or 'dark').
        self.current_theme = get_system_theme()
        # A dictionary to hold stats of the current image (dimensions, size).
        self.current_image_stats = {}
        # A dictionary to hold the parameters for the upscaling process.
        self.quality_parameters = {"preset": "balanced", "tile_size": 256, "denoise": 0, "face_enhance": False}

        # State Variables for the preview cycler
        self.completed_images = []
        self.current_preview_index = -1

        # --- Theme Transition Properties ---
        # A QTimer to drive the smooth, animated theme transition.
        self.transition_timer = QTimer(self)
        self.transition_timer.timeout.connect(self.update_full_ui_transition)
        self.transition_steps = 60  # Number of frames for a smooth animation.
        self.current_step = 0
        self.transitioning = False  # Flag to prevent multiple transitions at once.
        self.target_theme = None  # Stores the theme being transitioned to.
        self.transition_template = load_stylesheet("theme_transition.qss.template")

        # --- Window Geometry ---
        # Set a fixed default geometry to prevent crashes from corrupted saved states.
        self.setGeometry(150, 80, 1600, 900)
        self.setMinimumSize(1200, 700)

        # --- Load and Define Shortcuts ---
        self.load_shortcuts()

        # --- Initialization ---
        self.setup_ui()
        self.setup_actions()  # New method to create QAction objects
        self.setup_menu_bar()
        self.setup_status_bar()
        self.setup_keyboard_shortcuts()
        self.apply_theme(self.current_theme)

        # Load settings and connect signals for saving
        self.load_ui_settings()
        self.scale_combo.currentIndexChanged.connect(self.save_ui_settings)
        self.preset_combo.currentIndexChanged.connect(self.save_ui_settings)
        self.tile_spin.valueChanged.connect(self.save_ui_settings)
        self.denoise_slider.valueChanged.connect(self.save_ui_settings)
        self.face_enhance.stateChanged.connect(self.save_ui_settings)

        # --- Start Services ---
        self.performance_monitor.stats_updated.connect(self.update_performance_stats)
        self.performance_monitor.start_monitoring()

    # =========================================================================
    # File Management Methods
    # =========================================================================

    def add_files(self):
        """Opens a file dialog to add multiple image files to the list."""
        start_folder = self.settings.get_last_image_folder()
        files, _ = QFileDialog.getOpenFileNames(
            self, "Add Images", start_folder, "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if files:
            self.settings.set_last_image_folder(str(Path(files[0]).parent))
            existing_items = [self.file_list_widget.item(i).data(Qt.UserRole) for i in
                              range(self.file_list_widget.count())]
            for f in files:
                if f not in existing_items:
                    self._add_item_to_list(f)
            self.update_file_count_label()

    def _add_item_to_list(self, file_path):
        """Creates and adds a custom widget for a file to the list."""
        list_item = QListWidgetItem(self.file_list_widget)
        list_item.setData(Qt.UserRole, file_path)

        item_widget = FileListItemWidget(file_path, list_item)
        item_widget.remove_requested.connect(self.remove_item_from_list)

        # Check the file's validity and set the text color accordingly.
        is_valid = validate_image_file(file_path)
        item_widget.set_validity(is_valid)

        list_item.setSizeHint(item_widget.sizeHint())
        self.file_list_widget.addItem(list_item)
        self.file_list_widget.setItemWidget(list_item, item_widget)

    def remove_item_from_list(self, item):
        """Removes a specific item from the list when its button is clicked."""
        row = self.file_list_widget.row(item)
        self.file_list_widget.takeItem(row)
        self.update_file_count_label()

    def clear_file_list(self):
        """Removes all files from the list."""
        self.file_list_widget.clear()
        self.update_file_count_label()

    def update_file_count_label(self):
        """
        Updates the info label, validates the file list to set a dynamic
        property for the container's border, and updates item text colors.
        """
        count = self.file_list_widget.count()
        self.file_info_label.setText(f"{count} image(s) in queue.")
        self.upscale_btn.setEnabled(count > 0)

        has_invalid_files = False
        if count > 0:
            for i in range(count):
                item = self.file_list_widget.item(i)
                widget = self.file_list_widget.itemWidget(item)
                file_path = item.data(Qt.UserRole)
                is_item_valid = validate_image_file(file_path)

                if widget:
                    # This correctly sets the text color on invalid items only
                    widget.set_validity(is_item_valid)

                if not is_item_valid:
                    has_invalid_files = True

        # Set a dynamic property to control the container's border color
        if count == 0:
            self.file_list_widget.setProperty("validationState", "empty")
        elif has_invalid_files:
            self.file_list_widget.setProperty("validationState", "invalid")
        else:
            self.file_list_widget.setProperty("validationState", "valid")

        # This forces Qt to re-evaluate the stylesheet for the widget
        self.file_list_widget.style().unpolish(self.file_list_widget)
        self.file_list_widget.style().polish(self.file_list_widget)

    # =========================================================================
    # Shortcuts Implementation
    # =========================================================================

    def load_shortcuts(self):
        """Loads shortcuts from settings or sets defaults."""
        saved_shortcuts = self.settings.get_shortcuts()
        if saved_shortcuts:
            self.shortcuts = saved_shortcuts
        else:
            # Default shortcuts dictionary
            self.shortcuts = {
                'open': {'display_name': 'Add Files', 'shortcut': 'Ctrl+O'},
                'start': {'display_name': 'Start/Cancel', 'shortcut': 'Ctrl+S'},
                'toggle_compare': {'display_name': 'Toggle Compare', 'shortcut': 'Space'},
                'prev_image': {'display_name': 'Previous Image', 'shortcut': 'Left'},
                'next_image': {'display_name': 'Next Image', 'shortcut': 'Right'},
                'zoom_in': {'display_name': 'Zoom In', 'shortcut': 'Ctrl+='},
                'zoom_out': {'display_name': 'Zoom Out', 'shortcut': 'Ctrl+-'},
                'fullscreen': {'display_name': 'Toggle Fullscreen', 'shortcut': 'F11'},
                'quit': {'display_name': 'Quit', 'shortcut': 'Ctrl+Q'},
                'help': {'display_name': 'Show Help', 'shortcut': 'F1'}
            }

    def setup_actions(self):
        """Create all QAction objects for the application."""
        self.actions = {
            'open': QAction('Add Files', self),
            'start': QAction('Start/Cancel', self),
            'toggle_compare': QAction('Toggle Compare', self),
            'prev_image': QAction('Previous Image', self),
            'next_image': QAction('Next Image', self),
            'zoom_in': QAction('Zoom In', self),
            'zoom_out': QAction('Zoom Out', self),
            'fullscreen': QAction('Toggle Fullscreen', self),
            'quit': QAction('Quit', self),
            'help': QAction('Help', self),
            'edit_shortcuts': QAction('Change Shortcuts...', self)
        }

        # Connect actions to their functions
        self.actions['open'].triggered.connect(self.add_files)
        self.actions['start'].triggered.connect(self.upscale_btn.click)
        self.actions['toggle_compare'].triggered.connect(self.toggle_comparison)
        self.actions['prev_image'].triggered.connect(self.show_previous_preview)
        self.actions['next_image'].triggered.connect(self.show_next_preview)
        self.actions['zoom_in'].triggered.connect(self.zoom_in)
        self.actions['zoom_out'].triggered.connect(self.zoom_out)
        self.actions['fullscreen'].triggered.connect(self.toggle_fullscreen)
        self.actions['quit'].triggered.connect(self.close)
        self.actions['help'].triggered.connect(self.show_help_dialog)
        self.actions['edit_shortcuts'].triggered.connect(self.show_shortcut_editor)

    def show_help_dialog(self):
        """Creates and shows the Help dialog."""
        dialog = HelpDialog(self.shortcuts, self.current_theme, self)
        dialog.exec_()

    def show_shortcut_editor(self):
        """Creates, shows, and connects the Shortcut Editor dialog."""
        dialog = ShortcutEditorDialog(self.shortcuts, self.current_theme, self)
        # Connect the dialog's custom signal to our update method
        dialog.shortcuts_updated.connect(self.update_shortcuts)
        dialog.exec_()

    def update_shortcuts(self, new_shortcuts):
        """Receives new shortcuts, saves them, and reapplies them."""
        self.shortcuts = new_shortcuts
        self.settings.set_shortcuts(self.shortcuts)
        self.setup_keyboard_shortcuts()  # Re-apply the shortcuts to the actions

    # =========================================================================
    # Drag and Drop Implementation
    # =========================================================================

    def dragEnterEvent(self, event):
        """Handles the event when a dragged item enters the window."""
        # Accept the event if it contains file URLs.
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        """Handles the event when a dragged item is moved over the window."""
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        """Handles dropped files by adding them to the file list as custom widgets."""
        files = [u.toLocalFile() for u in event.mimeData().urls()]
        valid_files = [f for f in files if validate_image_file(f)[0]]

        if valid_files:
            existing_items = [self.file_list_widget.item(i).data(Qt.UserRole) for i in
                              range(self.file_list_widget.count())]
            for f in valid_files:
                if f not in existing_items:
                    self._add_item_to_list(f)
            self.update_file_count_label()

    # =========================================================================
    # UI Setup and Initialization
    # =========================================================================

    def setup_ui(self):
        """Constructs and arranges all widgets in the main window."""
        # --- Main Layout ---
        # The central widget holds the main layout of the application.
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        # A horizontal layout divides the window into a left sidebar and a right panel.
        main_layout = QHBoxLayout(self.central_widget)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(20)

        # --- Floating Theme Toggle Button ---
        # This button is parented to the main window to float above other widgets.
        self.theme_button = QPushButton()
        self.theme_button.clicked.connect(self.toggle_theme)
        self.theme_button.setFixedSize(40, 40)
        self.theme_button.setObjectName("themeButton")  # For styling with QSS.
        self.update_theme_button()
        self.theme_button.setParent(self)
        self.theme_button.move(15, 35)  # Positioned at the top-left.

        # --- Left Sidebar (Controls) ---
        # A scroll area ensures all controls are accessible even on smaller screens.
        self.left_scroll_area = QScrollArea()
        self.left_scroll_area.setWidgetResizable(True)
        self.left_scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.left_scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.left_scroll_area.setMinimumWidth(380)
        self.left_scroll_area.setMaximumWidth(480)
        self.left_scroll_area.setObjectName("leftScrollArea")

        # A container widget for all the controls inside the scroll area.
        left_content_widget = QWidget()
        left_content_widget.setObjectName("leftContentWidget")
        left_layout = QVBoxLayout(left_content_widget)
        left_layout.setContentsMargins(16, 16, 16, 16)
        left_layout.setSpacing(12)

        # Application Title Label.
        title = QLabel("AI Image Upscaler v1")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setObjectName("titleLabel")
        title.setContentsMargins(0, 0, 0, 4)
        left_layout.addWidget(title)

        # --- Input Section ---
        # A group box to visually contain all input-related controls.
        self.file_group = QGroupBox("▣  Input Queue")
        self.file_group.setObjectName("groupBox")
        file_layout = QVBoxLayout(self.file_group)

        # A list widget to display the files queued for batch processing.
        self.file_list_widget = QListWidget()
        self.file_list_widget.setObjectName("fileListWidget")
        self.file_list_widget.setSelectionMode(QListWidget.ExtendedSelection)
        self.file_list_widget.setObjectName("inputField")  # Reuse style
        file_layout.addWidget(self.file_list_widget)

        # A label to display information about the file queue (e.g., item count).
        self.file_info_label = QLabel("Add files to the queue.")
        self.file_info_label.setObjectName("infoLabel")
        file_layout.addWidget(self.file_info_label)

        # A layout for the primary buttons to manage the file list.
        button_layout = QHBoxLayout()
        self.add_files_btn = QPushButton("▣  Add Files...")
        self.add_files_btn.clicked.connect(self.add_files)

        self.clear_list_btn = QPushButton("○  Clear All")
        self.clear_list_btn.clicked.connect(self.clear_file_list)

        for btn in [self.add_files_btn, self.clear_list_btn]:
            btn.setObjectName("primaryButton")
            btn.setMinimumHeight(32)
            btn.setFont(QFont("Segoe UI", 9, QFont.Bold))
            button_layout.addWidget(btn)

        file_layout.addLayout(button_layout)
        left_layout.addWidget(self.file_group)

        # --- Output Section ---
        self.output_group = QGroupBox("▤  Output Settings")
        self.output_group.setObjectName("groupBox")
        output_layout = QVBoxLayout()
        output_layout.setSpacing(6)
        output_layout.setContentsMargins(10, 10, 10, 10)

        # A horizontal layout for the output folder field and its browse button.
        output_folder_layout = QHBoxLayout()
        output_folder_layout.setSpacing(4)

        self.output_folder_field = QLineEdit(self.settings.get_output_folder())
        self.output_folder_field.setObjectName("inputField")
        self.output_folder_field.setReadOnly(True)
        self.output_folder_field.setFont(QFont("Segoe UI", 8))
        self.output_folder_field.setMinimumHeight(30)

        self.output_browse_btn = QPushButton("Browse...")
        self.output_browse_btn.clicked.connect(self.browse_output_folder)
        self.output_browse_btn.setObjectName("primaryButton")
        self.output_browse_btn.setFixedWidth(85)
        self.output_browse_btn.setMinimumHeight(38)
        self.output_browse_btn.setFont(QFont("Segoe UI", 9, QFont.Bold))

        # Use stretch factors to make the line edit expand and the button stay fixed.
        output_folder_layout.addWidget(self.output_folder_field, 3)
        output_folder_layout.addWidget(self.output_browse_btn, 0)
        output_layout.addLayout(output_folder_layout)

        # A label for the upscale factor dropdown.
        scale_label = QLabel("◊  Upscale Factor")
        scale_label.setObjectName("sectionLabel")
        scale_label.setFont(QFont("Segoe UI", 9, QFont.Bold))
        scale_label.setAlignment(Qt.AlignLeft)
        scale_label.setContentsMargins(0, 4, 0, 2)
        output_layout.addWidget(scale_label)

        # A combo box for selecting the upscaling scale (2x or 4x).
        self.scale_combo = QComboBox()
        self.scale_combo.addItem("◊ Standard (2x)", "2")
        self.scale_combo.addItem("◇ Enhanced (4x)", "4")
        self.scale_combo.addItem("◆ Maximum (8x)", "8")
        self.scale_combo.setObjectName("comboBox")
        self.scale_combo.setMinimumHeight(32)
        self.scale_combo.setFont(QFont("Segoe UI", 8))
        output_layout.addWidget(self.scale_combo)

        self.output_group.setLayout(output_layout)
        left_layout.addWidget(self.output_group)

        # --- Quality Section ---
        self.quality_group = QGroupBox("✱  Quality Performance")
        self.quality_group.setObjectName("groupBox")
        quality_layout = QVBoxLayout()
        quality_layout.setSpacing(6)
        quality_layout.setContentsMargins(10, 10, 10, 10)

        # A label for the quality preset dropdown.
        preset_label = QLabel("◎  Quality Preset")
        preset_label.setFont(QFont("Segoe UI", 9, QFont.Bold))
        preset_label.setObjectName("sectionLabel")
        preset_label.setContentsMargins(0, 0, 0, 2)
        quality_layout.addWidget(preset_label)

        # A combo box for selecting quality presets (Fast, Balanced, High Quality).
        self.preset_combo = QComboBox()
        self.preset_combo.addItem("◊ Fast (512px)", "fast")
        self.preset_combo.addItem("◇ Balanced (256px)", "balanced")
        self.preset_combo.addItem("◆ High Quality (128px)", "high")
        self.preset_combo.currentTextChanged.connect(self.preset_changed)
        self.preset_combo.setObjectName("comboBox")
        self.preset_combo.setMinimumHeight(34)
        self.preset_combo.setFont(QFont("Segoe UI", 8))
        quality_layout.addWidget(self.preset_combo)

        # A label for the tile size spin box.
        tile_label = QLabel("◈  Tile Size (px)")
        tile_label.setFont(QFont("Segoe UI", 9, QFont.Bold))
        tile_label.setObjectName("sectionLabel")
        tile_label.setContentsMargins(0, 4, 0, 2)
        quality_layout.addWidget(tile_label)

        # A spin box for adjusting the tile size (an advanced setting).
        self.tile_spin = QSpinBox()
        self.tile_spin.setRange(64, 1024)
        self.tile_spin.setValue(256)
        self.tile_spin.setSuffix(" px")
        self.tile_spin.setMinimumHeight(34)
        self.tile_spin.setFont(QFont("Segoe UI", 8))
        self.tile_spin.setObjectName("spinBox")
        quality_layout.addWidget(self.tile_spin)

        # A label for the denoise level slider.
        denoise_label = QLabel("◉  Denoise Level")
        denoise_label.setFont(QFont("Segoe UI", 9, QFont.Bold))
        denoise_label.setObjectName("sectionLabel")
        denoise_label.setContentsMargins(0, 4, 0, 2)
        quality_layout.addWidget(denoise_label)

        # A horizontal layout for the denoise slider and its value label.
        denoise_layout = QHBoxLayout()
        denoise_layout.setSpacing(6)
        self.denoise_slider = QSlider(Qt.Horizontal)
        self.denoise_slider.setRange(-1, 10)
        self.denoise_slider.setValue(0)
        self.denoise_slider.setMinimumHeight(20)
        self.denoise_slider.setObjectName("slider")
        self.denoise_value_label = QLabel("0")
        self.denoise_value_label.setFont(QFont("Segoe UI", 8, QFont.Bold))
        self.denoise_value_label.setObjectName("valueLabel")
        self.denoise_value_label.setMinimumWidth(25)
        self.denoise_value_label.setAlignment(Qt.AlignCenter)
        self.denoise_slider.valueChanged.connect(lambda v: self.denoise_value_label.setText(str(v)))
        denoise_layout.addWidget(self.denoise_slider)
        denoise_layout.addWidget(self.denoise_value_label)
        quality_layout.addLayout(denoise_layout)

        # A checkbox to enable/disable face enhancement.
        self.face_enhance = QCheckBox("◈ Face Enhancement")
        self.face_enhance.setFont(QFont("Segoe UI", 8))
        self.face_enhance.setObjectName("checkBox")
        self.face_enhance.setMinimumHeight(25)
        quality_layout.addWidget(self.face_enhance)

        self.quality_group.setLayout(quality_layout)
        left_layout.addWidget(self.quality_group)

        # --- Progress Section ---
        progress_group = QGroupBox("▦  Progress")
        progress_group.setObjectName("groupBox")
        progress_layout = QVBoxLayout()
        progress_layout.setSpacing(6)
        progress_layout.setContentsMargins(10, 10, 10, 10)

        # The main progress bar for the upscaling process.
        self.progress_bar = BorderedTextProgressBar()
        self.progress_bar.setObjectName("progressBar")
        self.progress_bar.setMinimumHeight(25)
        self.progress_bar.setFont(QFont("Segoe UI", 8, QFont.Bold))
        progress_layout.addWidget(self.progress_bar)

        # A label to show detailed status updates from the worker thread.
        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("statusLabel")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setMinimumHeight(25)
        self.status_label.setFont(QFont("Segoe UI", 8))
        progress_layout.addWidget(self.status_label)

        progress_group.setLayout(progress_layout)
        left_layout.addWidget(progress_group)

        # --- Main Action Button ---
        self.upscale_btn = QPushButton("◉  Start Upscaling")
        self.upscale_btn.clicked.connect(self.start_upscale)
        self.upscale_btn.setObjectName("mainActionButton")
        self.upscale_btn.setMinimumHeight(38)
        self.upscale_btn.setFont(QFont("Segoe UI", 10, QFont.Bold))
        left_layout.addWidget(self.upscale_btn)

        # --- Performance Monitor Section (Conditional) ---
        # This section is only created if the necessary monitoring libraries are installed.
        if PSUTIL_AVAILABLE or GPUTIL_AVAILABLE:
            self.perf_group = QGroupBox("▧  Performance Monitor")
            self.perf_group.setObjectName("groupBox")
            self.perf_group.setMaximumHeight(160)
            perf_layout = QVBoxLayout()
            perf_layout.setSpacing(4)
            perf_layout.setContentsMargins(10, 10, 10, 10)

            # A list to define the items in the performance monitor for easy creation.
            perf_items = [
                ("CPU:", "cpu_progress", "cpu_text_label"),
                ("Memory:", "memory_progress", "memory_text_label"),
                ("GPU Mem:", "gpu_mem_progress", "gpu_mem_text_label"),
                ("GPU:", "gpu_util_progress", "gpu_util_text_label")
            ]

            # Loop through the items to create a row for each performance metric.
            for label_text, progress_attr, text_attr in perf_items:
                row_layout = QHBoxLayout()
                row_layout.setSpacing(4)

                label = QLabel(label_text)
                label.setFont(QFont("Segoe UI", 7, QFont.Bold))
                label.setMinimumWidth(55)
                label.setObjectName("perfLabel")

                progress = QProgressBar()
                progress.setMaximum(100)
                progress.setMinimumHeight(16)
                progress.setTextVisible(False)
                progress.setObjectName("perfBar")

                text_label = QLabel("N/A" if "GPU" in label_text else "0%")
                text_label.setFont(QFont("Segoe UI", 7, QFont.Bold))
                text_label.setMinimumWidth(28)  #
                text_label.setAlignment(Qt.AlignCenter)
                text_label.setObjectName("perfText")

                # Use setattr to dynamically create instance variables for these widgets.
                setattr(self, progress_attr, progress)
                setattr(self, text_attr, text_label)

                row_layout.addWidget(label)
                row_layout.addWidget(progress)
                row_layout.addWidget(text_label)
                perf_layout.addLayout(row_layout)

            self.perf_group.setLayout(perf_layout)
            left_layout.addWidget(self.perf_group)

        # Add a stretch at the end to push all controls to the top.
        left_layout.addStretch()
        self.left_scroll_area.setWidget(left_content_widget)

        # --- Right Panel (Image Preview) ---
        right_frame = QFrame()
        right_frame.setObjectName("rightFrame")
        right_layout = QVBoxLayout()
        right_layout.setContentsMargins(16, 16, 16, 16)
        right_layout.setSpacing(10)
        right_frame.setLayout(right_layout)

        # --- Preview Header with Zoom and Cycler Controls ---
        header_layout = QHBoxLayout()
        header_layout.setSpacing(8)
        comparison_label = QLabel("▣  Preview")
        comparison_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        comparison_label.setObjectName("titleLabel")
        header_layout.addWidget(comparison_label)

        # Cycler Controls
        self.prev_btn = QPushButton("◀")
        self.prev_btn.clicked.connect(self.show_previous_preview)
        self.prev_btn.setObjectName("zoomButtonAccent")
        self.prev_btn.setFixedSize(28, 28)

        self.preview_counter_label = QLabel("0 / 0")
        self.preview_counter_label.setObjectName("valueLabel")
        self.preview_counter_label.setMinimumWidth(50)
        self.preview_counter_label.setAlignment(Qt.AlignCenter)

        self.next_btn = QPushButton("▶")
        self.next_btn.clicked.connect(self.show_next_preview)
        self.next_btn.setObjectName("zoomButtonAccent")
        self.next_btn.setFixedSize(28, 28)

        self.cycler_widgets = [self.prev_btn, self.preview_counter_label, self.next_btn]
        for widget in self.cycler_widgets:
            header_layout.addWidget(widget)
            widget.hide()

        header_layout.addStretch()

        # Zoom Controls
        zoom_label = QLabel("Zoom:")
        zoom_label.setFont(QFont("Segoe UI", 8, QFont.Bold))
        zoom_label.setObjectName("sectionLabel")
        header_layout.addWidget(zoom_label)

        self.zoom_out_btn = QPushButton("－")
        self.zoom_out_btn.clicked.connect(self.zoom_out)
        self.zoom_out_btn.setObjectName("zoomButtonAccent")
        self.zoom_out_btn.setFixedSize(28, 28)
        self.zoom_out_btn.setFont(QFont("Segoe UI", 10))
        header_layout.addWidget(self.zoom_out_btn)

        self.zoom_label = QLabel("100%")
        self.zoom_label.setFont(QFont("Segoe UI", 8, QFont.Bold))
        self.zoom_label.setObjectName("valueLabel")
        self.zoom_label.setMinimumWidth(40)
        self.zoom_label.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(self.zoom_label)

        self.zoom_in_btn = QPushButton("＋")
        self.zoom_in_btn.clicked.connect(self.zoom_in)
        self.zoom_in_btn.setObjectName("zoomButtonAccent")
        self.zoom_in_btn.setFixedSize(28, 28)
        self.zoom_in_btn.setFont(QFont("Segoe UI", 10))
        header_layout.addWidget(self.zoom_in_btn)

        self.zoom_reset_btn = QPushButton("⟲ Reset")
        self.zoom_reset_btn.clicked.connect(self.reset_zoom)
        self.zoom_reset_btn.setObjectName("primaryButton")
        self.zoom_reset_btn.setFont(QFont("Segoe UI", 9, QFont.Bold))
        self.zoom_reset_btn.setMinimumHeight(28)
        header_layout.addWidget(self.zoom_reset_btn)

        right_layout.addLayout(header_layout)

        # The custom widget for displaying and comparing images.
        self.comparison_view = ComparisonSlider()
        self.comparison_view.setObjectName("comparisonView")

        # Receives Signal from Comparison Widget
        self.comparison_view.zoom_changed.connect(self.update_zoom_label)

        right_layout.addWidget(self.comparison_view, 1)

        # --- Final Assembly ---
        # Add the left sidebar and right panel to the main horizontal layout.
        main_layout.addWidget(self.left_scroll_area, 0)
        main_layout.addWidget(right_frame, 1)

        # Set the initial state of the UI based on the default preset.
        self.preset_changed()

    def update_progress_bar_text_colors(self):
        """Update progress bar text colors based on current theme."""
        if hasattr(self, 'progress_bar') and hasattr(self.progress_bar, 'set_text_colors'):
            if self.current_theme == 'dark':
                # Dark theme: white text with black border
                self.progress_bar.set_text_colors(
                    text_color=QColor(255, 255, 255),  # White text
                    border_color=QColor(0, 0, 0)  # Black border
                )
            else:
                # Light theme: black text with white border
                self.progress_bar.set_text_colors(
                    text_color=QColor(0, 0, 0),  # Black text
                    border_color=QColor(255, 255, 255)  # White border
                )

    def load_ui_settings(self):
        """Loads and applies all UI-related settings from the saved dictionary."""
        settings = self.settings.get_ui_settings()

        # Load and set Upscale Factor
        factor = settings.get("upscale_factor", "4")
        index = self.scale_combo.findData(factor)
        if index != -1:
            self.scale_combo.setCurrentIndex(index)

        # Load and set Quality Preset
        preset = settings.get("quality_preset", "balanced")
        index = self.preset_combo.findData(preset)
        if index != -1:
            self.preset_combo.setCurrentIndex(index)

        # If a custom setting is saved, the preset_changed signal will handle it.
        # If the preset itself was saved, we still need to set the custom values.
        self.tile_spin.setValue(settings.get("tile_size", 256))
        self.denoise_slider.setValue(settings.get("denoise_level", 0))

        # Load and set Face Enhancement
        self.face_enhance.setChecked(settings.get("face_enhance", False))

    def save_ui_settings(self):
        """Saves the current state of all UI controls to a single dictionary."""
        settings_dict = {
            "upscale_factor": self.scale_combo.currentData(),
            "quality_preset": self.preset_combo.currentData(),
            "tile_size": self.tile_spin.value(),
            "denoise_level": self.denoise_slider.value(),
            "face_enhance": self.face_enhance.isChecked()
        }
        self.settings.set_ui_settings(settings_dict)

    # =========================================================================
    # UI Update and Logic Methods (Slots)
    # =========================================================================

    def preset_changed(self):
        """
        Updates the advanced quality controls (tile size, denoise) automatically
        when the user selects a different quality preset. This provides sensible
        defaults for each performance level.
        """
        preset = self.preset_combo.currentData()
        if preset == "fast":
            self.tile_spin.setValue(512)
            self.denoise_slider.setValue(-1)
            self.denoise_value_label.setText("-1")
        elif preset == "balanced":
            self.tile_spin.setValue(256)
            self.denoise_slider.setValue(0)
            self.denoise_value_label.setText("0")
        elif preset == "high":
            self.tile_spin.setValue(128)
            self.denoise_slider.setValue(2)
            self.denoise_value_label.setText("2")

    def zoom_in(self):
        """Zooms in on the comparison view, capped at 500%."""
        current_zoom = self.comparison_view.zoom_factor
        new_zoom = min(5.0, current_zoom * 1.25)
        self.comparison_view.set_zoom(new_zoom)

    def zoom_out(self):
        """Zooms out of the comparison view, capped at 20%."""
        current_zoom = self.comparison_view.zoom_factor
        new_zoom = max(0.2, current_zoom * 0.8)
        self.comparison_view.set_zoom(new_zoom)

    def reset_zoom(self):
        """Resets the comparison view zoom to its default 100%."""
        self.comparison_view.reset_zoom()

    def update_zoom_label(self, zoom_factor):
        """Updates the zoom label when zoom changes from any source."""
        self.zoom_label.setText(f"{int(zoom_factor * 100)}%")

    def show_next_preview(self):
        """Displays the next completed image in the previewer."""
        if not self.completed_images: return
        self.current_preview_index = (self.current_preview_index + 1) % len(self.completed_images)
        self._display_preview_at_index(self.current_preview_index)

    def show_previous_preview(self):
        """Displays the previous completed image in the previewer."""
        if not self.completed_images: return
        self.current_preview_index = (self.current_preview_index - 1 + len(self.completed_images)) % len(
            self.completed_images)
        self._display_preview_at_index(self.current_preview_index)

    def _display_preview_at_index(self, index):
        """Helper function to load a specific completed image into the preview."""
        if 0 <= index < len(self.completed_images):
            original_path, upscaled_path = self.completed_images[index]
            if os.path.exists(original_path) and os.path.exists(upscaled_path):
                self.comparison_view.set_before_image(original_path)
                self.comparison_view.set_after_image(upscaled_path)
                self.preview_counter_label.setText(f"{index + 1} / {len(self.completed_images)}")

    def handle_image_completed(self, original_path, upscaled_path):
        """
        A slot to handle a single completed image from the batch. It adds the
        image to the list and updates the previewer.
        """
        self.completed_images.append((original_path, upscaled_path))

        # If this is the first image completed, display it immediately
        if len(self.completed_images) == 1:
            self.current_preview_index = 0
            self._display_preview_at_index(0)
            # Show the cycler controls now that there's something to cycle through
            for widget in self.cycler_widgets:
                widget.show()

        # Update the counter regardless of whether the view changed
        self.preview_counter_label.setText(f"{self.current_preview_index + 1} / {len(self.completed_images)}")

    # =========================================================================
    # Menu, Status Bar, and Shortcut Setup
    # =========================================================================

    def setup_menu_bar(self):
        """Creates the main menu bar with all actions."""
        menubar = self.menuBar()
        menubar.setObjectName("menuBar")

        # --- File Menu ---
        file_menu = menubar.addMenu('File')
        file_menu.addAction(self.actions['open'])
        file_menu.addSeparator()
        self.recent_menu = file_menu.addMenu('Recent Files')
        self.update_recent_menu()
        file_menu.addSeparator()
        file_menu.addAction(self.actions['quit'])

        # --- Settings Menu ---
        settings_menu = menubar.addMenu('Settings')
        output_action = QAction('Change Output Folder', self, triggered=self.browse_output_folder)
        settings_menu.addAction(output_action)
        settings_menu.addAction(self.actions['edit_shortcuts'])

        # --- Help Menu ---
        help_menu = menubar.addMenu('Help')
        help_menu.addAction(self.actions['help'])

    def setup_status_bar(self):
        """Creates the status bar at the bottom of the window."""
        status_bar = self.statusBar()
        status_bar.setObjectName("statusBar")
        status_bar.showMessage("Ready")

        # Add permanent widgets to the right side of the status bar.
        self.image_size_label = QLabel("No image loaded")
        self.image_size_label.setFont(QFont("Segoe UI", 9))
        self.processing_time_label = QLabel("")
        self.processing_time_label.setFont(QFont("Segoe UI", 9))

        status_bar.addPermanentWidget(self.processing_time_label)
        status_bar.addPermanentWidget(self.image_size_label)

    def setup_keyboard_shortcuts(self):
        """Sets up global keyboard shortcuts from the dynamic dictionary."""
        # Clear existing shortcuts before applying new ones
        for action in self.actions.values():
            action.setShortcut(QKeySequence())
            # Actions might already be added to the window, so we remove them first
            # to avoid duplicates. Using a try-except block is safe here.
            try:
                self.removeAction(action)
            except Exception:
                pass

        # Apply shortcuts from our dictionary and add them to the window context
        for name, action in self.actions.items():
            if name in self.shortcuts:
                action.setShortcut(QKeySequence(self.shortcuts[name]['shortcut']))
                self.addAction(action)

    # =========================================================================
    # File Handling and Core Logic
    # =========================================================================

    def update_recent_menu(self):
        """
        Clears and repopulates the 'Recent Files' menu based on the list
        stored in the application settings.
        """
        # Clear any existing entries to prevent duplication.
        self.recent_menu.clear()
        recent_files = self.settings.get_recent_files()

        # Create a menu action for each recent file path.
        for i, filepath in enumerate(recent_files[:10]):  # Limit to the top 10.
            # Ensure the file still exists before adding it to the menu.
            if os.path.exists(filepath):
                filename = Path(filepath).name

                # Create the QAction with the display text.
                action = QAction(f"{i + 1}. {filename}", self)

                # Use the setData() method to associate the full filepath with the action.
                # This data can be retrieved later when the action is triggered.
                action.setData(filepath)

                # Use a lambda function to connect the triggered signal. The `path=filepath`
                # part is crucial to capture the correct filepath for each iteration.
                action.triggered.connect(lambda checked, path=filepath: self.load_recent_file(path))

                self.recent_menu.addAction(action)

        # If there are no recent files, display a disabled placeholder item.
        if not recent_files:
            no_recent = QAction("No recent files", self)
            no_recent.setEnabled(False)
            self.recent_menu.addAction(no_recent)

    def load_recent_file(self, filepath):
        """
        Loads a file selected from the 'Recent Files' menu. If the file no longer
        exists, it is removed from the recent files list.
        """
        if os.path.exists(filepath):
            self.load_image_file(filepath)
        else:
            # If the file is not found, clean up the stale entry from settings.
            recent = self.settings.get_recent_files()
            if filepath in recent:
                recent.remove(filepath)
                self.settings.settings.setValue("recent_files", recent)
                self.update_recent_menu()  # Refresh the menu to reflect the change.

    def load_image_file(self, filepath):
        """
        The main function for loading an image. It validates the file, updates
        the UI, adds it to recent files, and displays its statistics and preview.
        """
        try:
            is_valid, message = validate_image_file(filepath)

            if is_valid:
                # Save the parent directory for the next time the user browses
                parent_folder = str(Path(filepath).parent)
                self.settings.set_last_image_folder(parent_folder)

                self.input_path = filepath
                self.input_field.setText(filepath)
                self.settings.add_recent_file(filepath)
                self.update_recent_menu()

                self.load_image_stats(filepath)

                self.comparison_view.reset_zoom()
                self.zoom_label.setText("100%")
                success = self.comparison_view.set_before_image(filepath)
                if success:
                    self.statusBar().showMessage(f"Loaded: {Path(filepath).name}")
                else:
                    self.statusBar().showMessage("Failed to load image preview")
            else:
                self.file_info_label.setText(f"✗ {message}")
                self.statusBar().showMessage(f"Invalid file: {message}")
        except Exception as e:
            error_msg = f"Error loading file: {str(e)}"
            self.file_info_label.setText(f"✗ {error_msg}")
            self.statusBar().showMessage(error_msg)

    def load_image_stats(self, filepath):
        """Calculates and displays statistics (dimensions, size) for the loaded image."""
        try:
            path = Path(filepath)
            pixmap = QPixmap(filepath)

            if not pixmap.isNull():
                size_mb = path.stat().st_size / (1024 * 1024)
                dimensions = f"{pixmap.width()}×{pixmap.height()}"

                self.current_image_stats = {
                    "dimensions": dimensions,
                    "size_mb": size_mb,
                    "format": path.suffix.upper()[1:]
                }

                # Update the info labels in the sidebar and status bar.
                info_text = f"✓ {dimensions} • {size_mb:.1f}MB • {self.current_image_stats['format']}"
                self.file_info_label.setText(info_text)
                self.image_size_label.setText(f"Image: {dimensions}")

        except Exception as e:
            print(f"Error loading image stats: {e}")

    def validate_input_file(self):
        """
        Validates the input file path in real-time and updates UI feedback
        (e.g., border color of the input field) to guide the user.
        """
        filepath = self.input_field.text()
        if filepath:
            is_valid, message = validate_image_file(filepath)  # Reset style.

            if is_valid:
                self.input_field.setStyleSheet("border: 2px solid #28a745;")  # Green for valid.
                self.upscale_btn.setEnabled(True)
            else:
                self.input_field.setStyleSheet("border: 2px solid #dc3545;")  # Red for invalid.
                self.upscale_btn.setEnabled(False)
                self.file_info_label.setText(f"✗ {message}")
        else:
            self.input_field.setStyleSheet("")
            self.upscale_btn.setEnabled(False)
            self.file_info_label.setText("No file selected")

    def browse_file(self):
        """Opens a standard file dialog to select an input image."""
        try:
            # Get the last used folder from settings to use as the starting point
            start_folder = self.settings.get_last_image_folder()

            file_dialog = QFileDialog(self)
            file_dialog.setDirectory(start_folder) # Set the initial directory
            file_dialog.setFileMode(QFileDialog.ExistingFile)
            file_dialog.setNameFilter("Images (*.png *.jpg *.jpeg *.bmp *.gif *.tiff *.webp)")
            file_dialog.setViewMode(QFileDialog.Detail)

            if file_dialog.exec_() == QFileDialog.Accepted:
                files = file_dialog.selectedFiles()
                if files:
                    self.load_image_file(files[0])
        except Exception as e:
            self.statusBar().showMessage(f"Error browsing files: {str(e)}")

    def browse_output_folder(self):
        """Opens a directory dialog to select the output folder."""
        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Output Folder",
            self.settings.get_output_folder()
        )

        if folder:
            self.settings.set_output_folder(folder)
            self.output_folder_field.setText(folder)
            self.statusBar().showMessage(f"Output folder: {folder}")

    def start_upscale(self):
        """Initiates the batch upscaling process."""
        file_paths = [self.file_list_widget.item(i).data(Qt.UserRole) for i in range(self.file_list_widget.count())]
        if not file_paths:
            self.statusBar().showMessage("Please add files to the queue first.")
            return

        # Reset preview state for the new batch job
        self.completed_images.clear()
        self.current_preview_index = -1
        for widget in self.cycler_widgets:
            widget.hide()

        # (The rest of the method is the same, but with the new signal connection)
        self.quality_parameters = {"tile_size": self.tile_spin.value(), "face_enhance": self.face_enhance.isChecked()}
        scale = float(self.scale_combo.currentData())
        output_folder = self.settings.get_output_folder()

        self.progress_bar.setValue(0)
        self.set_controls_enabled(False)
        self.upscale_btn.setText("✖ Cancel")
        self.upscale_btn.clicked.disconnect()

        self.thread = UpscaleThread(file_paths, scale, output_folder, self.quality_parameters)
        self.upscale_btn.clicked.connect(self.thread.cancel)
        self.thread.progress.connect(self.progress_bar.setValue)
        self.thread.status_update.connect(self.status_label.setText)
        # Connect the new signal to its handler
        self.thread.image_completed.connect(self.handle_image_completed)
        self.thread.finished.connect(self.finish_upscale)
        self.thread.start()

        self.statusBar().showMessage("Batch processing started...")

    def finish_upscale(self, success, message):
        """Handles the completion of the entire batch process."""
        self.set_controls_enabled(True)
        self.progress_bar.setValue(100)
        self.statusBar().showMessage(message)
        self.status_label.setText("Ready")

        self.upscale_btn.setText("◉ Start Upscaling")
        self.upscale_btn.clicked.disconnect()
        self.upscale_btn.clicked.connect(self.start_upscale)

        # The preview is now handled in real-time, so no final update is needed here.

    def set_controls_enabled(self, enabled):
        """
        Enables or disables key UI areas during processing, keeping essential
        controls like 'Help' and 'Theme' active.
        """
        # Disable only the setting groups that could interfere with the process.
        self.file_group.setEnabled(enabled)
        self.output_group.setEnabled(enabled)
        self.quality_group.setEnabled(enabled)

        # The theme button should always be available.
        self.theme_button.setEnabled(True)

        # Iterate through the top-level menus.
        for menu in self.menuBar().findChildren(QMenu):
            # Keep the 'Help' menu enabled, but disable others.
            if menu.title() == 'Help':
                menu.setEnabled(True)
            else:
                menu.setEnabled(enabled)

    def update_performance_stats(self, stats):
        """
        Receives performance stats from the monitor thread and updates the
        corresponding UI progress bars and labels.
        """
        if hasattr(self, 'perf_group'):  # Check if the performance group exists.
            try:
                # CPU
                cpu_val = int(stats.get("cpu", 0))
                self.cpu_progress.setValue(cpu_val)
                self.cpu_text_label.setText(f"{cpu_val}%")

                # Memory
                mem_val = int(stats.get("memory", 0))
                self.memory_progress.setValue(mem_val)
                self.memory_text_label.setText(f"{mem_val}%")

                # GPU Memory
                gpu_mem_val = int(stats.get("gpu_memory", 0))
                self.gpu_mem_progress.setValue(gpu_mem_val)
                if gpu_mem_val > 0:
                    self.gpu_mem_text_label.setText(f"{gpu_mem_val}%")

                # GPU Utilization
                gpu_util_val = int(stats.get("gpu_util", 0))
                self.gpu_util_progress.setValue(gpu_util_val)
                if gpu_util_val > 0:
                    self.gpu_util_text_label.setText(f"{gpu_util_val}%")

            except Exception as e:
                # Catch potential errors if the UI is closed while stats are being updated.
                print(f"Performance stats update error: {e}")

    # =========================================================================
    # User Interaction and Window Management
    # =========================================================================

    def toggle_comparison(self):
        """
        Toggles the comparison slider's position when the spacebar is pressed,
        allowing the user to quickly switch between the 'before' and 'after' views.
        """
        if hasattr(self.comparison_view, 'has_after_image') and self.comparison_view.has_after_image:
            if self.comparison_view.target_divider_x == 0:
                self.comparison_view.target_divider_x = self.comparison_view.sceneRect().width()
            else:
                self.comparison_view.target_divider_x = 0

    def toggle_fullscreen(self):
        """Toggles the main window's fullscreen state."""
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def update_theme_button(self):
        """Updates the theme button's icon (sun/moon) based on the current theme."""
        self.theme_button.setText("☾" if self.current_theme == "dark" else "☀")

    def toggle_theme(self):
        """
        Starts the smooth, animated transition to the other theme by setting up
        the transition state and starting the animation timer.
        """
        if self.transitioning:
            return  # Prevent starting a new transition while one is running.

        self.target_theme = "light" if self.current_theme == "dark" else "dark"
        self.current_step = 0
        self.transitioning = True
        self.transition_timer.start(5)  # Start the timer for a fast, smooth animation.

    # =========================================================================
    # Theme and Styling
    # =========================================================================

    def update_full_ui_transition(self):
        """
        Performs one step of the animated theme transition by populating the QSS template.
        """
        try:
            self.current_step += 1
            progress = self.current_step / self.transition_steps

            # When the animation is complete, stop the timer and apply the final theme.
            if self.current_step >= self.transition_steps:
                self.transition_timer.stop()
                self.transitioning = False
                self.current_theme = self.target_theme
                self.update_theme_button()
                self.apply_theme(self.current_theme)
                return

            # --- Color Palette Definition for Transition (This part is the same) ---
            if self.current_theme == "dark":  # Transitioning from Dark to Light
                colors = {
                    'main_bg': ((0, 0, 0), (255, 255, 255)),
                    'main_text': ((255, 255, 255), (0, 0, 0)),
                    'theme_button_bg': ((0, 0, 0), (255, 255, 255)),
                    'theme_button_text': ((255, 255, 255), (0, 0, 0)),
                    'frame_bg': ((0, 0, 0), (255, 255, 255)),
                    'frame_border': ((75, 75, 75), (220, 220, 220)),
                    'title_color': ((255, 255, 255), (0, 0, 0)),
                    'input_bg': ((0, 0, 0), (255, 255, 255)),
                    'input_text': ((255, 255, 255), (0, 0, 0)),
                    'input_border': ((75, 75, 75), (220, 220, 220)),
                    'progress_bg': ((0, 0, 0), (255, 255, 255)),
                    'progress_border': ((75, 75, 75), (200, 200, 200)),
                    'progress_text': ((255, 255, 255), (0, 0, 0)),
                    'comparison_bg': ((40, 40, 40), (224, 224, 224)),
                    'comparison_border': ((75, 75, 75), (220, 220, 220)),
                    'menubar_bg': ((0, 0, 0), (255, 255, 255)),
                    'statusbar_bg': ((0, 0, 0), (255, 255, 255)),
                    'section_text': ((220, 220, 220), (60, 60, 60)),
                    'info_text': ((200, 200, 200), (80, 80, 80)),
                    'secondary_button_text': ((220, 220, 220), (60, 60, 60))
                }
            else:  # Transitioning from Light to Dark
                colors = {
                    'main_bg': ((255, 255, 255), (0, 0, 0)),
                    'main_text': ((0, 0, 0), (255, 255, 255)),
                    'theme_button_bg': ((255, 255, 255), (0, 0, 0)),
                    'theme_button_text': ((0, 0, 0), (255, 255, 255)),
                    'frame_bg': ((255, 255, 255), (0, 0, 0)),
                    'frame_border': ((220, 220, 220), (75, 75, 75)),
                    'title_color': ((0, 0, 0), (255, 255, 255)),
                    'input_bg': ((255, 255, 255), (0, 0, 0)),
                    'input_text': ((0, 0, 0), (255, 255, 255)),
                    'input_border': ((220, 220, 220), (75, 75, 75)),
                    'progress_bg': ((255, 255, 255), (0, 0, 0)),
                    'progress_border': ((200, 200, 200), (75, 75, 75)),
                    'progress_text': ((0, 0, 0), (255, 255, 255)),
                    'comparison_bg': ((224, 224, 224), (40, 40, 40)),
                    'comparison_border': ((220, 220, 220), (75, 75, 75)),
                    'menubar_bg': ((255, 255, 255), (0, 0, 0)),
                    'statusbar_bg': ((255, 255, 255), (0, 0, 0)),
                    'section_text': ((60, 60, 60), (220, 220, 220)),
                    'info_text': ((80, 80, 80), (200, 200, 200)),
                    'secondary_button_text': ((60, 60, 60), (220, 220, 220))
                }

            # --- Color Interpolation (This part is the same) ---
            interpolated = {}
            for key, (start, end) in colors.items():
                interpolated[key] = interpolate_color(start, end, progress)

            # --- NEW: Populate the template ---
            if not self.transition_template:
                return  # Exit if the template wasn't loaded

            # Start with a copy of the pre-loaded template string
            stylesheet = self.transition_template

            # Unpack interpolated colors for easier access
            title_r, title_g, title_b = interpolated['title_color']
            theme_bg_r, theme_bg_g, theme_bg_b = interpolated['theme_button_bg']
            input_border_r, input_border_g, input_border_b = interpolated['input_border']

            # Determine button text color based on background brightness for high contrast
            background_brightness = (title_r * 299 + title_g * 587 + title_b * 114) / 1000
            primary_button_text_color = "rgb(0, 0, 0)" if background_brightness > 128 else "rgb(255, 255, 255)"

            # Create a dictionary that maps all placeholders to their calculated string values
            replacements = {
                "{{main_bg_color}}": f"rgb({interpolated['main_bg'][0]}, {interpolated['main_bg'][1]}, {interpolated['main_bg'][2]})",
                "{{main_text_color}}": f"rgb({interpolated['main_text'][0]}, {interpolated['main_text'][1]}, {interpolated['main_text'][2]})",
                "{{title_color}}": f"rgb({title_r}, {title_g}, {title_b})",
                "{{title_gradient_start}}": f"rgb({title_r}, {title_g}, {title_b})",
                "{{title_gradient_end}}": f"rgb({max(0, title_r - 20)}, {max(0, title_g - 20)}, {max(0, title_b - 20)})",
                "{{title_hover_color}}": f"rgb({min(255, title_r + 12)}, {min(255, title_g + 12)}, {min(255, title_b + 12)})",
                "{{title_hover_gradient_start}}": f"rgb({min(255, title_r + 12)}, {min(255, title_g + 12)}, {min(255, title_b + 12)})",
                "{{title_hover_gradient_end}}": f"rgb({title_r}, {title_g}, {title_b})",
                "{{primary_button_text_color}}": primary_button_text_color,
                "{{theme_button_bg_color}}": f"rgb({theme_bg_r}, {theme_bg_g}, {theme_bg_b})",
                "{{theme_button_text_color}}": f"rgb({interpolated['theme_button_text'][0]}, {interpolated['theme_button_text'][1]}, {interpolated['theme_button_text'][2]})",
                "{{theme_button_hover_bg_color}}": f"rgb({min(255, theme_bg_r + 10)}, {min(255, theme_bg_g + 10)}, {min(255, theme_bg_b + 10)})",
                "{{frame_border_color}}": f"rgb({interpolated['frame_border'][0]}, {interpolated['frame_border'][1]}, {interpolated['frame_border'][2]})",
                "{{frame_bg_color}}": f"rgb({interpolated['frame_bg'][0]}, {interpolated['frame_bg'][1]}, {interpolated['frame_bg'][2]})",
                "{{frame_bg_color_rgba}}": f"rgba({interpolated['frame_bg'][0]}, {interpolated['frame_bg'][1]}, {interpolated['frame_bg'][2]}, 220)",
                "{{section_text_color}}": f"rgb({interpolated['section_text'][0]}, {interpolated['section_text'][1]}, {interpolated['section_text'][2]})",
                "{{info_text_color}}": f"rgb({interpolated['info_text'][0]}, {interpolated['info_text'][1]}, {interpolated['info_text'][2]})",
                "{{input_bg_color}}": f"rgb({interpolated['input_bg'][0]}, {interpolated['input_bg'][1]}, {interpolated['input_bg'][2]})",
                "{{input_text_color}}": f"rgb({interpolated['input_text'][0]}, {interpolated['input_text'][1]}, {interpolated['input_text'][2]})",
                "{{input_border_color}}": f"rgb({input_border_r}, {input_border_g}, {input_border_b})",
                "{{secondary_button_text_color}}": f"rgb({interpolated['secondary_button_text'][0]}, {interpolated['secondary_button_text'][1]}, {interpolated['secondary_button_text'][2]})",
                "{{secondary_button_gradient_start}}": f"rgb({input_border_r}, {input_border_g}, {input_border_b})",
                "{{secondary_button_gradient_end}}": f"rgb({max(0, input_border_r - 12)}, {max(0, input_border_g - 12)}, {max(0, input_border_b - 12)})",
                "{{secondary_button_hover_gradient_start}}": f"rgb({min(255, input_border_r + 8)}, {min(255, input_border_g + 8)}, {min(255, input_border_b + 8)})",
                "{{secondary_button_hover_gradient_end}}": f"rgb({input_border_r}, {input_border_g}, {input_border_b})",
                "{{progress_bg_color}}": f"rgb({interpolated['progress_bg'][0]}, {interpolated['progress_bg'][1]}, {interpolated['progress_bg'][2]})",
                "{{progress_border_color}}": f"rgb({interpolated['progress_border'][0]}, {interpolated['progress_border'][1]}, {interpolated['progress_border'][2]})",
                "{{progress_text_color}}": f"rgb({interpolated['progress_text'][0]}, {interpolated['progress_text'][1]}, {interpolated['progress_text'][2]})",
                "{{progress_chunk_gradient_start}}": f"rgb({title_r}, {title_g}, {title_b})",
                "{{progress_chunk_gradient_end}}": f"rgb({min(255, title_r + 20)}, {min(255, title_g + 20)}, {min(255, title_b + 20)})",
                "{{main_progress_chunk_gradient_end}}": f"rgb({min(255, title_r + 35)}, {min(255, title_g + 35)}, {min(255, title_b + 35)})",
                "{{comparison_bg_color}}": f"rgb({interpolated['comparison_bg'][0]}, {interpolated['comparison_bg'][1]}, {interpolated['comparison_bg'][2]})",
                "{{comparison_border_color}}": f"rgb({interpolated['comparison_border'][0]}, {interpolated['comparison_border'][1]}, {interpolated['comparison_border'][2]})",
                "{{menubar_bg_color}}": f"rgb({interpolated['menubar_bg'][0]}, {interpolated['menubar_bg'][1]}, {interpolated['menubar_bg'][2]})",
                "{{statusbar_bg_color}}": f"rgb({interpolated['statusbar_bg'][0]}, {interpolated['statusbar_bg'][1]}, {interpolated['statusbar_bg'][2]})",
            }

            # Loop through the dictionary and replace each placeholder in the stylesheet
            for placeholder, value in replacements.items():
                stylesheet = stylesheet.replace(placeholder, value)

            # Apply the dynamically generated stylesheet for the current frame
            self.setStyleSheet(stylesheet)

        except Exception as e:
            # Catch potential errors during the transition to prevent crashes.
            print(f"Error in theme transition: {e}")


    def get_theme_stylesheet(self, theme):
        """
        Loads and returns the complete QSS string from an external file.
        """
        # 1. Determine the correct filename based on the theme
        filename = "dark.qss" if theme == "dark" else "light.qss"

        # 2. Get the correct, full path to the file
        # This uses the resource_path function from your utils.py to ensure it works
        # when the app is running normally and when it's bundled into an executable.
        stylesheet_path = resource_path(f"styles/{filename}")

        # 3. Read and return the file's content
        try:
            with open(stylesheet_path, "r") as f:
                return f.read()
        except FileNotFoundError:
            print(f"Error: Stylesheet not found at '{stylesheet_path}'")
            return ""  # Fallback to an empty stylesheet if the file is missing

    def apply_theme(self, mode):
        """
        A convenience method to apply a complete theme stylesheet by name.
        """
        stylesheet = self.get_theme_stylesheet(mode)
        self.setStyleSheet(stylesheet)
        self.update_progress_bar_text_colors()

    # =========================================================================
    # Event Overrides
    # =========================================================================

    def resizeEvent(self, event):
        """
        An overridden Qt event handler that is called whenever the main window
        is resized.
        """
        super().resizeEvent(event)
        # Keep the floating theme button correctly positioned in the top-left corner.
        self.theme_button.move(15, 35)  # Account for the menu bar

        # Persist the new window size and position to settings for the next launch.
        self.settings.set_window_geometry(self.saveGeometry())

    def closeEvent(self, event):
        """
        An overridden Qt event handler that is called when the user attempts to
        close the application. This ensures a clean shutdown.
        """
        # Gracefully stop the background performance monitoring thread.
        self.performance_monitor.stop_monitoring()

        # If an upscale is in progress, terminate the thread to prevent it from
        # becoming a zombie process.
        if hasattr(self, 'thread') and self.thread.isRunning():
            self.thread.terminate()
            self.thread.wait()

        # Accept the close event to allow the application to exit.
        event.accept()
