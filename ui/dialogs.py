# ui/dialogs.py

"""
Defines custom dialog windows for the application, such as the Help and
Shortcut Editor dialogs.
"""

from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QFormLayout, QKeySequenceEdit, QSpacerItem, QSizePolicy,
                             QHeaderView, QTableWidget, QTableWidgetItem, QTextBrowser, QGroupBox)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QKeySequence, QFont
from utils import resource_path


# =============================================================================
# Help Dialog
# =============================================================================

class HelpDialog(QDialog):
    """
    A pop-up dialog that displays help information and the current
    keyboard shortcuts (8 × 2 table).
    """

    def __init__(self, shortcuts, theme, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Help")
        self.setFixedSize(500, 750)

        # --- Main layout ---
        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        # --- Help Text Box ---
        # A separate QGroupBox for the detailed "How It Works" content
        self.how_it_works_group = QGroupBox("▣  How It Works")
        self.how_it_works_group.setObjectName("groupBox")  # Reuse the groupbox style
        how_it_works_layout = QVBoxLayout(self.how_it_works_group)
        how_it_works_layout.setContentsMargins(10, 10, 10, 10)

        help_text_browser = QTextBrowser()
        help_text_browser.setOpenExternalLinks(True)
        help_text_browser.setReadOnly(True)
        # We can use our detailed markdown content here
        help_text_browser.setMarkdown(
            "Welcome to the AI Image Upscaler! This guide will walk you through a complete upscaling workflow, "
            "from loading your first image to analyzing the final result.\n\n"
            "**1. Add Images to the Queue**\n\n"
            "Start by adding one or more images you want to upscale. The app supports a variety of common image formats "
            "(`.png`, `.jpg`, `.jpeg`, `.bmp`, `.webp`, `.gif`, `.tiff`). Drag-and-drop or click **Add Files...**.\n\n"
            "**2. Configure Your Upscale Settings**\n\n"
            "The sidebar on the left gives you full control over the upscaling process. Adjust the **Upscale Factor**, "
            "choose a **Quality Preset**, and enable **Face Enhancement** for portraits.\n\n"
            "**3. Start the Upscaling Process**\n\n"
            "Once your files are in the queue and your settings are configured, click the **Start Upscaling** button. "
            "The application will begin processing your files one by one in the background.\n\n"
            "**4. Compare and Review the Results**\n\n"
            "After each image is processed, it will automatically appear in the **Preview** window on the right. "
            "Drag the vertical slider to compare the original and the newly upscaled image. Use the **◀** and **▶** buttons to cycle through results.\n\n"
            "**Tip:** Hold <kbd>Ctrl + Mouse-Wheel</kbd> to zoom the preview."
        )
        how_it_works_layout.addWidget(help_text_browser)
        layout.addWidget(self.how_it_works_group)

        # --- Shortcut table (8 × 2) ---
        self.shortcut_group = QGroupBox("▣  Keyboard Shortcuts")
        self.shortcut_group.setObjectName("groupBox")
        shortcut_layout = QVBoxLayout(self.shortcut_group)

        table = QTableWidget(len(shortcuts), 2, self)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setFocusPolicy(Qt.NoFocus)
        table.setSelectionMode(QTableWidget.NoSelection)
        table.setShowGrid(True)
        table.setAlternatingRowColors(True)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        # --- Fill table ---
        for row, (name, data) in enumerate(shortcuts.items()):
            action_item = QTableWidgetItem(data['display_name'])
            action_item.setFont(QFont("Segoe UI", 10, QFont.Bold))
            table.setItem(row, 0, action_item)

            shortcut_text = data['shortcut']
            keys = shortcut_text.split('+')
            wrapped_keys = [f"<kbd>{key.strip()}</kbd>" for key in keys]
            shortcut_html = " + ".join(wrapped_keys)

            shortcut_label = QLabel(shortcut_html)
            shortcut_label.setTextFormat(Qt.RichText)
            shortcut_label.setAlignment(Qt.AlignCenter)
            shortcut_label.setStyleSheet("font-size: 13px;")
            table.setCellWidget(row, 1, shortcut_label)

        table.resizeRowsToContents()
        content_height = sum(table.rowHeight(r) for r in range(table.rowCount()))
        header_height = table.horizontalHeader().height()
        total_height = content_height + header_height + 2
        table.setFixedHeight(total_height)

        shortcut_layout.addWidget(table)
        layout.addWidget(self.shortcut_group)

        layout.addStretch()

        # --- Close button ---
        btn_layout = QHBoxLayout()
        btn_layout.addSpacerItem(QSpacerItem(
            40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))
        close_btn = QPushButton("Close")
        close_btn.setObjectName("primaryButton")
        close_btn.clicked.connect(self.reject)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

        # --- Theme ---
        self.apply_theme(theme, table)

        # Adjust dialog size to contents
        self.adjustSize()

    def apply_theme(self, theme, table):
        """
        Loads and returns the complete QSS string from an external file.
        """
        # 1. Determine the correct filename based on the theme
        filename = "help_dark.qss" if theme == "dark" else "help_light.qss"

        # 2. Get the correct, full path to the file
        # This uses the resource_path function from your utils.py to ensure it works
        # when the app is running normally and when it's bundled into an executable.
        stylesheet_path = resource_path(f"styles/dialogs_styles/{filename}")

        # 3. Read and set the file's content
        try:
            with open(stylesheet_path, "r") as f:
                self.setStyleSheet(f.read())
            if theme == 'dark':
                table.setStyleSheet("""
                    QTableWidget {
                        border: 1px solid #444;
                        border-radius: 6px;
                        background-color: #2a2a2a;
                        alternate-background-color: #242424;
                        gridline-color: #555;
                        color: #ffffff;
                    }
                    QTableWidget QLabel {
                        color: #ffffff;
                        background-color: transparent;
                    }
                """)
            else:  # light theme
                table.setStyleSheet("""
                    QTableWidget {
                        border: 1px solid #888;
                        border-radius: 6px;
                        background-color: #ffffff;
                        alternate-background-color: #f9f9f9;
                        gridline-color: #aaa;
                        color: #000000;
                    }
                    QTableWidget QLabel {
                        color: #000000;
                        background-color: transparent;
                    }
                """)
        except FileNotFoundError:
            print(f"Error: Stylesheet not found at '{stylesheet_path}'")
            return ""  # Fallback to an empty stylesheet if the file is missing


# =============================================================================
# Shortcut Editor Dialog
# =============================================================================

class ShortcutEditorDialog(QDialog):
    """
    A pop-up dialog that allows the user to view and edit the application's
    keyboard shortcuts.
    """
    shortcuts_updated = pyqtSignal(dict)

    def __init__(self, shortcuts, theme, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Shortcuts")
        self.setFixedSize(300, 550)
        self.shortcuts = shortcuts
        self.key_sequence_edits = {}

        # --- Layout and Main Widget ---
        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        # --- Shortcut Editor Form ---
        form_layout = QFormLayout()
        form_layout.setSpacing(10)

        for name, data in self.shortcuts.items():
            label = QLabel(f"{data['display_name']}:")
            key_edit = QKeySequenceEdit(QKeySequence(data['shortcut']))
            self.key_sequence_edits[name] = key_edit
            form_layout.addRow(label, key_edit)

        layout.addLayout(form_layout)

        # --- Save/Cancel Buttons ---
        button_layout = QHBoxLayout()
        button_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        cancel_button = QPushButton("Cancel")
        cancel_button.setObjectName("primaryButton")
        cancel_button.clicked.connect(self.reject)

        save_button = QPushButton("Save")
        save_button.setObjectName("primaryButton")
        save_button.clicked.connect(self.save_shortcuts)

        button_layout.addWidget(cancel_button)
        button_layout.addWidget(save_button)
        layout.addLayout(button_layout)

        # --- Apply Theme ---
        self.apply_theme(theme)

    def apply_theme(self, theme):
        """
        Loads and returns the complete QSS string from an external file.
        """
        # 1. Determine the correct filename based on the theme
        filename = "shortcut_editor_dark.qss" if theme == "dark" else "shortcut_editor_light.qss"

        # 2. Get the correct, full path to the file
        # This uses the resource_path function from your utils.py to ensure it works
        # when the app is running normally and when it's bundled into an executable.
        stylesheet_path = resource_path(f"styles/dialogs_styles/{filename}")

        # 3. Read and set the file's content
        try:
            with open(stylesheet_path, "r") as f:
                self.setStyleSheet(f.read())
        except FileNotFoundError:
            print(f"Error: Stylesheet not found at '{stylesheet_path}'")
            return ""  # Fallback to an empty stylesheet if the file is missing

    def save_shortcuts(self):
        """
        Reads the new shortcuts from the UI, emits them in a signal,
        and closes the dialog.
        """
        new_shortcuts = {}
        for name, editor in self.key_sequence_edits.items():
            new_shortcuts[name] = self.shortcuts[name].copy()
            new_shortcuts[name]['shortcut'] = editor.keySequence().toString()

        self.shortcuts_updated.emit(new_shortcuts)
        self.accept()
