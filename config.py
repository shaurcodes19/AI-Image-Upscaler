# config.py

"""
Manages application settings using PyQt's QSettings.

This module provides a centralized class, AppSettings, for handling persistent
application data such as user preferences, window state, and history. QSettings
provides a platform-independent way to store this data in a system-appropriate
location (e.g., the Windows registry, macOS .plist files, or Linux .ini files).
"""

from pathlib import Path
from PyQt5.QtCore import QSettings
import json


# =============================================================================
# Settings Management
# =============================================================================

class AppSettings:
    """
    A wrapper around QSettings to provide strongly-typed access to all
    application settings.
    """
    def __init__(self):
        """
        Initializes the QSettings object with the organization and application names.
        This ensures settings are stored in a unique, dedicated location.
        """
        self.settings = QSettings("RealESRGAN", "ImageUpscaler")

    # --- Recent Files ---

    def get_recent_files(self):
        """
        Retrieves the list of recently opened file paths.

        Returns:
            list[str]: A list of file paths, or an empty list if none are stored.
        """
        return self.settings.value("recent_files", [])

    def add_recent_file(self, filepath):
        """
        Adds a file path to the top of the recent files list.

        If the path already exists, it is moved to the top. The list is
        capped at a maximum of 10 entries.

        Args:
            filepath (str): The absolute path of the file to add.
        """
        recent = self.get_recent_files()
        # Prevent duplicates by removing the existing entry if present.
        if filepath in recent:
            recent.remove(filepath)
        # Add the new path to the beginning of the list.
        recent.insert(0, filepath)
        # Trim the list to the desired maximum size.
        recent = recent[:10]
        self.settings.setValue("recent_files", recent)

    # --- Output Folder ---

    def get_output_folder(self):
        """
        Retrieves the last used output folder path.

        Returns:
            str: The stored output folder path, or a default 'results' subfolder
                 if no path is set.
        """
        # Define a sensible default path within the application's directory.
        default_path = str(Path(__file__).parent / "results")
        return self.settings.value("output_folder", default_path)

    def set_output_folder(self, folder):
        """
        Stores the specified output folder path.

        Args:
            folder (str): The absolute path of the folder to save.
        """
        self.settings.setValue("output_folder", folder)

    # --- Keyboard Shortcuts ---

    def get_shortcuts(self):
        """
        Retrieves the user-defined keyboard shortcuts from settings.

        Returns:
            dict or None: A dictionary of shortcuts, or None if not set.
        """
        # Shortcuts are stored as a JSON string, so we need to parse it.
        shortcuts_str = self.settings.value("shortcuts", None)
        if shortcuts_str:
            return json.loads(shortcuts_str)
        return None

    def set_shortcuts(self, shortcuts):
        """
        Stores the keyboard shortcuts dictionary as a JSON string.

        Args:
            shortcuts (dict): The dictionary of shortcuts to save.
        """
        # Convert the dictionary to a JSON string before saving.
        shortcuts_str = json.dumps(shortcuts)
        self.settings.setValue("shortcuts", shortcuts_str)

    # --- Window Geometry ---

    def get_window_geometry(self):
        """
        Retrieves the stored geometry (size and position) of the main window.

        Returns:
            QByteArray or None: The stored geometry data, or None if not set.
        """
        return self.settings.value("window_geometry", None)

    def set_window_geometry(self, geometry):
        """
        Stores the geometry of the main window.

        Args:
            geometry (QByteArray): The window's geometry data, typically from
                                   `self.saveGeometry()`.
        """
        self.settings.setValue("window_geometry", geometry)

    # --- UI Settings ---

    def get_ui_settings(self):
        """
        Retrieves the UI settings dictionary from a JSON string.
        Returns a dictionary with default values if not set.
        """
        settings_str = self.settings.value("ui_settings", None)
        if settings_str:
            return json.loads(settings_str)
        else:
            # Return a default dictionary if no settings are saved yet
            return {
                "upscale_factor": "4",
                "quality_preset": "balanced",
                "tile_size": 256,
                "denoise_level": 0,
                "face_enhance": False
            }

    def set_ui_settings(self, settings_dict):
        """
        Stores the UI settings dictionary as a JSON string.
        """
        settings_str = json.dumps(settings_dict, indent=4)
        self.settings.setValue("ui_settings", settings_str)

    # --- Retrieve Last Path of File Upload ---

    def get_last_image_folder(self):
        """Retrieves the last used folder for opening images."""
        # Default to the user's home directory if no path is set
        return self.settings.value("last_image_folder", str(Path.home()))

    def set_last_image_folder(self, folder):
        """Stores the last used folder for opening images."""
        self.settings.setValue("last_image_folder", folder)
