#!/usr/bin/env python3
"""
Sound Quality Assessment Tool
A PyTorch-based audio assessment tool with PyQt5 interface

Main entry point for the application.
"""

import sys
import os
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from main_window import MainWindow

def main():
    """Main application entry point"""
    app = QApplication(sys.argv)
    app.setStyle('Fusion')  # Dark theme compatibility
    
    # Set application properties
    app.setApplicationName("Sound Quality Assessment Tool")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("Audio QA")
    
    # Create and show main window
    window = MainWindow()
    window.show()
    
    # Start event loop
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
