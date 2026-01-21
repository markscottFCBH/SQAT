"""
Headless Logger for API server (no PyQt5 dependencies)
"""

import logging
import sys
from datetime import datetime

class HeadlessLogger:
    """Simple logger without PyQt5 dependencies for API server"""
    
    def __init__(self, log_level=logging.INFO):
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
        self.logger.log(level, message)
        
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
