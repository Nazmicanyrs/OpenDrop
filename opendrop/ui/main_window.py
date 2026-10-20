"""Main application window for OpenDrop with peer discovery, transfer progress, and history views.
"""

import logging
import os
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from opendrop.constants import (
    APP_NAME,
    APP_VERSION,
    TransferDirection,
    TransferStatus,
)
from opendrop.models import Device, HistoryItem, Transfer
from opendrop.network.discovery import DiscoveryService, get_local_ip
from opendrop.network.server import APIServer
from opendrop.network.transfer import TransferService
from opendrop.storage.history import HistoryManager
from opendrop.storage.settings import SettingsManager
from opendrop.ui.device_card import DeviceCard
from opendrop.ui.receive_dialog import ReceiveDialog
from opendrop.ui.toast import ToastNotification
from opendrop.ui.transfer_card import TransferCard, format_bytes

logger = logging.getLogger(__name__)


class SignalBridge(QObject):
    """Thread-safe event bridge delivering network background events to the Qt UI thread."""

    device_discovered = Signal(object)      # Device
    device_removed = Signal(str)            # device_id
    devices_updated = Signal(list)          # List[Device]
    web_peer_active = Signal(object)        # Device (from browser portal)
    web_peer_removed = Signal(str)          # peer_id

    transfer_requested = Signal(object)     # Transfer
    transfer_progress = Signal(str, int, int, float)  # transfer_id, current, total, speed
    transfer_updated = Signal(object)       # Transfer
    transfer_failed = Signal(str, str)      # transfer_id, error_message


