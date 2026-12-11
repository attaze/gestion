"""Écouteur global de raccourcis clavier via pynput dans un thread séparé."""

from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Dict, Optional

from PyQt6.QtCore import QObject, pyqtSignal
from pynput import keyboard

logger = logging.getLogger(__name__)

_MODIFIER_ALIASES = {
    "alt": "<alt>",
    "<alt>": "<alt>",
    "option": "<alt>",
    "<option>": "<alt>",
    "alt_l": "<alt_l>",
    "<alt_l>": "<alt_l>",
    "alt_r": "<alt_r>",
    "<alt_r>": "<alt_r>",
    "ctrl": "<ctrl>",
    "<ctrl>": "<ctrl>",
    "control": "<ctrl>",
    "<control>": "<ctrl>",
    "shift": "<shift>",
    "<shift>": "<shift>",
    "cmd": "<cmd>",
    "<cmd>": "<cmd>",
    "command": "<cmd>",
    "super": "<cmd>",
    "win": "<cmd>",
    "meta": "<cmd>",
}

_SPECIAL_KEYS = {
    "space",
    "enter",
    "return",
    "tab",
    "esc",
    "escape",
    "backspace",
    "delete",
    "home",
    "end",
    "page_up",
    "page_down",
    "up",
    "down",
    "left",
    "right",
    *(f"f{i}" for i in range(1, 21)),
}


def normalize_hotkey(shortcut: str) -> str:
    """Convertit un raccourci lisible (ex. 'Alt + Q') au format pynput ('<alt>+q')."""
    if not shortcut or not shortcut.strip():
        raise ValueError("Le raccourci clavier ne peut pas être vide.")

    raw_parts = [part.strip().lower() for part in shortcut.split("+") if part.strip()]
    if not raw_parts:
        raise ValueError(f"Raccourci invalide : {shortcut!r}")

    normalized: list[str] = []
    for part in raw_parts:
        if part in _MODIFIER_ALIASES:
            normalized.append(_MODIFIER_ALIASES[part])
            continue

        stripped = part.strip("<>")
        if stripped in _MODIFIER_ALIASES:
            normalized.append(_MODIFIER_ALIASES[stripped])
        elif stripped in _SPECIAL_KEYS:
            key_name = "enter" if stripped == "return" else ("esc" if stripped == "escape" else stripped)
            normalized.append(f"<{key_name}>")
        elif len(stripped) == 1:
            normalized.append(stripped)
        else:
            normalized.append(part if (part.startswith("<") and part.endswith(">")) else f"<{stripped}>")

    combo = "+".join(normalized)
    # Valide immédiatement la syntaxe auprès de pynput.
    keyboard.HotKey.parse(combo)
    return combo


class HotkeyManager(QObject):
    """Écoute les raccourcis système sans voler le focus et émet des signaux Qt thread-safe."""

    capture_triggered = pyqtSignal()
    toggle_triggered = pyqtSignal()
    quit_triggered = pyqtSignal()

    def __init__(
        self,
        capture_hotkey: str = "Alt+Q",
        toggle_hotkey: str = "Alt+H",
        quit_hotkey: str = "Alt+X",
        debounce_seconds: float = 0.35,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self.capture_combo = normalize_hotkey(capture_hotkey)
        self.toggle_combo = normalize_hotkey(toggle_hotkey)
        self.quit_combo = normalize_hotkey(quit_hotkey)

        combos = [self.capture_combo, self.toggle_combo, self.quit_combo]
        if len(set(combos)) != len(combos):
            raise ValueError(
                f"Les raccourcis doivent être distincts : capture={self.capture_combo}, "
                f"toggle={self.toggle_combo}, quit={self.quit_combo}"
            )

        self._debounce_seconds = max(0.0, debounce_seconds)
        self._last_fired: Dict[str, float] = {}
        self._lock = threading.Lock()
        self._listener: Optional[keyboard.GlobalHotKeys] = None

    def _make_debounced_callback(self, action_name: str, callback: Callable[[], None]) -> Callable[[], None]:
        def _handler() -> None:
            now = time.monotonic()
            with self._lock:
                last = self._last_fired.get(action_name, 0.0)
                if now - last < self._debounce_seconds:
                    return
                self._last_fired[action_name] = now

            logger.debug("Raccourci déclenché : %s", action_name)
            callback()

        return _handler

    def start(self) -> None:
        """Démarre l'écouteur global dans son propre thread d'arrière-plan."""
        if self._listener is not None and self._listener.is_alive():
            return

        hotkey_map = {
            self.capture_combo: self._make_debounced_callback("capture", self.capture_triggered.emit),
            self.toggle_combo: self._make_debounced_callback("toggle", self.toggle_triggered.emit),
            self.quit_combo: self._make_debounced_callback("quit", self.quit_triggered.emit),
        }

        self._listener = keyboard.GlobalHotKeys(hotkey_map)
        self._listener.daemon = True
        self._listener.start()
        logger.info(
            "Raccourcis globaux actifs : capture=%s | masquer/afficher=%s | quitter=%s",
            self.capture_combo,
            self.toggle_combo,
            self.quit_combo,
        )

    def stop(self) -> None:
        """Arrête proprement l'écouteur global de raccourcis."""
        listener = self._listener
        self._listener = None
        if listener is None:
            return

        try:
            listener.stop()
            if listener.is_alive() and threading.current_thread() is not listener:
                listener.join(timeout=1.5)
        except Exception as exc:
            logger.debug("Erreur mineure lors de l'arrêt de l'écouteur clavier : %s", exc)
