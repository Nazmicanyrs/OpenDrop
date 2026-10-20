"""Application entrypoint for OpenDrop.
"""

import argparse
import logging
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from opendrop.config import setup_logging
from opendrop.constants import APP_NAME
from opendrop.storage.history import HistoryManager
from opendrop.storage.settings import SettingsManager
from opendrop.ui.main_window import MainWindow

logger = logging.getLogger("opendrop")


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description=f"{APP_NAME} — Fast, local and open-source file sharing.")
    parser.add_argument("--name", type=str, help="Override device display name")
    parser.add_argument("--port", type=int, help="Override HTTP server port")
    parser.add_argument("--download-dir", type=str, help="Override download directory path")
    parser.add_argument("--debug", action="store_true", help="Enable verbose debug logging")
    return parser.parse_args()


def main() -> int:
    """OpenDrop application main loop."""
    args = parse_args()

    # 1. Setup logging
    log_level = logging.DEBUG if args.debug else logging.INFO
    setup_logging(level=log_level)
    logger.info("Starting %s...", APP_NAME)

    # 2. Initialize settings and history managers
    settings_mgr = SettingsManager()
    history_mgr = HistoryManager()

    # Apply CLI overrides if provided
    if args.name:
        settings_mgr.update_device_name(args.name)
    if args.port:
        settings_mgr.update_port(args.port)
    if args.download_dir:
        settings_mgr.update_download_dir(Path(args.download_dir))

    # 3. Setup Qt Application
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(True)

    # Apply global Dark Palette to ensure ALL native dialogs (QMessageBox, QFileDialog) render dark
    from PySide6.QtGui import QColor, QPalette
    dark_palette = QPalette()
    dark_palette.setColor(QPalette.Window, QColor("#0f1115"))
    dark_palette.setColor(QPalette.WindowText, QColor("#f8fafc"))
    dark_palette.setColor(QPalette.Base, QColor("#1a1d24"))
    dark_palette.setColor(QPalette.AlternateBase, QColor("#222733"))
    dark_palette.setColor(QPalette.ToolTipBase, QColor("#f8fafc"))
    dark_palette.setColor(QPalette.ToolTipText, QColor("#0f1115"))
    dark_palette.setColor(QPalette.Text, QColor("#f8fafc"))
    dark_palette.setColor(QPalette.Button, QColor("#1e2430"))
    dark_palette.setColor(QPalette.ButtonText, QColor("#f8fafc"))
    dark_palette.setColor(QPalette.BrightText, QColor("#ef4444"))
    dark_palette.setColor(QPalette.Link, QColor("#3b82f6"))
    dark_palette.setColor(QPalette.Highlight, QColor("#2563eb"))
    dark_palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    app.setPalette(dark_palette)

    # Global dialog stylesheet
    app.setStyleSheet(
        """
        QMessageBox {
            background-color: #1a1d24;
            border: 1px solid #334155;
            border-radius: 12px;
        }
        QMessageBox QLabel {
            color: #f8fafc;
            font-size: 13px;
            background: transparent;
        }
        QMessageBox QPushButton {
            background-color: #2563eb;
            color: #ffffff;
            font-weight: bold;
            font-size: 12px;
            border: none;
            border-radius: 6px;
            padding: 7px 20px;
            min-width: 80px;
        }
        QMessageBox QPushButton:hover {
            background-color: #3b82f6;
        }
        """
    )

    # 4. Create and display main window
    window = MainWindow(settings_mgr=settings_mgr, history_mgr=history_mgr)
    window.show()

    # 5. Run application event loop
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
