"""Transfer card widget displaying active transfer progress, speed, and status.
"""

from pathlib import Path
from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from opendrop.constants import TransferStatus
from opendrop.models import Transfer


def format_bytes(num_bytes: int) -> str:
    """Format bytes into readable string (e.g. 145.2 MB)."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    elif num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    elif num_bytes < 1024 * 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.1f} MB"
    else:
        return f"{num_bytes / (1024 * 1024 * 1024):.2f} GB"


def get_file_icon(filename: str) -> str:
    """Return appropriate emoji icon based on file extension."""
    ext = Path(filename).suffix.lower()
    if ext in [".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp"]:
        return "🖼️"
    elif ext in [".mp4", ".mkv", ".mov", ".avi", ".webm"]:
        return "🎬"
    elif ext in [".mp3", ".wav", ".flac", ".aac", ".ogg"]:
        return "🎵"
    elif ext in [".zip", ".rar", ".7z", ".tar", ".gz"]:
        return "📦"
    elif ext in [".pdf", ".doc", ".docx", ".txt", ".xlsx"]:
        return "📄"
    elif ext in [".exe", ".msi", ".apk"]:
        return "⚙️"
    return "📁"


class TransferCard(QFrame):
    """Modern widget showing live status, byte progress, and speed of a file transfer."""

    cancel_clicked = Signal(str)  # Emits transfer_id

    def __init__(self, transfer: Transfer, parent=None) -> None:
        super().__init__(parent)
        self.transfer = transfer
        self._init_ui()

    def _init_ui(self) -> None:
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet(
            """
            TransferCard {
                background-color: #1a1d24;
                border: 1px solid #282d37;
                border-radius: 12px;
            }
            QLabel {
                color: #f1f5f9;
            }
            QProgressBar {
                background-color: #0f172a;
                border: 1px solid #334155;
                border-radius: 5px;
                text-align: center;
                color: #ffffff;
                font-size: 10px;
                font-weight: bold;
                height: 10px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563eb, stop:1 #38bdf8);
                border-radius: 4px;
            }
            QPushButton.cancel-btn {
                background-color: rgba(239, 68, 68, 0.15);
                color: #f87171;
                border: 1px solid rgba(239, 68, 68, 0.3);
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton.cancel-btn:hover {
                background-color: #ef4444;
                color: #ffffff;
            }
            """
        )

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 14)
        main_layout.setSpacing(10)

        # Header Row: File Icon + Filename + Status Badge + Cancel Button
        header_layout = QHBoxLayout()
        header_layout.setSpacing(10)

        # File Icon
        icon_label = QLabel(get_file_icon(self.transfer.filename))
        icon_font = QFont()
        icon_font.setPointSize(18)
        icon_label.setFont(icon_font)
        header_layout.addWidget(icon_label)

        # Filename
        self.filename_label = QLabel(self.transfer.filename)
        font = QFont()
        font.setPointSize(11)
        font.setBold(True)
        self.filename_label.setFont(font)
        self.filename_label.setStyleSheet("color: #f8fafc;")
        header_layout.addWidget(self.filename_label, stretch=1)

        # Status Badge
        self.status_badge = QLabel(self.transfer.status.value)
        self.status_badge.setStyleSheet(
            """
            background-color: rgba(59, 130, 246, 0.15);
            color: #60a5fa;
            border: 1px solid rgba(59, 130, 246, 0.3);
            border-radius: 6px;
            padding: 3px 8px;
            font-size: 11px;
            font-weight: bold;
            """
        )
        header_layout.addWidget(self.status_badge)

        # Cancel Button
        self.cancel_btn = QPushButton("İptal")
        self.cancel_btn.setProperty("class", "cancel-btn")
        self.cancel_btn.clicked.connect(lambda: self.cancel_clicked.emit(self.transfer.transfer_id))
        header_layout.addWidget(self.cancel_btn)

        main_layout.addLayout(header_layout)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        initial_val = 100 if self.transfer.status == TransferStatus.COMPLETED else int(self.transfer.progress_percentage)
        self.progress_bar.setValue(initial_val)
        main_layout.addWidget(self.progress_bar)

        # Footer Row: Stats (Byte/Total) + Speed / Message
        footer_layout = QHBoxLayout()

        self.stats_label = QLabel(
            f"{format_bytes(self.transfer.received_bytes)} / {format_bytes(self.transfer.size)}"
        )
        self.stats_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        footer_layout.addWidget(self.stats_label)

        footer_layout.addStretch()

        self.speed_label = QLabel("")
        self.speed_label.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: bold;")
        footer_layout.addWidget(self.speed_label)

        main_layout.addLayout(footer_layout)

        # Apply initial status styling
        self.set_status(self.transfer.status, self.transfer.error_message or "")

    def update_progress(self, received_bytes: int, total_bytes: int, speed_bytes_sec: float = 0.0) -> None:
        """Update progress bar and byte counters."""
        self.transfer.received_bytes = received_bytes
        self.transfer.size = total_bytes

        pct = (received_bytes / total_bytes * 100) if total_bytes > 0 else 0
        self.progress_bar.setValue(int(pct))
        self.stats_label.setText(f"{format_bytes(received_bytes)} / {format_bytes(total_bytes)}")

        if speed_bytes_sec > 0:
            self.speed_label.setText(f"{format_bytes(int(speed_bytes_sec))}/s")
        else:
            self.speed_label.setText("")

    def set_status(self, status: TransferStatus, error_msg: str = "") -> None:
        """Update card status indicator and button visibility."""
        self.transfer.status = status
        self.status_badge.setText(status.value)

        if status == TransferStatus.COMPLETED:
            self.status_badge.setText("TAMAMLANDI ✓")
            self.status_badge.setStyleSheet(
                "background-color: rgba(16, 185, 129, 0.15); color: #34d399; "
                "border: 1px solid rgba(16, 185, 129, 0.3); border-radius: 6px; padding: 3px 8px; font-size: 11px; font-weight: bold;"
            )
            self.cancel_btn.setVisible(False)
            self.speed_label.setText("100% Tamamlandı")
            self.progress_bar.setValue(100)
            self.stats_label.setText(f"{format_bytes(self.transfer.size)} / {format_bytes(self.transfer.size)}")
        elif status == TransferStatus.FAILED:
            self.status_badge.setText("BAŞARISIZ ✗")
            self.status_badge.setStyleSheet(
                "background-color: rgba(239, 68, 68, 0.15); color: #f87171; "
                "border: 1px solid rgba(239, 68, 68, 0.3); border-radius: 6px; padding: 3px 8px; font-size: 11px; font-weight: bold;"
            )
            self.cancel_btn.setVisible(False)
            self.speed_label.setText(error_msg or "Hata oluştu")
        elif status == TransferStatus.REJECTED:
            self.status_badge.setText("REDDEDİLDİ")
            self.status_badge.setStyleSheet(
                "background-color: rgba(245, 158, 11, 0.15); color: #fbbf24; "
                "border: 1px solid rgba(245, 158, 11, 0.3); border-radius: 6px; padding: 3px 8px; font-size: 11px; font-weight: bold;"
            )
            self.cancel_btn.setVisible(False)
            self.speed_label.setText("Alıcı tarafından reddedildi")
        elif status == TransferStatus.CANCELLED:
            self.status_badge.setText("İPTAL EDİLDİ")
            self.status_badge.setStyleSheet(
                "background-color: rgba(148, 163, 184, 0.15); color: #94a3b8; "
                "border: 1px solid rgba(148, 163, 184, 0.3); border-radius: 6px; padding: 3px 8px; font-size: 11px; font-weight: bold;"
            )
            self.cancel_btn.setVisible(False)
            self.speed_label.setText("İptal edildi")
        else:
            self.cancel_btn.setVisible(True)
