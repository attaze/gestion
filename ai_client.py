"""Capture d'écran en mémoire (mss + Pillow) et analyse QCM asynchrone via Google Gemini."""

from __future__ import annotations

import io
import logging
from typing import Optional

import mss
from google import genai
from google.genai import types
from PIL import Image
from PyQt6.QtCore import QObject, QThread, pyqtSignal

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Tu analyses une capture d'écran contenant un QCM. Identifie la question visible "
    "et les choix proposés. Réponds de manière ultra-concise : indique uniquement la "
    "lettre/numéro et le début de la bonne réponse (ex: 'B - Mitose'). S'il y a "
    "plusieurs réponses possibles, liste-les brièvement. N'ajoute aucune phrase "
    "d'introduction."
)

USER_PROMPT = "Analyse ce QCM et indique uniquement la ou les bonnes réponses."


def capture_screen_jpeg(
    monitor_index: int = 1,
    jpeg_quality: int = 85,
    max_width: int = 1920,
) -> bytes:
    """Capture l'écran principal entièrement en mémoire et retourne des octets JPEG."""
    quality = max(30, min(95, jpeg_quality))

    with mss.mss() as sct:
        monitors = sct.monitors
        if 0 <= monitor_index < len(monitors):
            target_monitor = monitors[monitor_index]
        elif len(monitors) > 1:
            target_monitor = monitors[1]
        else:
            target_monitor = monitors[0]

        screenshot = sct.grab(target_monitor)
        image = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")

    if max_width > 0 and image.width > max_width:
        scale = max_width / float(image.width)
        new_height = max(1, round(image.height * scale))
        image = image.resize((max_width, new_height), Image.Resampling.LANCZOS)

    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


class GeminiQCMClient:
    """Client léger pour envoyer une capture JPEG à l'API Google Gemini (google-genai)."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-3.5-flash-lite",
        system_prompt: str = SYSTEM_PROMPT,
    ) -> None:
        self.api_key = api_key.strip()
        self.model_name = model_name.strip() or "gemini-3.5-flash-lite"
        self.system_prompt = system_prompt
        self._client: Optional[genai.Client] = None

    def _get_client(self) -> genai.Client:
        if not self.api_key:
            raise ValueError("Clé GEMINI_API_KEY manquante dans .env")
        if self._client is None:
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def analyze_image(self, jpeg_bytes: bytes) -> str:
        """Envoie l'image JPEG à Gemini et retourne la réponse ultra-concise."""
        client = self._get_client()
        response = client.models.generate_content(
            model=self.model_name,
            contents=[
                types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                USER_PROMPT,
            ],
            config=types.GenerateContentConfig(
                system_instruction=self.system_prompt,
                temperature=0.1,
            ),
        )
        text = (getattr(response, "text", None) or "").strip()
        return text or "Aucune réponse détectée"


class AnalysisWorker(QThread):
    """Thread asynchrone exécutant la capture écran et l'appel réseau Gemini sans bloquer l'UI."""

    result_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(
        self,
        ai_client: GeminiQCMClient,
        monitor_index: int = 1,
        jpeg_quality: int = 85,
        max_image_width: int = 1920,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._ai_client = ai_client
        self._monitor_index = monitor_index
        self._jpeg_quality = jpeg_quality
        self._max_image_width = max_image_width

    def run(self) -> None:
        try:
            jpeg_bytes = capture_screen_jpeg(
                monitor_index=self._monitor_index,
                jpeg_quality=self._jpeg_quality,
                max_width=self._max_image_width,
            )
            logger.debug("Capture écran encodée en mémoire (%d Ko).", len(jpeg_bytes) // 1024)

            if self.isInterruptionRequested():
                return

            answer = self._ai_client.analyze_image(jpeg_bytes)

            if self.isInterruptionRequested():
                return

            self.result_ready.emit(answer)
        except ValueError as exc:
            logger.error("Erreur de configuration IA : %s", exc)
            self.error_occurred.emit(str(exc))
        except Exception as exc:
            logger.exception("Erreur lors de la capture ou de l'appel Gemini.")
            self.error_occurred.emit(self._format_error(exc))

    @staticmethod
    def _format_error(exc: Exception) -> str:
        raw = str(exc).lower()
        if "api_key" in raw or "api key" in raw or "401" in raw or "403" in raw:
            return "Erreur API : clé invalide"
        if "404" in raw or "not_found" in raw or "no longer available" in raw:
            return "Erreur API : modèle indisponible"
        if "429" in raw or "quota" in raw or "resource_exhausted" in raw:
            return "Erreur API : quota dépassé"
        if "timeout" in raw or "timed out" in raw:
            return "Erreur réseau : délai dépassé"
        if "connection" in raw or "dns" in raw or "network" in raw:
            return "Erreur réseau : hors ligne"
        return f"Erreur : {type(exc).__name__}"
