# ui/dialogs.py

"""
Defines custom dialog windows for the application, such as the Help and
Shortcut Editor dialogs.
"""

from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QFormLayout, QKeySequenceEdit, QSpacerItem, QSizePolicy,
                             QHeaderView, QTableWidget, QTableWidgetItem, QTextBrowser)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QKeySequence, QFont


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
        self.setFixedSize(500, 600)

        # --- Main layout ---
        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        # --- Help text (larger font) ---
        help_text_label = QLabel(
            "<h3>How It Works</h3>"
            "<ol>"
            "<li>Select an image with <b>Browse</b> or drag-and-drop.</li>"
            "<li>Choose your upscale factor and quality.</li>"
            "<li>Click <b>Start Upscaling</b>.</li>"
            "<li>The before/after preview appears; drag the slider to compare.</li>"
            "</ol>"
            "<p><b>Tip:</b> Hold <kbd>Ctrl + Mouse-Wheel</kbd> to zoom the preview.</p>"
        )
        help_text_label.setWordWrap(True)
        help_text_label.setStyleSheet("font-size: 14px;")
        layout.addWidget(help_text_label)

        # --- Shortcut table (8 × 2) ---
        table = QTableWidget(len(shortcuts), 2, self)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setFocusPolicy(Qt.NoFocus)
        table.setSelectionMode(QTableWidget.NoSelection)
        table.setShowGrid(True)
        table.setAlternatingRowColors(True)
        # CHANGED: Explicitly disable the vertical scrollbar
        table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        # --- Fill table ---
        for row, (name, data) in enumerate(shortcuts.items()):
            # First column (action) as bold text
            action_item = QTableWidgetItem(data['display_name'])
            action_item.setFont(QFont("Segoe UI", 10, QFont.Bold))
            table.setItem(row, 0, action_item)

            # Second column (shortcut)
            shortcut_text = data['shortcut']

            # Split the shortcut into individual keys (e.g., "Ctrl", "O")
            keys = shortcut_text.split('+')
            # Wrap each individual key in <kbd> tags for consistent styling
            wrapped_keys = [f"<kbd>{key.strip()}</kbd>" for key in keys]
            # Join them back together with a plus sign
            shortcut_html = " + ".join(wrapped_keys)

            shortcut_label = QLabel(shortcut_html)
            shortcut_label.setTextFormat(Qt.RichText)
            shortcut_label.setAlignment(Qt.AlignCenter)
            shortcut_label.setStyleSheet("font-size: 13px;")

            table.setCellWidget(row, 1, shortcut_label)

        # CHANGED: Calculate the exact height needed and fix the table size
        table.resizeRowsToContents()
        content_height = sum(table.rowHeight(r) for r in range(table.rowCount()))
        header_height = table.horizontalHeader().height()
        # Add 2px for the top/bottom border
        total_height = content_height + header_height + 2
        table.setFixedHeight(total_height)

        layout.addWidget(table)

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
        """Applies a dark or light theme to the dialog and table."""
        if theme == 'dark':
            self.setStyleSheet("""
                QDialog {
                    background-color: #1c1c1c;
                    color: #ffffff;
                    font-size: 14px;
                }
                QLabel {
                    color: #ffffff;
                }
                h3 {
                    font-size: 16px;
                }
                kbd {
                    background-color: #444;
                    border: 1px solid #666;
                    border-radius: 3px;
                    padding: 2px 4px;
                    font-family: monospace;
                }
            """)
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
            self.setStyleSheet("""
                QDialog {
                    background-color: #f0f0f0;
                    color: #000000;
                    font-size: 14px;
                }
                QLabel {
                    color: #000000;
                }
                h3 {
                    font-size: 16px;
                }
                kbd {
                    background-color: #e1e1e1;
                    border: 1px solid #b4b4b4;
                    border-radius: 3px;
                    padding: 2px 4px;
                    font-family: monospace;
                }
            """)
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
        """Applies a dark or light theme to the dialog."""
        if theme == 'dark':
            self.setStyleSheet("""
                QDialog {
                    background-color: #1c1c1c;
                    color: #ffffff;
                    font-size: 14px; 
                }
                QLabel {
                    color: #dcdcdc;
                    font-size: 13px;
                    font-weight: bold;
                    margin: 3px 0;
                    padding: 1px;
                }
                QKeySequenceEdit, QLineEdit {
                    background-color: #000000;
                    color: #ffffff;
                    border: 2px solid #4b4b4b;
                    border-radius: 6px;
                    padding: 8px;
                    font-family: monospace;
                    margin: 2px 0;
                    selection-background-color: #ffffff;
                }
                QKeySequenceEdit:focus, QLineEdit:focus {
                    border: 2px solid #ffffff;
                }
                QPushButton {
                    background-color: #000000;
                    color: #ffffff;
                    border: 2px solid #4b4b4b;
                    border-radius: 6px;
                    padding: 6px 12px;
                    margin: 2px 0;
                }
                QPushButton:hover {
                    background-color: #1a1a1a;
                    border: 2px solid #ffffff;
                }
                QPushButton#primaryButton {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #ffffff, stop:1 #e0e0e0);
                    color: #000000;
                    border: none;
                    border-radius: 8px;
                    padding: 8px 14px;
                    font-weight: bold;
                    margin: 3px 0;
                }
                QPushButton#primaryButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #f0f0f0, stop:1 #ffffff);
                }
            """)
        else:  # light theme
            self.setStyleSheet("""
                QDialog {
                    background-color: #f0f0f0;
                    color: #000000;
                    font-size: 14px; 
                }
                QLabel {
                    color: #3c3c3c;
                    font-size: 13px;
                    font-weight: bold;
                    margin: 3px 0;
                    padding: 1px;
                }
                QKeySequenceEdit, QLineEdit {
                    background-color: #ffffff;
                    color: #000000;
                    border: 2px solid #dcdcdc;
                    border-radius: 6px;
                    padding: 8px;
                    font-family: monospace;
                    margin: 2px 0;
                    selection-background-color: #000000;
                }
                QKeySequenceEdit:focus, QLineEdit:focus {
                    border: 2px solid #000000;
                }
                QPushButton {
                    background-color: #ffffff;
                    color: #000000;
                    border: 2px solid #dcdcdc;
                    border-radius: 6px;
                    padding: 6px 12px;
                    margin: 2px 0;
                }
                QPushButton:hover {
                    background-color: #e6e6e6;
                    border: 2px solid #000000;
                }
                QPushButton#primaryButton {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #000000, stop:1 #1a1a1a);
                    color: #ffffff;
                    border: none;
                    border-radius: 8px;
                    padding: 8px 14px;
                    font-weight: bold;
                    margin: 3px 0;
                }
                QPushButton#primaryButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1a1a1a, stop:1 #000000);
                }
            """)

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
