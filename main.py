"""Point d'entrée de l'assistant QCM discret en overlay PyQt6."""

from __future__ import annotations

import logging
import os
import signal
import sys
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv
from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtWidgets import QApplication

from ai_client import AnalysisWorker, GeminiQCMClient
from hotkeys import HotkeyManager
from overlay import OverlayWindow

logger = logging.getLogger(__name__)


def _env_float(name: str, default: float, min_val: float, max_val: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw.strip())
    except ValueError:
        logger.warning("Variable %s=%r invalide, valeur par défaut %.2f utilisée.", name, raw, default)
        return default
    return max(min_val, min(max_val, value))


def _env_int(name: str, default: int, min_val: int, max_val: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        logger.warning("Variable %s=%r invalide, valeur par défaut %d utilisée.", name, raw, default)
        return default
    return max(min_val, min(max_val, value))


@dataclass(frozen=True)
class AppConfig:
    """Configuration chargée depuis les variables d'environnement / fichier .env."""

    gemini_api_key: str
    gemini_model: str
    overlay_opacity: float
    auto_clear_seconds: float
    overlay_margin: int
    hotkey_capture: str
    hotkey_toggle: str
    hotkey_quit: str
    monitor_index: int
    jpeg_quality: int
    max_image_width: int
    log_level: str

    @classmethod
    def from_env(cls) -> "AppConfig":
        load_dotenv()
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
            overlay_opacity=_env_float("OVERLAY_OPACITY", 0.65, 0.10, 1.00),
            auto_clear_seconds=_env_float("AUTO_CLEAR_SECONDS", 12.0, 0.0, 300.0),
            overlay_margin=_env_int("OVERLAY_MARGIN", 16, 0, 200),
            hotkey_capture=os.getenv("HOTKEY_CAPTURE", "Alt+Q").strip() or "Alt+Q",
            hotkey_toggle=os.getenv("HOTKEY_TOGGLE", "Alt+H").strip() or "Alt+H",
            hotkey_quit=os.getenv("HOTKEY_QUIT", "Alt+X").strip() or "Alt+X",
            monitor_index=_env_int("MONITOR_INDEX", 1, 0, 16),
            jpeg_quality=_env_int("JPEG_QUALITY", 85, 30, 95),
            max_image_width=_env_int("MAX_IMAGE_WIDTH", 1920, 0, 7680),
            log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO",
        )


class QCMAssistantController(QObject):
    """Orchestre les raccourcis globaux, l'overlay et les appels asynchrones à Gemini."""

    def __init__(self, app: QApplication, config: AppConfig) -> None:
        super().__init__()
        self._app = app
        self._config = config
        self._shutting_down = False
        self._active_worker: Optional[AnalysisWorker] = None

        self.overlay = OverlayWindow(
            opacity=config.overlay_opacity,
            auto_clear_seconds=config.auto_clear_seconds,
            margin=config.overlay_margin,
        )
        self.ai_client = GeminiQCMClient(
            api_key=config.gemini_api_key,
            model_name=config.gemini_model,
        )
        self.hotkeys = HotkeyManager(
            capture_hotkey=config.hotkey_capture,
            toggle_hotkey=config.hotkey_toggle,
            quit_hotkey=config.hotkey_quit,
            parent=self,
        )

        self.hotkeys.capture_triggered.connect(self.handle_capture)
        self.hotkeys.toggle_triggered.connect(self.handle_toggle)
        self.hotkeys.quit_triggered.connect(self.shutdown)

    def start(self) -> None:
        """Démarre l'écoute des raccourcis et affiche brièvement un indicateur discret."""
        if not self._config.gemini_api_key:
            logger.warning(
                "GEMINI_API_KEY est vide. Copiez .env.example vers .env et renseignez votre clé API."
            )

        self.hotkeys.start()
        self.overlay.show_status(f"Prêt · {self._config.hotkey_capture}", duration_ms=2500)
        logger.info(
            "Assistant démarré (modèle=%s). Raccourcis : %s (analyser) | %s (masquer) | %s (quitter).",
            self._config.gemini_model,
            self._config.hotkey_capture,
            self._config.hotkey_toggle,
            self._config.hotkey_quit,
        )

    def handle_capture(self) -> None:
        """Déclenche une capture écran en mémoire + analyse Gemini asynchrone."""
        if self._shutting_down:
            return

        if self._active_worker is not None and self._active_worker.isRunning():
            logger.debug("Analyse déjà en cours, déclenchement ignoré.")
            return

        if not self._config.gemini_api_key:
            self.overlay.show_error("Clé GEMINI_API_KEY manquante (.env)")
            return

        self.overlay.show_loading()

        worker = AnalysisWorker(
            ai_client=self.ai_client,
            monitor_index=self._config.monitor_index,
            jpeg_quality=self._config.jpeg_quality,
            max_image_width=self._config.max_image_width,
            parent=self,
        )
        worker.result_ready.connect(self._on_analysis_result)
        worker.error_occurred.connect(self._on_analysis_error)
        worker.finished.connect(self._on_worker_finished)
        worker.finished.connect(worker.deleteLater)

        self._active_worker = worker
        worker.start()

    def _on_analysis_result(self, answer: str) -> None:
        if not self._shutting_down:
            logger.info("Réponse IA : %s", answer.replace("\n", " | "))
            self.overlay.show_answer(answer)

    def _on_analysis_error(self, message: str) -> None:
        if not self._shutting_down:
            self.overlay.show_error(message)

    def _on_worker_finished(self) -> None:
        self._active_worker = None

    def handle_toggle(self) -> None:
        """Masque ou réaffiche instantanément l'overlay."""
        if not self._shutting_down:
            self.overlay.toggle_visibility()

    def shutdown(self) -> None:
        """Ferme proprement les threads, l'overlay et l'application Qt."""
        if self._shutting_down:
            return
        self._shutting_down = True
        logger.info("Fermeture propre de l'application...")

        self.hotkeys.stop()

        if self._active_worker is not None and self._active_worker.isRunning():
            self._active_worker.requestInterruption()
            self._active_worker.wait(2000)

        self.overlay.clear_and_hide()
        self.overlay.close()
        self._app.quit()


def _configure_logging(level_name: str) -> None:
    level = getattr(logging, level_name, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def main() -> int:
    config = AppConfig.from_env()
    _configure_logging(config.log_level)

    app = QApplication(sys.argv)
    app.setApplicationName("QCM Overlay Assistant")
    # Indispensable : l'application doit rester active même quand l'overlay est masqué.
    app.setQuitOnLastWindowClosed(False)

    try:
        controller = QCMAssistantController(app, config)
    except ValueError as exc:
        logger.error("Configuration invalide : %s", exc)
        return 1

    # Autorise un arrêt propre par Ctrl+C depuis le terminal.
    signal.signal(signal.SIGINT, lambda *_: QTimer.singleShot(0, controller.shutdown))
    sigint_timer = QTimer()
    sigint_timer.start(500)
    sigint_timer.timeout.connect(lambda: None)

    controller.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
