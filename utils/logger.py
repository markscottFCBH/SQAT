"""
Logger utility for the Audio Quality Analysis Tool
Provides logging functionality with PyQt5 signal support
"""

import logging
import sys
from datetime import datetime
from PyQt5.QtCore import QObject, pyqtSignal

class Logger(QObject):
    """Logger class with PyQt5 signal support for real-time log display"""
    
    log_signal = pyqtSignal(str)
    
    def __init__(self, log_level=logging.INFO):
        super().__init__()
        self.setup_logging(log_level)
        
    def setup_logging(self, log_level):
        """Setup logging configuration"""
        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%H:%M:%S'
        )
        
        # Create console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        
        # Create file handler
        file_handler = logging.FileHandler('audio_qa.log')
        file_handler.setFormatter(formatter)
        
        # Setup logger
        self.logger = logging.getLogger('AudioQA')
        self.logger.setLevel(log_level)
        self.logger.addHandler(console_handler)
        self.logger.addHandler(file_handler)
        
    def log(self, message, level=logging.INFO):
        """Log a message"""
        timestamp = datetime.now().strftime('%H:%M:%S')
        
        if level == logging.INFO:
            level_str = "INFO"
        elif level == logging.WARNING:
            level_str = "WARN"
        elif level == logging.ERROR:
            level_str = "ERROR"
        elif level == logging.DEBUG:
            level_str = "DEBUG"
        else:
            level_str = "INFO"
            
        formatted_message = f"[{timestamp}] {level_str}: {message}"
        
        # Log to file and console
        self.logger.log(level, message)
        
        # Emit signal for GUI
        self.log_signal.emit(formatted_message)
        
    def info(self, message):
        """Log info message"""
        self.log(message, logging.INFO)
        
    def warning(self, message):
        """Log warning message"""
        self.log(message, logging.WARNING)
        
    def error(self, message):
        """Log error message"""
        self.log(message, logging.ERROR)
        
    def debug(self, message):
        """Log debug message"""
        self.log(message, logging.DEBUG)
