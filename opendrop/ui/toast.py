"""Modern in-app toast notification banner for OpenDrop.
"""

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRect, QTimer, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget


class ToastNotification(QFrame):
    """Floating non-blocking toast notification banner."""

    def __init__(self, parent: QWidget, message: str, is_success: bool = True, duration_ms: int = 4000) -> None:
        super().__init__(parent)
        self.duration_ms = duration_ms

        bg_color = "rgba(16, 185, 129, 0.95)" if is_success else "rgba(239, 68, 68, 0.95)"
        icon_char = "✓" if is_success else "⚠️"

        self.setStyleSheet(
            f"""
            QFrame {{
                background-color: {bg_color};
                color: #ffffff;
                border-radius: 10px;
                padding: 10px 18px;
                box-shadow: 0 4px 16px rgba(0, 0, 0, 0.4);
            }}
            QLabel {{
                background: transparent;
                color: #ffffff;
                font-weight: 600;
                font-size: 13px;
            }}
            """
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(10)

        icon_label = QLabel(icon_char)
        icon_font = QFont()
        icon_font.setPointSize(14)
        icon_font.setBold(True)
        icon_label.setFont(icon_font)
        layout.addWidget(icon_label)

        text_label = QLabel(message)
        layout.addWidget(text_label)

        self.adjustSize()

        # Position at the top center of parent
        parent_rect = parent.rect()
        x = (parent_rect.width() - self.width()) // 2
        y = 20
        self.move(x, y)
        self.show()
        self.raise_()

        # Fade out timer
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._dismiss)
        self.timer.start(self.duration_ms)

    def _dismiss(self) -> None:
        self.hide()
        self.deleteLater()
