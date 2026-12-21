"""Transcripción de voz local con faster-whisper. El modelo se carga en la precarga o al usarlo por primera vez.

Corre en la GPU NVIDIA si hay una y están las bibliotecas de CUDA (cuBLAS 12 y cuDNN 9; en Windows basta
`pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"`); si no, en CPU. Se decide con WHISPER_DEVICE (auto, cpu o
cuda; ver settings). Medido con el modelo small en una RTX 4070 Laptop: unos 5 s por pregunta en CPU, menos de 1 s en GPU.
"""
import logging
import os
import sys
import threading
from pathlib import Path

import numpy as np
from django.conf import settings

log = logging.getLogger(__name__)
ALLOWED = {"es", "en", "pt"}
RATE = 16_000
MIN_SECONDS = 0.6
SILENCE_PEAK = 0.01  # por debajo, el micrófono no captó sonido (mudo o dispositivo equivocado)
# Un tramo con probabilidad de «no hay voz» alta y poca confianza es una alucinación de Whisper sobre ruido
# («Thank you for watching!», «You»): se descarta. La voz real medida da no_speech ≈ 0 y avg_logprob > −0.5.
NO_SPEECH_PROB = 0.4
LOW_LOGPROB = -1.0
# Una sola pasada a temperatura 0: los reintentos a más temperatura (el valor por defecto) multiplicaban el tiempo
# con audio ruidoso (medido: de 5 a 15 s) y no mejoran una pregunta corta.
DECODE = {"beam_size": 3, "temperature": 0.0, "condition_on_previous_text": False, "without_timestamps": True}
_lock = threading.Lock()
_model = None


class TooShort(Exception):
    pass


class SilentAudio(Exception):
    pass


class NoSpeech(Exception):
    pass


def _add_cuda_libraries() -> None:
    """En Windows, las DLL de los paquetes pip nvidia-* no están en el PATH: se añaden para que CTranslate2 las cargue."""
    if sys.platform != "win32":
        return
    try:
        import nvidia
    except ImportError:
        return
    for root in map(Path, nvidia.__path__):
        for bin_dir in root.glob("*/bin"):
            os.add_dll_directory(str(bin_dir))
            os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"


def _load_gpu():
    import ctranslate2
    from faster_whisper import WhisperModel

    if ctranslate2.get_cuda_device_count() == 0:
        raise RuntimeError("sin GPU CUDA")
    _add_cuda_libraries()
    model = WhisperModel(settings.WHISPER_MODEL, device="cuda", compute_type="float16")
    # Las bibliotecas de CUDA se cargan en la primera inferencia: se prueba aquí para poder volver a la CPU.
    list(model.transcribe(np.zeros(RATE, dtype=np.float32), language="es", **DECODE)[0])
    return model


def _load():
    from faster_whisper import WhisperModel

    choice = settings.WHISPER_DEVICE
    if choice in ("auto", "cuda"):
        try:
            model = _load_gpu()
            log.info("Whisper %s en GPU", settings.WHISPER_MODEL)
            return model
        except Exception as exc:
            if choice == "cuda":
                raise
            log.info("Whisper %s en CPU (GPU no disponible: %s)", settings.WHISPER_MODEL, exc)
    return WhisperModel(settings.WHISPER_MODEL, device="cpu", compute_type="int8")


def _get_model():
    global _model
    with _lock:
        if _model is None:
            _model = _load()
        return _model


def warm_up() -> None:
    _get_model()


def _text(segments) -> str:
    kept = [s.text.strip() for s in segments if not (s.no_speech_prob > NO_SPEECH_PROB and s.avg_logprob < LOW_LOGPROB)]
    return " ".join(kept).strip()


def _run(model, audio, vad: bool) -> tuple[str, str]:
    segments, info = model.transcribe(audio, vad_filter=vad, **DECODE)
    language = info.language
    if language not in ALLOWED:  # p. ej. gallego o catalán: se fuerza el idioma soportado por defecto
        language = "es"
        segments, info = model.transcribe(audio, vad_filter=vad, language=language, **DECODE)
    return _text(segments), language


def transcribe(path: str) -> tuple[str, str]:
    from faster_whisper.audio import decode_audio

    audio = decode_audio(path, sampling_rate=RATE)
    seconds = len(audio) / RATE
    peak = float(np.abs(audio).max()) if len(audio) else 0.0
    log.info("Audio recibido: %.1f s, pico %.3f", seconds, peak)
    if seconds < MIN_SECONDS:
        raise TooShort
    if peak < SILENCE_PEAK:
        raise SilentAudio
    if peak < 0.3:  # voz muy baja: se amplifica antes de transcribir
        audio = audio * (0.5 / peak)
    model = _get_model()
    text, language = _run(model, audio, vad=True)
    if not text:  # el detector de voz puede descartar una voz débil; se intenta sin él
        text, language = _run(model, audio, vad=False)
    if not text:
        raise NoSpeech
    return text, language
