"""Logging configuration for interactive cherry-pick."""

import gzip
import logging
import shutil
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Deque, Optional


class CompressedRotatingFileHandler(logging.Handler):
    """Custom handler that rotates and compresses log files."""

    def __init__(
        self,
        base_path: Path,
        max_files: int = 32,
        max_size_mb: int = 10,
    ) -> None:
        """Initialize the handler."""
        super().__init__()
        self.base_path = base_path
        self.max_files = max_files
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.current_file: Optional[Path] = None
        self.current_handler: Optional[logging.FileHandler] = None
        
        # Ensure logs directory exists
        self.base_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize with current log file
        self._rotate_if_needed()

    def emit(self, record: logging.LogRecord) -> None:
        """Emit a record."""
        if not self.current_handler:
            self._rotate_if_needed()
        
        # Check if rotation is needed
        if self.current_file and self.current_file.exists():
            if self.current_file.stat().st_size > self.max_size_bytes:
                self._rotate_if_needed()
        
        if self.current_handler:
            self.current_handler.emit(record)

    def _rotate_if_needed(self) -> None:
        """Rotate log file if needed."""
        # Close current handler
        if self.current_handler:
            self.current_handler.close()
            self.current_handler = None
            
            # Compress the current file
            if self.current_file and self.current_file.exists():
                self._compress_file(self.current_file)
        
        # Clean up old files
        self._cleanup_old_files()
        
        # Create new log file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.current_file = self.base_path / f"icp_{timestamp}.log"
        self.current_handler = logging.FileHandler(self.current_file)
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        self.current_handler.setFormatter(formatter)

    def _compress_file(self, file_path: Path) -> None:
        """Compress a log file."""
        compressed_path = file_path.with_suffix(".log.gz")
        
        with open(file_path, "rb") as f_in:
            with gzip.open(compressed_path, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
        
        # Remove original file
        file_path.unlink()

    def _cleanup_old_files(self) -> None:
        """Remove old log files beyond max_files limit."""
        # Get all log files (both compressed and uncompressed)
        log_files = list(self.base_path.glob("icp_*.log")) + list(self.base_path.glob("icp_*.log.gz"))
        
        # Sort by modification time
        log_files.sort(key=lambda p: p.stat().st_mtime)
        
        # Remove oldest files if we exceed the limit
        while len(log_files) >= self.max_files:
            oldest = log_files.pop(0)
            oldest.unlink()

    def close(self) -> None:
        """Close the handler."""
        if self.current_handler:
            self.current_handler.close()
            if self.current_file and self.current_file.exists():
                self._compress_file(self.current_file)


def setup_logging(log_level: str = "INFO") -> logging.Logger:
    """Set up logging configuration."""
    # Create logger
    logger = logging.getLogger("icp")
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Remove existing handlers
    logger.handlers.clear()
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)  # Only warnings and above to console
    console_formatter = logging.Formatter("%(levelname)s: %(message)s")
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # File handler with rotation and compression
    log_dir = Path.home() / "scripts" / "github" / "interactive-cherry-pick" / "logs"
    file_handler = CompressedRotatingFileHandler(log_dir)
    file_handler.setLevel(logging.DEBUG)  # Everything to file
    logger.addHandler(file_handler)
    
    return logger


class TUILogHandler(logging.Handler):
    """Handler that stores recent log messages for TUI display."""
    
    def __init__(self, max_lines: int = 5) -> None:
        """Initialize the handler."""
        super().__init__()
        self.max_lines = max_lines
        self.log_lines: Deque[str] = deque(maxlen=max_lines)
        self.callbacks = []
    
    def emit(self, record: logging.LogRecord) -> None:
        """Emit a record."""
        # Format the message
        formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s", datefmt="%H:%M:%S")
        message = formatter.format(record)
        
        # Add to deque
        self.log_lines.append(message)
        
        # Notify callbacks
        for callback in self.callbacks:
            try:
                callback(message)
            except Exception:
                pass
    
    def get_recent_logs(self) -> list[str]:
        """Get recent log messages."""
        return list(self.log_lines)
    
    def add_callback(self, callback) -> None:
        """Add a callback to be notified on new logs."""
        self.callbacks.append(callback)
    
    def remove_callback(self, callback) -> None:
        """Remove a callback."""
        if callback in self.callbacks:
            self.callbacks.remove(callback)


# Global TUI handler instance
tui_handler = TUILogHandler()


def setup_logging(log_level: str = "INFO", enable_tui: bool = False) -> logging.Logger:
    """Set up logging configuration."""
    # Create logger
    logger = logging.getLogger("icp")
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Remove existing handlers
    logger.handlers.clear()
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)  # Only warnings and above to console
    console_formatter = logging.Formatter("%(levelname)s: %(message)s")
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # File handler with rotation and compression
    log_dir = Path.home() / "scripts" / "github" / "interactive-cherry-pick" / "logs"
    file_handler = CompressedRotatingFileHandler(log_dir)
    file_handler.setLevel(logging.DEBUG)  # Everything to file
    logger.addHandler(file_handler)
    
    # TUI handler if enabled
    if enable_tui:
        tui_handler.setLevel(logging.INFO)  # Info and above to TUI
        logger.addHandler(tui_handler)
    
    return logger


# Create default logger instance
logger = setup_logging()