"""Fenêtre overlay PyQt6 discrète, non-focusable, click-through et exclue des captures."""

from __future__ import annotations

import ctypes
import logging
import sys
from ctypes import wintypes
from typing import Optional

from PyQt6.QtCore import QPoint, Qt, QTimer
from PyQt6.QtGui import QFont, QGuiApplication
from PyQt6.QtWidgets import QFrame, QLabel, QLayout, QVBoxLayout, QWidget

logger = logging.getLogger(__name__)

# Constantes Win32 pour exclure la fenêtre des captures / partages d'écran
# et garantir le comportement click-through sans jamais prendre le focus.
WDA_EXCLUDEFROMCAPTURE = 0x00000011
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020


def _apply_windows_overlay_flags(hwnd: int) -> bool:
    """Applique WDA_EXCLUDEFROMCAPTURE et les styles Win32 anti-focus / click-through."""
    if sys.platform != "win32" or not hwnd:
        return False

    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)

        # 1. Renforcer les styles étendus Win32 (64-bit safe)
        is_64bit = ctypes.sizeof(ctypes.c_void_p) == 8
        get_window_long = user32.GetWindowLongPtrW if is_64bit else user32.GetWindowLongW
        set_window_long = user32.SetWindowLongPtrW if is_64bit else user32.SetWindowLongW
        long_ptr = ctypes.c_ssize_t if is_64bit else ctypes.c_long

        get_window_long.argtypes = [wintypes.HWND, ctypes.c_int]
        get_window_long.restype = long_ptr
        set_window_long.argtypes = [wintypes.HWND, ctypes.c_int, long_ptr]
        set_window_long.restype = long_ptr

        ex_style = get_window_long(hwnd, GWL_EXSTYLE)
        desired_style = (
            ex_style
            | WS_EX_NOACTIVATE
            | WS_EX_TRANSPARENT
            | WS_EX_TOOLWINDOW
            | WS_EX_TOPMOST
        )
        set_window_long(hwnd, GWL_EXSTYLE, desired_style)

        user32.SetWindowPos.argtypes = [
            wintypes.HWND,
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        ]
        user32.SetWindowPos.restype = wintypes.BOOL
        user32.SetWindowPos(
            hwnd,
            wintypes.HWND(HWND_TOPMOST),
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED,
        )

        # 2. Exclure la fenêtre des captures et partages d'écran (Windows 10 2004+ / Win 11)
        user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
        user32.SetWindowDisplayAffinity.restype = wintypes.BOOL

        ok = bool(user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE))
        if not ok:
            err_code = ctypes.get_last_error()
            logger.warning(
                "SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE) a échoué (code Win32=%s). "
                "Windows 10 version 2004 (build 19041) ou supérieur est requis.",
                err_code,
            )
            return False

        logger.debug("Overlay protégé via WDA_EXCLUDEFROMCAPTURE (HWND=0x%X).", hwnd)
        return True
    except Exception as exc:
        logger.warning("Impossible d'appliquer les options Win32 sur l'overlay : %s", exc)
        return False


def _apply_macos_overlay_flags(win_id: int) -> bool:
    """Configure NSWindow sur macOS (si pyobjc est installé) pour rester discret et hors capture."""
    if sys.platform != "darwin" or not win_id:
        return False

    try:
        import objc  # type: ignore[import-not-found]
        from AppKit import (  # type: ignore[import-not-found]
            NSWindowCollectionBehaviorCanJoinAllSpaces,
            NSWindowCollectionBehaviorIgnoresCycle,
            NSWindowCollectionBehaviorStationary,
            NSWindowSharingNone,
        )

        ns_view = objc.objc_object(c_void_p=win_id)
        ns_window = ns_view.window()
        if ns_window is None:
            return False

        ns_window.setSharingType_(NSWindowSharingNone)
        ns_window.setIgnoresMouseEvents_(True)
        ns_window.setHidesOnDeactivate_(False)
        ns_window.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorStationary
            | NSWindowCollectionBehaviorIgnoresCycle
        )
        logger.debug("Options macOS NSWindow appliquées (NSWindowSharingNone).")
        return True
    except ImportError:
        logger.debug("pyobjc non installé : utilisation des drapeaux PyQt6 natifs sur macOS.")
        return False
    except Exception as exc:
        logger.warning("Impossible d'appliquer les options macOS NSWindow : %s", exc)
        return False