class MobileConnectDialog(QDialog):
    """Dialog showing instructions and URL for connecting from a mobile phone browser."""

    def __init__(self, ip_address: str, port: int, parent=None) -> None:
        super().__init__(parent)
        self.portal_url = f"http://{ip_address}:{port}"
        self.setWindowTitle("Telefondan Bağlan — OpenDrop")
        self.setFixedSize(460, 290)
        self._init_ui()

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
            QLineEdit {
                background-color: #2b2d30;
                border: 1px solid #3c3f41;
                border-radius: 6px;
                color: #61afef;
                padding: 8px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton.primary-btn {
                background-color: #2563eb;
                color: white;
                font-weight: bold;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
            }
            QPushButton.primary-btn:hover {
                background-color: #1d4ed8;
            }
            """
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        title = QLabel("📱 Telefonunuzdan Dosya Paylaşın")
        font = QFont()
        font.setPointSize(13)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)

        desc = QLabel(
            "Telefona herhangi bir uygulama yüklemenize gerek yoktur!\n"
            "Telefonunuzun ve bu bilgisayarın <b>aynı Wi-Fi ağına</b> bağlı olduğundan emin olun."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #abb2bf; font-size: 12px; line-height: 1.4;")
        layout.addWidget(desc)

        inst_label = QLabel("Telefonunuzun tarayıcısından (Chrome / Safari) şu adrese girin:")
        inst_label.setStyleSheet("font-size: 12px; font-weight: bold; margin-top: 4px;")
        layout.addWidget(inst_label)

        from PySide6.QtWidgets import QLineEdit
        url_input = QLineEdit(self.portal_url)
        url_input.setReadOnly(True)
        layout.addWidget(url_input)

        btn_layout = QHBoxLayout()
        copy_btn = QPushButton("📋 Adresi Kopyala")
        copy_btn.setStyleSheet(
            "background-color: #2b2d30; color: #e0e0e0; border: 1px solid #3c3f41; border-radius: 6px; padding: 8px 14px;"
        )
        def copy_url():
            from PySide6.QtGui import QGuiApplication
            QGuiApplication.clipboard().setText(self.portal_url)
            copy_btn.setText("✓ Kopyalandı!")
        copy_btn.clicked.connect(copy_url)
        btn_layout.addWidget(copy_btn)

        btn_layout.addStretch()

        ok_btn = QPushButton("Tamam")
        ok_btn.setProperty("class", "primary-btn")
        ok_btn.clicked.connect(self.accept)
        btn_layout.addWidget(ok_btn)

        layout.addLayout(btn_layout)


class HistoryDialog(QDialog):
    """Dialog showing the transfer history table."""

    def __init__(self, history_mgr: HistoryManager, parent=None) -> None:
        super().__init__(parent)
        self.history_mgr = history_mgr
        self.setWindowTitle("Transfer Geçmişi — OpenDrop")
        self.resize(650, 400)
        self._init_ui()

    def _init_ui(self) -> None:
        self.setStyleSheet(
            """
            QDialog {
                background-color: #1e1f22;
                color: #e0e0e0;
            }
            QTableWidget {
                background-color: #2b2d30;
                color: #e0e0e0;
                border: 1px solid #3c3f41;
                gridline-color: #3c3f41;
                border-radius: 6px;
            }
            QHeaderView::section {
                background-color: #21252b;
                color: #abb2bf;
                padding: 6px;
                border: 1px solid #3c3f41;
                font-weight: bold;
            }
            QPushButton {
                background-color: #30363d;
                color: #e0e0e0;
                border: 1px solid #3c3f41;
                border-radius: 6px;
                padding: 6px 14px;
            }
            QPushButton:hover {
                background-color: #3c3f41;
            }
            """
        )
        layout = QVBoxLayout(self)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Yön", "Cihaz", "Dosya", "Boyut", "Durum"])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        clear_btn = QPushButton("Geçmişi Temizle")
        clear_btn.clicked.connect(self._clear_history)
        btn_layout.addWidget(clear_btn)

        btn_layout.addStretch()

        close_btn = QPushButton("Kapat")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)

        layout.addLayout(btn_layout)
        self._populate_table()

    def _populate_table(self) -> None:
        items = self.history_mgr.get_items()
        self.table.setRowCount(len(items))
        for row, item in enumerate(items):
            dir_str = "📥 Gelen" if item.direction == TransferDirection.INCOMING else "📤 Giden"
            self.table.setItem(row, 0, QTableWidgetItem(dir_str))
            self.table.setItem(row, 1, QTableWidgetItem(item.device_name))
            self.table.setItem(row, 2, QTableWidgetItem(item.filename))
            self.table.setItem(row, 3, QTableWidgetItem(format_bytes(item.size)))
            self.table.setItem(row, 4, QTableWidgetItem(item.status.value))

    def _clear_history(self) -> None:
        self.history_mgr.clear()
        self._populate_table()


class MainWindow(QMainWindow):
    """Main application window for OpenDrop."""

    def __init__(
        self,
        settings_mgr: SettingsManager,
        history_mgr: HistoryManager,
    ) -> None:
        super().__init__()
        self.settings_mgr = settings_mgr
        self.history_mgr = history_mgr

        self.bridge = SignalBridge()

        # UI mappings
        self._device_cards: Dict[str, DeviceCard] = {}
        self._transfer_cards: Dict[str, TransferCard] = {}

        # Core services
        self._init_network_services()
        self._init_ui()
        self._connect_signals()

        # Start services
        self.server.start()
        self.discovery.start()

    def _init_network_services(self) -> None:
        """Initialize API server, transfer service, and Zeroconf discovery."""
        s = self.settings_mgr.settings

        # 1. API Server (Receiver & Web Portal)
        self.server = APIServer(
            settings_mgr=self.settings_mgr,
            history_mgr=self.history_mgr,
            on_transfer_requested=lambda t: self.bridge.transfer_requested.emit(t),
            on_transfer_progress=lambda tid, curr, tot: self.bridge.transfer_progress.emit(tid, curr, tot, 0.0),
            on_transfer_completed=lambda t: self.bridge.transfer_updated.emit(t),
            on_transfer_failed=lambda tid, err: self.bridge.transfer_failed.emit(tid, err),
            on_web_peer_active=lambda d: self.bridge.web_peer_active.emit(d),
            on_web_peer_removed=lambda pid: self.bridge.web_peer_removed.emit(pid),
        )

        # 2. Outgoing Transfer Service
        self.transfer_service = TransferService(
            settings_mgr=self.settings_mgr,
            history_mgr=self.history_mgr,
            on_transfer_updated=lambda t: self.bridge.transfer_updated.emit(t),
            on_transfer_progress=lambda tid, curr, tot, spd: self.bridge.transfer_progress.emit(tid, curr, tot, spd),
            on_transfer_finished=lambda t: self.bridge.transfer_updated.emit(t),
        )

        # 3. Zeroconf Discovery Service
        self.discovery = DiscoveryService(
            device_id=s.device_id,
            device_name=s.device_name,
            port=s.port,
            on_device_discovered=lambda d: self.bridge.device_discovered.emit(d),
            on_device_removed=lambda dev_id: self.bridge.device_removed.emit(dev_id),
            on_devices_updated=lambda dev_list: self.bridge.devices_updated.emit(dev_list),
        )

    def _init_ui(self) -> None:
        self.setWindowTitle(f"{APP_NAME} — Yerel Ağ Dosya Paylaşımı")
        self.resize(800, 720)
        self.setMinimumSize(680, 540)

        # Global stylesheet
        self.setStyleSheet(
            """
            QMainWindow {
                background-color: #0f1115;
            }
            QWidget#centralWidget {
                background-color: #0f1115;
            }
            QWidget {
                color: #f1f5f9;
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            }
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QScrollArea > QWidget > QWidget {
                background-color: transparent;
            }
            QScrollBar:vertical {
                border: none;
                background: #0f1115;
                width: 6px;
                border-radius: 3px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #334155;
                border-radius: 3px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background: #475569;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QMessageBox {
                background-color: #1a1d24;
                border: 1px solid #334155;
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
                border: none;
                border-radius: 6px;
                padding: 6px 18px;
                min-width: 70px;
            }
            QMessageBox QPushButton:hover {
                background-color: #3b82f6;
            }
            """
        )

        central_widget = QWidget(self)
        central_widget.setObjectName("centralWidget")
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(24, 20, 24, 20)
        main_layout.setSpacing(16)

        # ==========================================
        # 1. Top Header
        # ==========================================
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)

        # Logo and Title Box
        title_box = QVBoxLayout()
        title_box.setSpacing(2)

        title_label = QLabel(f"⚡ {APP_NAME}")
        font_title = QFont()
        font_title.setPointSize(20)
        font_title.setBold(True)
        title_label.setFont(font_title)
        title_label.setStyleSheet("color: #ffffff; letter-spacing: -0.5px;")
        title_box.addWidget(title_label)

        sub_title = QLabel("Hızlı, güvenli ve açık kaynaklı yerel dosya aktarımı")
        sub_title.setStyleSheet("color: #94a3b8; font-size: 11px;")
        title_box.addWidget(sub_title)

        header_layout.addLayout(title_box)
        header_layout.addStretch()

        # Mobile Connect Button (Primary Call-to-Action)
        self.mobile_btn = QPushButton("📱 Telefondan Bağlan")
        self.mobile_btn.setStyleSheet(
            """
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563eb, stop:1 #3b82f6);
                border: 1px solid #60a5fa;
                border-radius: 9px;
                padding: 8px 16px;
                color: #ffffff;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1d4ed8, stop:1 #2563eb);
            }
            """
        )
        self.mobile_btn.clicked.connect(self._show_mobile_connect)
        header_layout.addWidget(self.mobile_btn)

        # Open Downloads Button
        self.open_downloads_btn = QPushButton("📁 İndirilenler")
        self.open_downloads_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #1e2430;
                border: 1px solid #334155;
                border-radius: 9px;
                padding: 8px 14px;
                color: #f1f5f9;
                font-size: 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #283040;
                border-color: #475569;
            }
            """
        )
        self.open_downloads_btn.clicked.connect(self._open_downloads_dir)
        header_layout.addWidget(self.open_downloads_btn)

        # History Button
        self.history_btn = QPushButton("🕒 Geçmiş")
        self.history_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #1e2430;
                border: 1px solid #334155;
                border-radius: 9px;
                padding: 8px 14px;
                color: #f1f5f9;
                font-size: 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #283040;
                border-color: #475569;
            }
            """
        )
        self.history_btn.clicked.connect(self._show_history)
        header_layout.addWidget(self.history_btn)

        main_layout.addLayout(header_layout)

        # ==========================================
        # 2. Section 1: Nearby Devices
        # ==========================================
        sec1_header = QHBoxLayout()
        sec1_label = QLabel("Yakındaki Cihazlar")
        font_sec = QFont()
        font_sec.setPointSize(12)
        font_sec.setBold(True)
        sec1_label.setFont(font_sec)
        sec1_label.setStyleSheet("color: #e2e8f0; margin-top: 6px;")
        sec1_header.addWidget(sec1_label)

        sec1_header.addStretch()

        sec1_hint = QLabel("Aynı ağdaki OpenDrop istemcileri ve mobil tarayıcılar")
        sec1_hint.setStyleSheet("color: #64748b; font-size: 11px; margin-top: 8px;")
        sec1_header.addWidget(sec1_hint)

        main_layout.addLayout(sec1_header)

        # Devices Scroll Area (FIX: Transparent viewport!)
        devices_scroll = QScrollArea()
        devices_scroll.setWidgetResizable(True)
        devices_scroll.setMaximumHeight(200)
        devices_scroll.setStyleSheet("background: transparent; border: none;")
        devices_scroll.viewport().setStyleSheet("background: transparent;")

        self.devices_container = QWidget()
        self.devices_container.setStyleSheet("background: transparent;")
        self.devices_layout = QVBoxLayout(self.devices_container)
        self.devices_layout.setContentsMargins(0, 0, 0, 0)
        self.devices_layout.setSpacing(10)

        # Empty state frame for devices
        self.no_devices_box = QFrame()
        self.no_devices_box.setStyleSheet(
            """
            QFrame {
                background-color: rgba(30, 41, 59, 0.3);
                border: 1px dashed #334155;
                border-radius: 12px;
                padding: 16px;
            }
            """
        )
        no_dev_layout = QHBoxLayout(self.no_devices_box)
        no_dev_layout.setSpacing(12)

        icon_radar = QLabel("📡")
        icon_radar_font = QFont()
        icon_radar_font.setPointSize(20)
        icon_radar.setFont(icon_radar_font)
        no_dev_layout.addWidget(icon_radar)

        no_dev_text = QLabel(
            "<b>Ağda başka OpenDrop cihazı aranıyor...</b><br>"
            "<span style='color: #94a3b8; font-size: 11px;'>"
            "Telefon veya tabletinizden dosya göndermek için yukarıdaki <b>'Telefondan Bağlan'</b> butonuna dokunun."
            "</span>"
        )
        no_dev_text.setWordWrap(True)
        no_dev_layout.addWidget(no_dev_text, stretch=1)

        self.devices_layout.addWidget(self.no_devices_box)
        self.devices_layout.addStretch()

        devices_scroll.setWidget(self.devices_container)
        main_layout.addWidget(devices_scroll)

        # ==========================================
        # 3. Section 2: Active Transfers
        # ==========================================
        sec2_header = QHBoxLayout()
        sec2_label = QLabel("Aktif Transferler")
        sec2_label.setFont(font_sec)
        sec2_label.setStyleSheet("color: #e2e8f0; margin-top: 8px;")
        sec2_header.addWidget(sec2_label)

        sec2_header.addStretch()
        main_layout.addLayout(sec2_header)

        # Transfers Scroll Area (FIX: Transparent viewport!)
        transfers_scroll = QScrollArea()
        transfers_scroll.setWidgetResizable(True)
        transfers_scroll.setStyleSheet("background: transparent; border: none;")
        transfers_scroll.viewport().setStyleSheet("background: transparent;")

        self.transfers_container = QWidget()
        self.transfers_container.setStyleSheet("background: transparent;")
        self.transfers_layout = QVBoxLayout(self.transfers_container)
        self.transfers_layout.setContentsMargins(0, 0, 0, 0)
        self.transfers_layout.setSpacing(10)

        # Empty state frame for transfers
        self.no_transfers_box = QFrame()
        self.no_transfers_box.setStyleSheet(
            """
            QFrame {
                background-color: rgba(30, 41, 59, 0.3);
                border: 1px dashed #334155;
                border-radius: 12px;
                padding: 16px;
            }
            """
        )
        no_trans_layout = QHBoxLayout(self.no_transfers_box)
        no_trans_layout.setSpacing(12)

        icon_trans = QLabel("📥")
        icon_trans.setFont(icon_radar_font)
        no_trans_layout.addWidget(icon_trans)

        no_trans_text = QLabel(
            "<b>Şu anda devam eden aktif bir transfer yok.</b><br>"
            "<span style='color: #94a3b8; font-size: 11px;'>"
            "Yukarıdaki cihaz kartından 'Dosya Gönder'e tıklayabilir veya telefondan dosya yükleyebilirsiniz."
            "</span>"
        )
        no_trans_text.setWordWrap(True)
        no_trans_layout.addWidget(no_trans_text, stretch=1)

        self.transfers_layout.addWidget(self.no_transfers_box)
        self.transfers_layout.addStretch()

        transfers_scroll.setWidget(self.transfers_container)
        main_layout.addWidget(transfers_scroll, stretch=1)

        # ==========================================
        # 4. Floating Modern Status Bar
        # ==========================================
        bottom_bar = QFrame()
        bottom_bar.setStyleSheet(
            """
            QFrame {
                background-color: #161922;
                border: 1px solid #282d37;
                border-radius: 12px;
                padding: 6px 14px;
            }
            """
        )
        bottom_layout = QHBoxLayout(bottom_bar)
        bottom_layout.setContentsMargins(12, 6, 12, 6)
        bottom_layout.setSpacing(10)

        status_dot = QLabel("●")
        status_dot.setStyleSheet("color: #10b981; font-size: 14px;")
        bottom_layout.addWidget(status_dot)

        vis_label = QLabel("Ağda Görünür")
        vis_label.setStyleSheet("color: #f1f5f9; font-weight: 600; font-size: 12px;")
        bottom_layout.addWidget(vis_label)

        sep = QLabel("•")
        sep.setStyleSheet("color: #475569;")
        bottom_layout.addWidget(sep)

        s = self.settings_mgr.settings
        local_ip = get_local_ip()
        self.device_name_label = QLabel(f"Bu Bilgisayar: <b>{s.device_name}</b> ({local_ip}:{s.port})")
        self.device_name_label.setStyleSheet("color: #94a3b8; font-size: 12px;")
        bottom_layout.addWidget(self.device_name_label)

        bottom_layout.addStretch()

        help_label = QLabel("v0.1.0 • Güvenli Aktarım")
        help_label.setStyleSheet("color: #64748b; font-size: 11px;")
        bottom_layout.addWidget(help_label)

        main_layout.addWidget(bottom_bar)

    def _connect_signals(self) -> None:
        """Connect bridge signals to Qt slots."""
        self.bridge.devices_updated.connect(self._on_devices_updated)
        self.bridge.web_peer_active.connect(self._on_web_peer_active)
        self.bridge.web_peer_removed.connect(self._on_web_peer_removed)
        self.bridge.transfer_requested.connect(self._on_incoming_transfer_requested)
        self.bridge.transfer_progress.connect(self._on_transfer_progress)
        self.bridge.transfer_updated.connect(self._on_transfer_updated)
        self.bridge.transfer_failed.connect(self._on_transfer_failed)

    @Slot(object)
    def _on_web_peer_active(self, device: Device) -> None:
        """Register and display mobile web client in nearby devices list."""
        if device.device_id not in self._device_cards:
            card = DeviceCard(device)
            card.send_file_clicked.connect(self._on_send_file_clicked)
            self._device_cards[device.device_id] = card
            self.devices_layout.insertWidget(self.devices_layout.count() - 1, card)
            self.no_devices_box.setVisible(False)
            logger.info("Mobile web peer appeared: %s (%s)", device.device_name, device.ip_address)
        else:
            self._device_cards[device.device_id].update_device(device)

    @Slot(str)
    def _on_web_peer_removed(self, peer_id: str) -> None:
        """Prune disconnected or closed mobile web peer card from nearby devices."""
        card = self._device_cards.pop(peer_id, None)
        if card:
            self.devices_layout.removeWidget(card)
            card.deleteLater()
            logger.info("Removed disconnected web peer card: %s", peer_id)
        self.no_devices_box.setVisible(len(self._device_cards) == 0)

    @Slot(list)
    def _on_devices_updated(self, devices: List[Device]) -> None:
        """Update discovered peer cards list in UI."""
        # Retain web peers so they don't get cleared by mDNS discovery
        web_ids = {d_id for d_id in self._device_cards.keys() if d_id.startswith("web-")}
        current_ids = {d.device_id for d in devices}.union(web_ids)

        # Remove cards of disappeared devices
        for dev_id in list(self._device_cards.keys()):
            if dev_id not in current_ids:
                card = self._device_cards.pop(dev_id)
                self.devices_layout.removeWidget(card)
                card.deleteLater()

        # Add or update cards
        for dev in devices:
            if dev.device_id not in self._device_cards:
                card = DeviceCard(dev)
                card.send_file_clicked.connect(self._on_send_file_clicked)
                self._device_cards[dev.device_id] = card
                # Insert before stretch
                self.devices_layout.insertWidget(self.devices_layout.count() - 1, card)
            else:
                self._device_cards[dev.device_id].update_device(dev)

        # Toggle placeholder label
        self.no_devices_box.setVisible(len(self._device_cards) == 0)

    @Slot(object)
    def _on_send_file_clicked(self, device: Device) -> None:
        """Trigger file selection dialog and start transfer to chosen peer."""
        file_paths, _ = QFileDialog.getOpenFileNames(
            self,
            f"{device.device_name} Cihazına Gönderilecek Dosyaları Seç",
            str(Path.home()),
            "Tüm Dosyalar (*.*)",
        )

        if not file_paths:
            return

        for path_str in file_paths:
            file_path = Path(path_str)
            if not file_path.exists() or not file_path.is_file():
                continue

            # Check if target is a web client
            if device.device_id.startswith("web-"):
                try:
                    file_id = self.server.share_file_with_peer(device.device_id, file_path)
                    transfer = Transfer(
                        transfer_id=file_id,
                        sender_device_id=self.settings_mgr.settings.device_id,
                        sender_device_name=self.settings_mgr.settings.device_name,
                        filename=file_path.name,
                        size=file_path.stat().st_size,
                        expected_sha256="",
                        status=TransferStatus.COMPLETED,
                    )
                    self._ensure_transfer_card(transfer)
                    self.history_mgr.add_item(
                        HistoryItem(
                            transfer_id=file_id,
                            direction=TransferDirection.OUTGOING,
                            device_name=device.device_name,
                            filename=file_path.name,
                            size=file_path.stat().st_size,
                            status=TransferStatus.COMPLETED,
                        )
                    )
                    ToastNotification(
                        self,
                        f"'{file_path.name}' telefona sunuldu! Telefonunuzda 'İndir' butonu belirdi.",
                        is_success=True,
                    )
                except Exception as exc:
                    logger.error("Failed to share file with web peer: %s", exc)
                    QMessageBox.critical(self, "Hata", f"Dosya paylaşılamadı: {exc}")
                continue

            try:
                transfer_id = self.transfer_service.send_file(device, file_path)
                logger.info("Queued outgoing transfer %s for %s", transfer_id, file_path.name)
            except Exception as exc:
                logger.error("Failed to initiate transfer: %s", exc)
                QMessageBox.critical(self, "Hata", f"Transfer başlatılamadı: {exc}")

    @Slot(object)
    def _on_incoming_transfer_requested(self, transfer: Transfer) -> None:
        """Show prompt dialog to accept or reject incoming file."""
        dialog = ReceiveDialog(transfer, self)
        result = dialog.exec()

        if result == QDialog.Accepted:
            logger.info("User accepted incoming transfer %s", transfer.transfer_id)
            self.server.accept_transfer(transfer.transfer_id)
            self._ensure_transfer_card(transfer)
        else:
            logger.info("User rejected incoming transfer %s", transfer.transfer_id)
            self.server.reject_transfer(transfer.transfer_id)

    def _ensure_transfer_card(self, transfer: Transfer) -> TransferCard:
        """Get or create a UI card for a transfer."""
        if transfer.transfer_id not in self._transfer_cards:
            card = TransferCard(transfer)
            card.cancel_clicked.connect(self._on_cancel_transfer_clicked)
            self._transfer_cards[transfer.transfer_id] = card
            self.transfers_layout.insertWidget(0, card)
            self.no_transfers_box.setVisible(False)
            return card
        return self._transfer_cards[transfer.transfer_id]

    @Slot(object)
    def _on_transfer_updated(self, transfer: Transfer) -> None:
        """Update transfer card status."""
        card = self._ensure_transfer_card(transfer)
        card.set_status(transfer.status, transfer.error_message or "")

    @Slot(str, int, int, float)
    def _on_transfer_progress(
        self, transfer_id: str, received: int, total: int, speed: float
    ) -> None:
        """Update progress bar and transfer speed on card."""
        card = self._transfer_cards.get(transfer_id)
        if card:
            card.update_progress(received, total, speed)

    @Slot(str, str)
    def _on_transfer_failed(self, transfer_id: str, error_message: str) -> None:
        """Handle transfer failure notification."""
        card = self._transfer_cards.get(transfer_id)
        if card:
            card.set_status(TransferStatus.FAILED, error_message)

    @Slot(str)
    def _on_cancel_transfer_clicked(self, transfer_id: str) -> None:
        """Handle cancellation from card button."""
        self.transfer_service.cancel_transfer(transfer_id)

    def _open_downloads_dir(self) -> None:
        """Open the downloads folder in Windows File Explorer."""
        download_dir = Path(self.settings_mgr.settings.download_dir)
        download_dir.mkdir(parents=True, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(str(download_dir))
            else:
                subprocess.run(["xdg-open", str(download_dir)], check=False)
        except Exception as exc:
            logger.error("Could not open downloads directory: %s", exc)

    def _show_history(self) -> None:
        """Open transfer history dialog."""
        dialog = HistoryDialog(self.history_mgr, self)
        dialog.exec()

    def _show_mobile_connect(self) -> None:
        """Open mobile connect instructions dialog."""
        dialog = MobileConnectDialog(get_local_ip(), self.settings_mgr.settings.port, self)
        dialog.exec()

    def closeEvent(self, event) -> None:
        """Clean up services on window close."""
        logger.info("Shutting down OpenDrop...")
        try:
            self.discovery.stop()
            self.server.stop()
        except Exception as exc:
            logger.warning("Error during shutdown: %s", exc)
        event.accept()
