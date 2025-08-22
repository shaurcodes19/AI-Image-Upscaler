# utils.py

"""
A collection of utility functions and classes for the Real-ESRGAN Upscaler application.

This module provides helper functions for:
- Handling file paths for PyInstaller executables.
- Validating user-selected image files.
- Detecting the system's color theme (light/dark).
- Performing color calculations.
- Translating technical errors into user-friendly messages.
"""

import os
import sys
import logging
import traceback
from pathlib import Path
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QPalette

# =============================================================================
# PyInstaller Helper
# =============================================================================

def resource_path(relative_path):
    """
    Get the absolute path to a resource, ensuring compatibility with both
    development environments and PyInstaller executables.

    When an application is bundled by PyInstaller, it unpacks resources to a
    temporary folder and stores the path in the `sys._MEIPASS` attribute. This
    function checks for that attribute and constructs the correct path.

    Args:
        relative_path (str): The path to the resource relative to the project root.

    Returns:
        str: The absolute path to the resource.
    """
    try:
        # Path for the PyInstaller temporary folder
        base_path = sys._MEIPASS
    except AttributeError:
        # Path for the development environment (local directory)
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)


# =============================================================================
# File Validation Helper
# =============================================================================

def validate_image_file(filepath):
    """
    Validates an image file based on its existence, extension, and size.

    Args:
        filepath (str): The full path to the image file.

    Returns:
        tuple[bool, str]: A tuple containing a boolean indicating validity
                          and a string message describing the status.
    """
    if not filepath:
        return False, "No file selected. Please choose an image."

    path = Path(filepath)

    if not path.exists():
        return False, "File does not exist at the specified path."

    # A set of common, valid image file extensions.
    valid_extensions = {'.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tiff', '.webp'}
    if path.suffix.lower() not in valid_extensions:
        return False, f"Unsupported file format: '{path.suffix}'."

    try:
        # Check file size to prevent issues with extremely large images.
        size_mb = path.stat().st_size / (1024 * 1024)
        max_size_mb = 500
        if size_mb > max_size_mb:
            return False, f"File is too large: {size_mb:.1f}MB (max {max_size_mb}MB)."

        return True, f"Valid image selected ({size_mb:.1f}MB)."

    except Exception as e:
        # Catch potential file system errors (e.g., permission issues).
        return False, f"An error occurred while accessing the file: {e}"


# =============================================================================
# System Theme Detection
# =============================================================================

def get_system_theme():
    """
    Detects if the operating system is using a light or dark theme.

    It first attempts to use the Windows registry for a reliable result on that
    platform. As a fallback for other systems (or if the registry check fails),
    it inspects the application's default window color.

    Returns:
        str: 'dark' or 'light'.
    """
    # --- Windows-specific theme detection ---
    try:
        if sys.platform == "win32":
            import winreg
            registry = winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER)
            key_path = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Themes\Personalize'
            key = winreg.OpenKey(registry, key_path)
            # A value of 0 means dark theme, 1 means light theme.
            value, _ = winreg.QueryValueEx(key, 'AppsUseLightTheme')
            winreg.CloseKey(key)
            return 'light' if value == 1 else 'dark'
    except Exception:
        # Fallback if registry access fails or not on Windows.
        pass

    # --- Fallback theme detection using Qt's palette ---
    # This method is less reliable but works cross-platform.
    palette = QApplication.instance().palette()
    window_color = palette.color(QPalette.Window)
    # A window color with low lightness is assumed to be a dark theme.
    return 'dark' if window_color.lightness() < 128 else 'light'


# =============================================================================
# Stylesheet Loader
# =============================================================================

def load_stylesheet(filename):
    """
    Loads and returns the content of a QSS file from the 'styles' directory.

    Args:
        filename (str): The name of the .qss file to load (e.g., "dark.qss").

    Returns:
        str: The content of the stylesheet file, or an empty string if not found.
    """
    # Use resource_path to ensure it works in development and after bundling
    stylesheet_path = resource_path(f"styles/{filename}")
    try:
        with open(stylesheet_path, "r") as f:
            return f.read()
    except FileNotFoundError:
        print(f"Error: Stylesheet not found at '{stylesheet_path}'")
        return ""  # Fallback to an empty string


# =============================================================================
# Color Interpolation
# =============================================================================

def interpolate_color(start_color, end_color, progress):
    """
    Linearly interpolates between two RGB colors.

    Args:
        start_color (tuple[int, int, int]): The starting RGB color.
        end_color (tuple[int, int, int]): The ending RGB color.
        progress (float): A value between 0.0 and 1.0 representing the
                          interpolation progress.

    Returns:
        tuple[int, int, int]: The calculated intermediate RGB color.
    """

    r = int(start_color[0] + (end_color[0] - start_color[0]) * progress)
    g = int(start_color[1] + (end_color[1] - start_color[1]) * progress)
    b = int(start_color[2] + (end_color[2] - start_color[2]) * progress)
    return (r, g, b)


# =============================================================================
# Error Handling
# =============================================================================

class ErrorHandler:
    """
    A static class to log technical errors and convert them into
    user-friendly formats.
    """

    @staticmethod
    def get_user_friendly_error(exception_obj):
        """
        Logs the full traceback of an exception and then analyzes the error
        string to return a structured, user-friendly message.

        Args:
            exception_obj (Exception): The raw exception object from a try...except block.

        Returns:
            dict: A dictionary containing 'title', 'message', and 'suggestions'.
        """
        # Step 1: Log the detailed, technical error to the app.log file.
        error_msg = str(exception_obj)
        detailed_traceback = traceback.format_exc()
        logging.error(f"An exception occurred: {error_msg}\nTraceback:\n{detailed_traceback}")

        # Step 2: Analyze the error message to generate a simple, helpful UI message.
        error_lower = error_msg.lower()

        if any(keyword in error_lower for keyword in ["cuda", "out of memory", "allocation failed"]):
            return {
                "title": "GPU Memory Error",
                "message": "The application ran out of GPU memory while processing the image.",
                "suggestions": [
                    "Process a smaller image or reduce the resolution.",
                    "Switch to CPU processing mode in the settings.",
                    "Lower the 'tile size' in advanced settings.",
                    "Close other applications that use the GPU (e.g., games, video editors)."
                ]
            }
        elif "file not found" in error_lower or "no such file" in error_lower:
            return {
                "title": "File Not Found",
                "message": "The selected image file could not be found. It may have been moved or deleted.",
                "suggestions": [
                    "Verify that the file still exists at the original location.",
                    "Ensure you have the necessary permissions to read the file.",
                    "Try selecting the file again."
                ]
            }
        elif "permission denied" in error_lower:
            return {
                "title": "Permission Denied",
                "message": "The application does not have permission to read the input file or write to the output folder.",
                "suggestions": [
                    "Check the read/write permissions for the selected folders.",
                    "Try running the application with administrator privileges.",
                    "Choose a different output location, like your Desktop or Documents folder."
                ]
            }
        elif "timeout" in error_lower:
            return {
                "title": "Processing Timeout",
                "message": "The upscaling process took too long to complete and was stopped.",
                "suggestions": [
                    "Try processing a smaller image.",
                    "Use a faster model or quality preset.",
                    "Increase the processing timeout value in the settings."
                ]
            }
        else:
            # A generic fallback for any other unrecognized errors.
            return {
                "title": "An Unexpected Error Occurred",
                "message": f"A technical error was encountered: {error_msg}",
                "suggestions": [
                    "Please check the application logs for more details.",
                    "Try restarting the application and processing the image again.",
                    "If the issue persists, consider reporting it with the error details."
                ]
            }
