"""Modal dialog prompting user approval or rejection for incoming transfer requests.
"""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from opendrop.models import Transfer
from opendrop.ui.transfer_card import format_bytes


class ReceiveDialog(QDialog):
    """Modern modal dialog prompting the receiver to accept or reject an incoming file."""

    def __init__(self, transfer: Transfer, parent=None, timeout_seconds: int = 60) -> None:
        super().__init__(parent)
        self.transfer = transfer
        self.remaining_seconds = timeout_seconds

        self.setWindowTitle("Gelen Dosya İsteği — OpenDrop")
        self.setFixedSize(420, 240)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self._init_ui()

        # Countdown timer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(1000)

    def _init_ui(self) -> None:
        self.setStyleSheet(
            """
            QDialog {
                background-color: #1e1f22;
                color: #e0e0e0;
            }
            QLabel {
                color: #e0e0e0;
            }
            QPushButton.accept-btn {
                background-color: #2ea043;
                color: white;
                font-weight: bold;
                border: none;
                border-radius: 6px;
                padding: 8px 18px;
                font-size: 13px;
            }
            QPushButton.accept-btn:hover {
                background-color: #3fb950;
            }
            QPushButton.reject-btn {
                background-color: #30363d;
                color: #f85149;
                font-weight: bold;
                border: 1px solid #da3633;
                border-radius: 6px;
                padding: 8px 18px;
                font-size: 13px;
            }
            QPushButton.reject-btn:hover {
                background-color: #da3633;
                color: white;
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Title
        title_label = QLabel("Gelen Dosya")
        font_title = QFont()
        font_title.setPointSize(14)
        font_title.setBold(True)
        title_label.setFont(font_title)
        layout.addWidget(title_label)

        # Description
        sender_text = f"<b>{self.transfer.sender_device_name}</b> sana bir dosya göndermek istiyor."
        desc_label = QLabel(sender_text)
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)

        # File details box
        details_layout = QVBoxLayout()
        details_layout.setSpacing(2)

        file_label = QLabel(self.transfer.filename)
        font_file = QFont()
        font_file.setPointSize(11)
        font_file.setBold(True)
        file_label.setFont(font_file)
        file_label.setStyleSheet("color: #61afef;")
        details_layout.addWidget(file_label)

        size_label = QLabel(format_bytes(self.transfer.size))
        size_label.setStyleSheet("color: #9da0a6; font-size: 12px;")
        details_layout.addWidget(size_label)

        layout.addLayout(details_layout)

        # Timeout info
        self.timeout_label = QLabel(f"Otomatik yanıt: {self.remaining_seconds} saniye")
        self.timeout_label.setStyleSheet("color: #6e7681; font-size: 11px;")
        layout.addWidget(self.timeout_label)

        # Action Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        btn_layout.addStretch()

        self.reject_btn = QPushButton("Reddet")
        self.reject_btn.setProperty("class", "reject-btn")
        self.reject_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.reject_btn)

        self.accept_btn = QPushButton("Kabul Et")
        self.accept_btn.setProperty("class", "accept-btn")
        self.accept_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self.accept_btn)

        layout.addLayout(btn_layout)

    def _on_tick(self) -> None:
        self.remaining_seconds -= 1
        if self.remaining_seconds <= 0:
            self.timer.stop()
            self.reject()
        else:
            self.timeout_label.setText(f"Otomatik yanıt: {self.remaining_seconds} saniye")
