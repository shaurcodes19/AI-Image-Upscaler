# core/upscale_worker.py

"""
Defines the QThread worker for handling the image upscaling process.

This module contains the UpscaleThread class, which runs the time-intensive
Real-ESRGAN inference in a separate thread. This prevents the main GUI from
freezing and allows for real-time progress updates to be sent back to the UI.
"""

import os
import time
import sys
import re
import threading
import queue
from io import StringIO
from PyQt5.QtCore import QThread, pyqtSignal
from pathlib import Path
from vendor.Real_ESRGAN.inference_realesrgan import run_upscaling
from utils import ErrorHandler


class ProgressCapture:
    """Custom stdout capture that monitors tile progress and emits updates."""

    def __init__(self, original_stdout, progress_queue, start_progress, end_progress):
        self.original_stdout = original_stdout
        self.progress_queue = progress_queue
        self.start_progress = start_progress
        self.end_progress = end_progress

    def write(self, text):
        # Write to original stdout so console output is still visible
        self.original_stdout.write(text)
        self.original_stdout.flush()

        # Parse tile progress from output like "Tile 26/96"
        match = re.search(r'Tile (\d+)/(\d+)', text)
        if match:
            current = int(match.group(1))
            total = int(match.group(2))
            if total > 0:
                # Calculate tile progress (0-100%)
                tile_progress = (current / total) * 100
                # Map to the range between start_progress and end_progress
                actual_progress = self.start_progress + (tile_progress / 100) * (
                            self.end_progress - self.start_progress)
                self.progress_queue.put(int(actual_progress))

    def flush(self):
        self.original_stdout.flush()


