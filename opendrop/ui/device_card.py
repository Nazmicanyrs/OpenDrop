"""Device card widget displaying discovered peer details with file sending trigger.
"""

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from opendrop.models import Device


class DeviceCard(QFrame):
    """Modern card widget representing a discovered peer on the network."""

    send_file_clicked = Signal(object)  # Emits Device

    def __init__(self, device: Device, parent=None) -> None:
        super().__init__(parent)
        self.device = device
        self._init_ui()

    def _init_ui(self) -> None:
        self.setFrameShape(QFrame.StyledPanel)
        self.setMinimumHeight(78)
        self.setStyleSheet(
            """
            DeviceCard {
                background-color: #1a1d24;
                border: 1px solid #282d37;
                border-radius: 12px;
            }
            DeviceCard:hover {
                border-color: #3b82f6;
                background-color: #20242e;
            }
            QLabel {
                color: #f1f5f9;
            }
            QPushButton.send-btn {
                background-color: #2563eb;
                color: #ffffff;
                font-weight: 600;
                font-size: 13px;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
            }
            QPushButton.send-btn:hover {
                background-color: #3b82f6;
            }
            QPushButton.send-btn:pressed {
                background-color: #1d4ed8;
            }
            """
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(16)

        # Device Avatar Icon Box
        is_mobile = "📱" in self.device.device_name or self.device.device_id.startswith("web-")
        icon_char = "📱" if is_mobile else "💻"
        icon_bg = "#1e293b" if is_mobile else "#1e293b"

        icon_frame = QFrame()
        icon_frame.setFixedSize(50, 50)
        icon_frame.setStyleSheet(
            f"""
            QFrame {{
                background-color: {icon_bg};
                border: 1px solid #334155;
                border-radius: 12px;
            }}
            """
        )
        icon_layout = QVBoxLayout(icon_frame)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setSpacing(0)

        icon_label = QLabel(icon_char)
        icon_font = QFont()
        icon_font.setPointSize(22)
        icon_label.setFont(icon_font)
        icon_label.setStyleSheet("background: transparent; border: none;")
        icon_layout.addWidget(icon_label, 0, icon_layout.alignment().AlignCenter)

        layout.addWidget(icon_frame)

        # Device Information (Name + IP/Status)
        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)
        info_layout.setContentsMargins(0, 2, 0, 2)

        # Clean display name
        display_name = self.device.device_name.replace("📱 ", "")
        self.name_label = QLabel(display_name)
        font_name = QFont()
        font_name.setPointSize(12)
        font_name.setBold(True)
        self.name_label.setFont(font_name)
        self.name_label.setStyleSheet("color: #f8fafc;")
        info_layout.addWidget(self.name_label)

        sub_text = f"{self.device.ip_address} • Port: {self.device.port}"
        if is_mobile:
            sub_text += " • Mobil Web İstemcisi"
        self.sub_label = QLabel(sub_text)
        self.sub_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        info_layout.addWidget(self.sub_label)

        layout.addLayout(info_layout, stretch=1)

        # Send File Button
        self.send_btn = QPushButton("📤 Dosya Gönder")
        self.send_btn.setProperty("class", "send-btn")
        self.send_btn.clicked.connect(self._on_send_clicked)
        layout.addWidget(self.send_btn)

    def _on_send_clicked(self) -> None:
        self.send_file_clicked.emit(self.device)

    def update_device(self, device: Device) -> None:
        """Update device metadata."""
        self.device = device
        display_name = self.device.device_name.replace("📱 ", "")
        self.name_label.setText(display_name)
