# ui/comparison_widget.py

"""
Defines a custom PyQt widget for side-by-side image comparison with a draggable slider.

This module contains two main classes:
- ComparisonItem: A QGraphicsObject that handles the actual drawing of the
  'before' and 'after' images, clipped by a divider.
- ComparisonSlider: A QGraphicsView that hosts the ComparisonItem, manages
  user interactions (dragging, zooming), and handles image loading and scaling.
"""

import os
import time
from PyQt5.QtWidgets import QGraphicsView, QGraphicsScene, QGraphicsObject, QSizePolicy
from PyQt5.QtCore import Qt, QRectF, QTimer, pyqtSignal
from PyQt5.QtGui import QPixmap, QPainter, QPen, QColor


# =============================================================================
# Graphics Item for Image Comparison
# =============================================================================

class ComparisonItem(QGraphicsObject):
    """
    A custom QGraphicsObject responsible for painting the before and after images.
    The 'after' image is clipped based on the position of a vertical divider.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.before_pixmap = QPixmap()
        self.after_pixmap = QPixmap()
        self.divider_x = 0
        self._bounding_rect = QRectF()

    def set_before(self, pixmap):
        """Sets the 'before' image pixmap and updates the item's geometry."""
        self.before_pixmap = pixmap
        if not pixmap.isNull():
            self._bounding_rect = QRectF(pixmap.rect())
        # Notify the graphics system that the geometry is about to change.
        self.prepareGeometryChange()
        self.update()

    def set_after(self, pixmap):
        """Sets the 'after' image pixmap."""
        self.after_pixmap = pixmap
        self.update()

    def set_divider(self, x_pos):
        """
        Sets the horizontal position of the divider line that separates the
        'before' and 'after' images.
        """
        if self.divider_x != x_pos:
            self.divider_x = x_pos
            self.update()

    def boundingRect(self):
        """Returns the bounding rectangle of the item, based on the 'before' image."""
        return self._bounding_rect

    def paint(self, painter, option, widget):
        """
        Handles the custom painting logic for the comparison view.
        It draws the 'before' image fully, then draws the 'after' image
        clipped to the right of the divider.
        """
        # 1. Draw the base 'before' image.
        if not self.before_pixmap.isNull():
            painter.drawPixmap(self.boundingRect().topLeft(), self.before_pixmap)

        # 2. Draw the 'after' image, but only in a clipped region.
        if not self.after_pixmap.isNull():
            painter.save()
            # Define the rectangular area to the right of the divider.
            clip_rect = QRectF(
                self.divider_x, 0,
                self.boundingRect().width() - self.divider_x, self.boundingRect().height()
            )
            painter.setClipRect(clip_rect)
            # Draw the 'after' image; only the part within the clip rect will be visible.
            painter.drawPixmap(self.boundingRect().topLeft(), self.after_pixmap)
            painter.restore()


# =============================================================================
# Main Comparison View Widget
# =============================================================================