class OverlayWindow(QWidget):
    """Cadre overlay compact, semi-transparent, sans focus et click-through."""

    COLOR_ANSWER = "#F1F3F4"
    COLOR_MUTED = "#B8BEC6"
    COLOR_ERROR = "#F5B7B1"

    def __init__(
        self,
        opacity: float = 0.65,
        auto_clear_seconds: float = 12.0,
        margin: int = 16,
        max_width: int = 360,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)

        self._opacity = max(0.1, min(1.0, opacity))
        self._auto_clear_ms = max(0, int(auto_clear_seconds * 1000))
        self._margin = max(0, margin)
        self._max_width = max(140, max_width)
        self._configured_hwnd: Optional[int] = None
        self._last_answer: str = ""
        self._is_loading: bool = False

        self._setup_window_flags()
        self._setup_ui()
        if sys.platform == "win32":
            self._apply_native_platform_flags(is_shown=False)

        self._clear_timer = QTimer(self)
        self._clear_timer.setSingleShot(True)
        self._clear_timer.timeout.connect(self.clear_and_hide)

        primary_screen = QGuiApplication.primaryScreen()
        if primary_screen is not None:
            primary_screen.availableGeometryChanged.connect(lambda _: self.reposition())

    def _setup_window_flags(self) -> None:
        """Configure les drapeaux Qt pour garantir 0 perte de focus et click-through total."""
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
        )
        # Sur Windows, Tool masque l'overlay de la barre des tâches et d'Alt+Tab.
        # Sur macOS, on évite Tool car NSPanel active hidesOnDeactivate par défaut.
        if sys.platform == "win32":
            flags |= Qt.WindowType.Tool

        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def _setup_ui(self) -> None:
        """Construit le conteneur compact à bords arrondis et fond noir semi-transparent."""
        alpha = round(self._opacity * 255)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)

        self._card = QFrame(self)
        self._card.setObjectName("overlayCard")
        self._card.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._card.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._card.setStyleSheet(
            f"""
            QFrame#overlayCard {{
                background-color: rgba(0, 0, 0, {alpha});
                border: 1px solid rgba(255, 255, 255, 28);
                border-radius: 10px;
            }}
            """
        )

        card_layout = QVBoxLayout(self._card)
        card_layout.setContentsMargins(12, 8, 12, 8)
        card_layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)

        font_family = "SF Pro Text" if sys.platform == "darwin" else "Segoe UI"
        font = QFont(font_family, 10)
        font.setWeight(QFont.Weight.Medium)

        self._label = QLabel("", self._card)
        self._label.setFont(font)
        self._label.setWordWrap(True)
        self._label.setMaximumWidth(self._max_width)
        self._label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._label.setTextFormat(Qt.TextFormat.PlainText)
        self._label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self._label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._set_text_color(self.COLOR_ANSWER)

        card_layout.addWidget(self._label)
        root_layout.addWidget(self._card)

    def _set_text_color(self, hex_color: str) -> None:
        self._label.setStyleSheet(
            f"""
            QLabel {{
                color: {hex_color};
                background: transparent;
                border: none;
            }}
            """
        )

    def _apply_native_platform_flags(self, is_shown: bool = True) -> None:
        """Applique les protections OS natives dès que le handle fenêtre existe."""
        hwnd = int(self.winId())
        if not hwnd or hwnd == self._configured_hwnd:
            return

        applied = True
        if sys.platform == "win32":
            applied = _apply_windows_overlay_flags(hwnd)
        elif sys.platform == "darwin":
            applied = _apply_macos_overlay_flags(hwnd)

        # En cas d'échec avant affichage (pré-show), on retentera une fois lors du showEvent.
        if applied or is_shown:
            self._configured_hwnd = hwnd

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._apply_native_platform_flags(is_shown=True)
        self.reposition()

    def _render_text(self, text: str, color: str) -> None:
        """Met à jour le contenu et recalcule la taille + position en bas à droite."""
        self._set_text_color(color)
        self._label.setText(text)
        self._label.adjustSize()
        self._card.adjustSize()
        layout = self.layout()
        if layout is not None:
            layout.activate()
        self.adjustSize()
        self.reposition()

    def _show_silently(self) -> None:
        """Affiche la fenêtre sans jamais demander le focus ni activer l'application."""
        if not self.isVisible():
            self.show()
        self._apply_native_platform_flags()
        self.reposition()

    def reposition(self) -> None:
        """Ancre l'overlay dans le coin inférieur droit de l'écran principal."""
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return

        geometry = screen.availableGeometry()
        size = self.sizeHint()
        if size.isValid():
            width, height = size.width(), size.height()
            self.resize(width, height)
        else:
            width, height = self.width(), self.height()

        x = geometry.x() + geometry.width() - width - self._margin
        y = geometry.y() + geometry.height() - height - self._margin
        self.move(QPoint(x, y))

    def show_loading(self) -> None:
        """Affiche l'indicateur minimaliste pendant l'analyse IA."""
        self._clear_timer.stop()
        self._is_loading = True
        self._render_text("...", self.COLOR_MUTED)
        self._show_silently()

    def show_answer(self, text: str) -> None:
        """Affiche la réponse concise et lance le minuteur d'effacement automatique."""
        self._clear_timer.stop()
        self._is_loading = False
        cleaned = text.strip() or "Aucune réponse détectée"
        self._last_answer = cleaned
        self._render_text(cleaned, self.COLOR_ANSWER)
        self._show_silently()

        if self._auto_clear_ms > 0:
            self._clear_timer.start(self._auto_clear_ms)

    def show_error(self, message: str) -> None:
        """Affiche un message d'erreur bref puis masque l'overlay automatiquement."""
        self._clear_timer.stop()
        self._is_loading = False
        cleaned = message.strip() or "Erreur d'analyse"
        self._render_text(cleaned, self.COLOR_ERROR)
        self._show_silently()

        timeout_ms = min(self._auto_clear_ms, 8000) if self._auto_clear_ms > 0 else 6000
        self._clear_timer.start(timeout_ms)

    def show_status(self, message: str, duration_ms: int = 3000) -> None:
        """Affiche brièvement un statut discret (ex. démarrage prêt)."""
        self._clear_timer.stop()
        self._render_text(message, self.COLOR_MUTED)
        self._show_silently()

        if duration_ms > 0:
            self._clear_timer.start(duration_ms)

    def clear_and_hide(self) -> None:
        """Efface le texte affiché et masque immédiatement l'overlay."""
        self._clear_timer.stop()
        self._is_loading = False
        self.hide()
        self._label.setText("")

    def toggle_visibility(self) -> None:
        """Masque ou réaffiche instantanément l'overlay via le raccourci Alt+H."""
        if self.isVisible():
            self._clear_timer.stop()
            self.hide()
            return

        if self._is_loading:
            self._render_text("...", self.COLOR_MUTED)
            self._show_silently()
        elif self._last_answer:
            self._render_text(self._last_answer, self.COLOR_ANSWER)
            self._show_silently()
            if self._auto_clear_ms > 0:
                self._clear_timer.start(self._auto_clear_ms)
        else:
            self.show_status("Prêt", duration_ms=3000)
