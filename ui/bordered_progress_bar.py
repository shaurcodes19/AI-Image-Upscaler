# ui/bordered_progress_bar.py

"""
A custom QProgressBar widget with bordered text for enhanced visibility.

This module defines a custom QProgressBar class, BorderedTextProgressBar,
designed to improve text readability, especially in complex QSS themes.
The standard QProgressBar can have a text color that clashes with the
background color of the progress chunk, making the percentage text hard
to read. This custom widget solves this by drawing a colored outline or
"border" around the text, ensuring it is always legible regardless of
the progress bar's fill level or color.
"""

from PyQt5.QtWidgets import QProgressBar
from PyQt5.QtGui import QPainter, QColor, QFont, QPen, QFontMetrics
from PyQt5.QtCore import Qt


class BorderedTextProgressBar(QProgressBar):
    def __init__(self, parent=None):
        """
        Initializes the custom progress bar.

        Args:
            parent (QWidget): The parent widget of this progress bar.
        """
        super().__init__(parent)
        # Default colors for the text and its border.
        self.border_color = QColor(0, 0, 0)  # Black border by default
        self.text_color = QColor(255, 255, 255)  # White text by default

    def set_text_colors(self, text_color, border_color):
        """
        Sets the text and border colors for the progress text.

        Args:
            text_color (QColor or str): The color for the main text.
            border_color (QColor or str): The color for the text border/outline.
        """
        self.text_color = QColor(text_color)
        self.border_color = QColor(border_color)
        self.update()  # Trigger a repaint to apply the new colors.

    def paintEvent(self, event):
        """
        Overrides the standard paint event to draw the progress bar and then
        custom bordered text on top.

        Args:
            event (QPaintEvent): The paint event object.
        """
        # First, draw the normal progress bar (background and chunk).
        # This calls the base class's implementation to render the bar's visuals
        # based on the applied stylesheet.
        super().paintEvent(event)

        # Now draw our custom bordered text on top.
        painter = QPainter(self)
        # Enable anti-aliasing for smoother lines and text rendering.
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)

        # Set up the font for the text. Match the size and style defined in your QSS.
        font = QFont("Segoe UI", 8, QFont.Bold)
        painter.setFont(font)

        # Get the progress text (e.g., "45%"). The text is managed by QProgressBar.
        text = self.text()
        if not text:
            return  # If there's no text, we don't need to draw anything.

        # Calculate the position to center the text horizontally and vertically
        # within the progress bar widget's rectangle.
        rect = self.rect()
        fm = QFontMetrics(font)
        text_width = fm.horizontalAdvance(text)
        text_height = fm.height()

        # Center the text.
        x = (rect.width() - text_width) // 2
        y = (rect.height() + fm.ascent()) // 2

        # Draw the text border (outline effect).
        # We achieve this by drawing the border color text multiple times
        # with small offsets around the main position. This creates a bold outline.
        painter.setPen(QPen(self.border_color, 1))
        # Define the offsets for the outline (8 directions around the center).
        border_offsets = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]

        for dx, dy in border_offsets:
            painter.drawText(x + dx, y + dy, text)

        # Draw the main text on top of the border.
        painter.setPen(QPen(self.text_color, 1))
        painter.drawText(x, y, text)

        painter.end()