class UpscaleThread(QThread):
    """
    A QThread that executes a batch of image upscaling tasks in the background.

    Signals:
        progress (pyqtSignal[int]): Emits the current overall progress percentage (0-100).
        status_update (pyqtSignal[str]): Emits real-time status messages for the UI.
        image_completed (pyqtSignal[str, str]): Emits after each single image is successfully processed.
            - str: The absolute path to the original input file.
            - str: The absolute path to the newly created output file.
        finished (pyqtSignal[bool, str]): Emits upon completion of the entire batch.
            - bool: True for success/cancelled, False for critical failure.
            - str: A final summary message.
    """
    # --- Signals for UI communication ---
    progress = pyqtSignal(int)
    status_update = pyqtSignal(str)
    image_completed = pyqtSignal(str, str)
    finished = pyqtSignal(bool, str)

    def __init__(self, input_paths, scale, output_folder, parameters=None):
        """
        Initializes the worker thread with all necessary parameters for upscaling.

        Args:
            input_paths (list[str]): A list of absolute paths to the source images.
            scale (int): The upscaling factor (e.g., 2, 4, or 8).
            output_folder (str): The directory to save the upscaled images.
            parameters (dict, optional): A dictionary of additional parameters.
        """
        super().__init__()
        self.input_paths = input_paths
        self.scale = scale
        self.output_folder = output_folder
        self.parameters = parameters or {}
        self.start_time = None
        self._is_cancelled = False

    def run(self):
        """
        The core worker method. It iterates through the list of input paths,
        upscaling each one and emitting a signal upon each completion.
        """
        self.start_time = time.time()
        total_files = len(self.input_paths)

        try:
            # --- Ensure Environment Variables Are Set ---
            script_dir = Path(__file__).parent.parent
            gfpgan_weights_path = str(script_dir / 'vendor' / 'gfpgan' / 'weights')
            real_esrgan_path = str(script_dir / 'vendor' / 'Real_ESRGAN')
            os.environ['FACEXLIB_MODELS_PATH'] = gfpgan_weights_path
            os.environ['GFPGAN_MODELS_PATH'] = gfpgan_weights_path
            os.environ['REALESRGAN_MODELS_PATH'] = real_esrgan_path
            os.environ['BASICSR_JIT'] = 'True'

            for i, input_path in enumerate(self.input_paths):
                if self._is_cancelled:
                    break

                current_filename = Path(input_path).name
                self.status_update.emit(f"Processing {i + 1}/{total_files}: {current_filename}")

                # Reset progress to 0 for each new file
                self.progress.emit(0)

                # Process the file with real-time progress tracking
                output_path = self._process_single_image(input_path)

                if output_path and os.path.exists(output_path):
                    # Show 100% completion for this file
                    self.progress.emit(100)
                    time.sleep(0.1)  # Brief pause to show completion

                    # Emit the signal for this completed image
                    self.image_completed.emit(input_path, output_path)
                else:
                    print(f"Warning: Failed to process {current_filename}. Skipping.")

            # --- Signal Finish ---
            total_time = time.time() - self.start_time
            if self._is_cancelled:
                message = f"Batch processing cancelled after {total_time:.1f}s."
            else:
                message = f"Processed {total_files} files in {total_time:.1f}s."
            self.finished.emit(True, message)

        except Exception as e:
            # --- Signal Failure ---
            print(f"A critical error occurred in the upscale thread: {e}")
            error_info = ErrorHandler.get_user_friendly_error(e)
            error_message = f"{error_info['title']}: {error_info['message']}"
            self.finished.emit(False, error_message)

    def _process_single_image(self, input_path):
        """
        Handles the upscaling logic for a single image file with real-time progress tracking.

        Args:
            input_path (str): The absolute path to the image to process.

        Returns:
            str or None: The path to the output file on success, otherwise None.
        """
        final_suffix = f"_out({int(self.scale)}x)"

        if self.scale == 8:
            # Two-step process for 8x scaling
            # Step 1: 4x scaling (progress 0-50%)
            intermediate_path = self._run_with_progress_tracking(
                input_path=input_path,
                output_folder=self.output_folder,
                model_name='RealESRGAN_x4plus',
                outscale=4,
                suffix='_temp_4x',
                start_progress=0,
                end_progress=50
            )

            if not intermediate_path:
                return None

            # Step 2: 2x scaling on the 4x result (progress 50-100%)
            messy_output_path = self._run_with_progress_tracking(
                input_path=intermediate_path,
                output_folder=self.output_folder,
                model_name='RealESRGAN_x2plus',
                outscale=2,
                suffix=final_suffix,
                start_progress=50,
                end_progress=100
            )

            # Clean up intermediate file
            try:
                os.remove(intermediate_path)
            except OSError:
                pass

            if not messy_output_path:
                return None

            # Fix the filename for the final output
            p = Path(input_path)
            correct_filename = f"{p.stem}{final_suffix}{p.suffix}"
            output_path = str(Path(self.output_folder) / correct_filename)
            os.rename(messy_output_path, output_path)
            return output_path

        else:
            # Single-step process for 2x or 4x scaling (progress 0-100%)
            model_name = 'RealESRGAN_x2plus' if self.scale == 2 else 'RealESRGAN_x4plus'
            return self._run_with_progress_tracking(
                input_path=input_path,
                output_folder=self.output_folder,
                model_name=model_name,
                outscale=self.scale,
                suffix=final_suffix,
                start_progress=0,
                end_progress=100
            )

    def _run_with_progress_tracking(self, input_path, output_folder, model_name, outscale, suffix, start_progress,
                                    end_progress):
        """
        Runs upscaling with real-time progress tracking by monitoring console output.

        Args:
            input_path (str): Path to input image
            output_folder (str): Output directory
            model_name (str): Name of the AI model to use
            outscale (int): Scaling factor
            suffix (str): Suffix for output filename
            start_progress (int): Starting progress percentage (0-100)
            end_progress (int): Ending progress percentage (0-100)

        Returns:
            str or None: Path to output file on success, None on failure
        """
        try:
            result_queue = queue.Queue()
            progress_queue = queue.Queue()

            def upscaling_thread():
                """Thread function that runs the actual upscaling with captured output."""
                try:
                    # Store original stdout
                    original_stdout = sys.stdout

                    # Replace stdout with our custom capture class
                    sys.stdout = ProgressCapture(original_stdout, progress_queue, start_progress, end_progress)

                    try:
                        # Run the actual upscaling
                        result = run_upscaling(
                            input_path=input_path,
                            output_folder=output_folder,
                            model_name=model_name,
                            outscale=outscale,
                            face_enhance=self.parameters.get('face_enhance', False),
                            tile=self.parameters.get('tile_size', 0),
                            suffix=suffix
                        )
                        result_queue.put(result)

                    finally:
                        # Always restore original stdout
                        sys.stdout = original_stdout

                except Exception as e:
                    result_queue.put(None)
                    print(f"Error in upscaling thread: {e}")

            # Start the upscaling in a separate thread
            thread = threading.Thread(target=upscaling_thread)
            thread.start()

            # Monitor progress while the thread is running
            while thread.is_alive():
                try:
                    # Check for progress updates (non-blocking)
                    progress = progress_queue.get_nowait()
                    if not self._is_cancelled:
                        self.progress.emit(progress)
                except queue.Empty:
                    pass

                # Small sleep to prevent busy waiting
                time.sleep(0.05)

                # Check if operation was cancelled
                if self._is_cancelled:
                    break

            # Wait for thread to complete
            thread.join()

            # Get the result
            try:
                result = result_queue.get_nowait()
                return result
            except queue.Empty:
                return None

        except Exception as e:
            print(f"Error in progress tracking: {e}")
            # Fallback to original method without progress tracking
            return run_upscaling(
                input_path=input_path,
                output_folder=output_folder,
                model_name=model_name,
                outscale=outscale,
                face_enhance=self.parameters.get('face_enhance', False),
                tile=self.parameters.get('tile_size', 0),
                suffix=suffix
            )

    def cancel(self):
        """Signals the worker thread to stop processing after the current file."""
        self.status_update.emit("Cancelling...")
        self._is_cancelled = True