class ComparisonSlider(QGraphicsView):
    """
    A QGraphicsView that provides an interactive image comparison slider with
    smooth dragging, zooming, and animated transitions.
    """
    # Emits the zoom factor
    zoom_changed = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)

        # The graphics item that will render the images.
        self.comparison_item = ComparisonItem()
        self.scene.addItem(self.comparison_item)

        # Store original, full-resolution pixmaps to maintain quality on resize/zoom.
        self.original_before_pixmap = QPixmap()
        self.original_after_pixmap = QPixmap()

        self.divider_x = 0  # Current on-screen divider position.
        self.target_divider_x = 0  # Target position for smooth animation.
        self.dragging = False
        self.has_after_image = False
        self.zoom_factor = 1.0

        # Timer for smooth animation of the divider line.
        self.smooth_timer = QTimer(self)
        self.smooth_timer.timeout.connect(self.smooth_move)
        self.smooth_timer.start(16)  # ~60 FPS update interval.

        # --- UI and Style Configuration ---
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.NoDrag)  # We handle dragging manually.
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(400, 300)

    def set_before_image(self, image_path):
        """Loads the initial 'before' image."""
        self.has_after_image = False
        self.original_before_pixmap = QPixmap(image_path)
        if self.original_before_pixmap.isNull():
            return False

        self.original_after_pixmap = QPixmap()  # Clear any previous 'after' image.
        self._update_pixmaps_for_display()
        # Reset divider to the start.
        self.divider_x = self.target_divider_x = 0
        self.comparison_item.set_divider(self.divider_x)
        return True

    def set_after_image(self, image_path):
        """
        Loads the 'after' image, retrying several times to handle potential
        delays in file writing from the upscaling process.
        """
        max_attempts = 15
        delay = 0.1  # Initial delay in seconds.

        for _ in range(max_attempts):
            try:
                # Check for file existence and a minimum reasonable size.
                if os.path.exists(image_path) and os.path.getsize(image_path) > 1024:
                    pixmap = QPixmap(image_path)
                    if not pixmap.isNull():
                        self.original_after_pixmap = pixmap
                        self._update_pixmaps_for_display()
                        self.has_after_image = True
                        # Animate the divider to the center upon loading.
                        self.target_divider_x = self.sceneRect().width() / 2
                        return True
            except Exception:
                # Ignore errors during polling (e.g., file access conflicts).
                pass
            # Wait before the next attempt, with an increasing backoff.
            time.sleep(delay)
            delay = min(delay * 1.2, 1.0)  # Exponential backoff up to 1 second.

        return False  # Failed to load after all attempts.

    def _update_pixmaps_for_display(self):
        """
        Rescales the original pixmaps to fit the current view and zoom level.
        This is called on resize, zoom, or when new images are loaded.
        """
        if self.original_before_pixmap.isNull():
            self.comparison_item.set_before(QPixmap())
            self.comparison_item.set_after(QPixmap())
            return

        # Calculate the target size based on the viewport and zoom factor.
        target_size = self.viewport().rect().size() * self.zoom_factor

        # Scale and set the 'before' pixmap.
        scaled_before = self.original_before_pixmap.scaled(
            target_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.comparison_item.set_before(scaled_before)

        # Scale and set the 'after' pixmap if it exists.
        if not self.original_after_pixmap.isNull():
            scaled_after = self.original_after_pixmap.scaled(
                target_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.comparison_item.set_after(scaled_after)
        else:
            self.comparison_item.set_after(QPixmap())

        # Update the scene's bounding rectangle to match the new pixmap size.
        self.setSceneRect(self.comparison_item.boundingRect())

    def drawForeground(self, painter, rect):
        """Draws the divider line and handle on top of the images."""
        if self.has_after_image:
            pen = QPen(QColor(0, 210, 106), 3)
            painter.setPen(pen)
            painter.setBrush(QColor(0, 210, 106))

            # Draw the vertical divider line.
            x = int(self.divider_x)
            painter.drawLine(x, 0, x, int(self.sceneRect().height()))

            # Draw the draggable handle in the middle of the line.
            handle_y = self.sceneRect().height() / 2
            painter.drawRect(int(x - 10), int(handle_y - 20), 20, 40)

    def smooth_move(self):
        """
        Called by a QTimer to animate the divider towards its target position,
        creating a smooth sliding effect.
        """
        if self.has_after_image and abs(self.divider_x - self.target_divider_x) > 0.1:
            # Move the divider a fraction of the remaining distance each frame.
            self.divider_x += (self.target_divider_x - self.divider_x) * 0.2
            self.comparison_item.set_divider(self.divider_x)
            self.viewport().update()  # Trigger a repaint of the foreground.

    # --- Event Handlers ---

    def resizeEvent(self, event):
        """Handles widget resize events by updating the displayed pixmaps."""
        super().resizeEvent(event)
        self._update_pixmaps_for_display()

    def mousePressEvent(self, event):
        """Initiates dragging if the click is near the divider handle."""
        if self.has_after_image:
            scene_pos = self.mapToScene(event.pos())
            # Check if the click is within a 20px tolerance of the divider.
            if abs(scene_pos.x() - self.divider_x) < 20:
                self.dragging = True
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        """Updates the target divider position when dragging."""
        if self.dragging:
            scene_pos = self.mapToScene(event.pos())
            # Clamp the target position within the image bounds.
            self.target_divider_x = max(0, min(scene_pos.x(), self.sceneRect().width()))
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        """Stops the dragging operation."""
        self.dragging = False
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        """Handles mouse wheel events for zooming (requires Ctrl key)."""
        if event.modifiers() & Qt.ControlModifier:
            delta = event.angleDelta().y()
            zoom_factor = 1.2 if delta > 0 else 1 / 1.2
            new_zoom = max(0.1, min(5.0, self.zoom_factor * zoom_factor))
            self.set_zoom(new_zoom)
            event.accept()
        else:
            super().wheelEvent(event)

    def set_zoom(self, factor):
        """Sets the zoom factor and updates the display."""
        self.zoom_factor = factor
        self._update_pixmaps_for_display()
        self.zoom_changed.emit(factor)

    def reset_zoom(self):
        """Resets the zoom level to 100%."""
        self.set_zoom(1.0)
