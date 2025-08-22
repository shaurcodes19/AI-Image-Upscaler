# main.py

"""
Main entry point for the Real-ESRGAN Upscaler application.

This script initializes the PyQt5 application, creates the main window,
and starts the application's event loop.
"""

import os
import sys
import logging
import multiprocessing
from PyQt5.QtWidgets import QApplication
from ui.main_window import ESRGAN_GUI
from pathlib import Path

# Standard Python entry point. The code within this block will only run when
# the script is executed directly, not when it's imported as a module.
if __name__ == "__main__":
    # This will create an 'app.log' file in your project directory.
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] - %(message)s",
        handlers=[
            logging.FileHandler("app.log"),
            logging.StreamHandler(sys.stdout)  # Also print logs to the console
        ]
    )
    logging.info("Application starting up...")

    # --- Set Environment Variable (CRITICAL) ---
    # Set the environment variable for facexlib models at the earliest possible moment.
    # This prevents the library from downloading models to the user's home directory.
    script_dir = Path(__file__).parent
    models_path = str(script_dir / 'vendor' / 'gfpgan' / 'weights')
    os.environ['FACEXLIB_MODELS_PATH'] = models_path

    # Provides support for multiprocessing in frozen executables (e.g., created
    # by PyInstaller or cx_Freeze). This is crucial for preventing issues on
    # platforms like Windows where child processes might be spawned.
    multiprocessing.freeze_support()

    # --- Application Initialization ---
    # Create the core application instance, passing command-line arguments.
    app = QApplication(sys.argv)
    app.setApplicationName("Real-ESRGAN Upscaler")
    app.setApplicationVersion("2.0 - Responsive")

    # --- Main Window Creation ---
    # Instantiate the main GUI window from the ui module.
    window = ESRGAN_GUI()
    window.show()

    # --- Start Application ---
    # Enter the PyQt event loop. The application will wait for user interaction
    # (e.g., clicks, key presses) until the main window is closed.
    # sys.exit() ensures a clean application exit.
    sys.exit(app.exec_())