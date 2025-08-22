# ui/performance_monitor.py

"""
Defines a QThread for monitoring system performance metrics like CPU,
memory, and GPU usage.

This module provides a PerformanceMonitor class that runs in a separate thread
to periodically collect system stats without blocking the main UI. It gracefully
handles cases where optional monitoring libraries (psutil, GPUtil) are not
installed.
"""

from PyQt5.QtCore import QThread, pyqtSignal

# =============================================================================
# Optional Library Imports
# =============================================================================

# Attempt to import psutil for CPU and RAM monitoring.
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    print("Note: 'psutil' library not found. CPU/Memory monitoring will be disabled.")

# Attempt to import GPUtil for GPU monitoring.
try:
    import GPUtil
    GPUTIL_AVAILABLE = True
except ImportError:
    GPUTIL_AVAILABLE = False
    print("Note: 'GPUtil' library not found. GPU monitoring will be disabled.")


# =============================================================================
# Performance Monitor Thread
# =============================================================================

class PerformanceMonitor(QThread):
    """
    A background thread that periodically polls and emits system performance stats.

    Signals:
        stats_updated (pyqtSignal[dict]): Emits a dictionary containing the latest
                                          performance stats (cpu, memory, gpu_memory,
                                          gpu_util).
    """
    stats_updated = pyqtSignal(dict)

    def __init__(self):
        """Initializes the performance monitor thread."""
        super().__init__()
        self.monitoring = False

    def run(self):
        """
        The main loop for the monitoring thread.
        Continuously collects and emits stats while monitoring is active.
        """
        while self.monitoring:
            try:
                stats = {"cpu": 0, "memory": 0, "gpu_memory": 0, "gpu_util": 0}

                # Collect CPU and Memory stats if psutil is available.
                if PSUTIL_AVAILABLE:
                    stats["cpu"] = psutil.cpu_percent(interval=1)
                    stats["memory"] = psutil.virtual_memory().percent

                # Collect GPU stats if GPUtil is available.
                if GPUTIL_AVAILABLE:
                    try:
                        gpus = GPUtil.getGPUs()
                        if gpus:
                            # Assume the first GPU is the one being used.
                            gpu = gpus[0]
                            stats["gpu_memory"] = gpu.memoryUtil * 100
                            stats["gpu_util"] = gpu.load * 100
                    except Exception as e:
                        # Log GPU-specific errors but don't stop the monitor.
                        print(f"Could not retrieve GPU stats: {e}")

                # Emit the collected data to the main UI thread.
                self.stats_updated.emit(stats)
                # Wait for 2 seconds before the next update.
                self.msleep(2000)

            except Exception as e:
                # Catch any other unexpected errors in the loop.
                print(f"An error occurred in the performance monitor: {e}")
                self.msleep(5000) # Wait longer after an error.

    def start_monitoring(self):
        """
        Starts the monitoring thread if any of the required libraries are available.
        """
        if PSUTIL_AVAILABLE or GPUTIL_AVAILABLE:
            self.monitoring = True
            self.start()
        else:
            print("Monitoring cannot start: required libraries are missing.")

    def stop_monitoring(self):
        """
        Stops the monitoring thread gracefully.
        """
        self.monitoring = False
        if self.isRunning():
            self.quit()  # Request the event loop to exit.
            self.wait()  # Wait for the thread to finish completely.
