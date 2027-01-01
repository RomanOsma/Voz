"""Motor de voz local del workspace D:\\proyectos.

Sintesis (TTS): edge (acentos regionales, requiere internet), kokoro (local ligero)
y qwen3 (local a medida, acento y caracter por instruccion).
Transcripcion (STT): faster-whisper en CPU, bajo demanda y opcional.

Sin secretos en archivos: Edge TTS y los modelos locales no usan claves.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import tempfile
import threading
import wave
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PERFILES_PATH = RAIZ / "perfiles.json"
ESTADO_PATH = RAIZ / "estado.json"
MODELOS_PATH = RAIZ / "modelos"
MAX_CARACTERES = 550

HF_CACHE = Path.home() / ".cache" / "huggingface" / "hub"

_MOTORES_CACHE: dict[str, object] = {}
_CACHE_LOCK = threading.Lock()
_EDGE_LOCK = threading.Lock()


def cargar_perfiles() -> dict:
    with PERFILES_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def leer_estado() -> dict:
    por_defecto = cargar_perfiles()["por_defecto"]
    estado = {"activado": True, "perfil": por_defecto}
    if ESTADO_PATH.exists():
        try:
            with ESTADO_PATH.open("r", encoding="utf-8") as f:
                guardado = json.load(f)
            if isinstance(guardado, dict):
                if isinstance(guardado.get("activado"), bool):
                    estado["activado"] = guardado["activado"]
                if guardado.get("perfil") in cargar_perfiles()["perfiles"]:
                    estado["perfil"] = guardado["perfil"]
        except (OSError, ValueError):
            pass
    return estado


def guardar_estado(estado: dict) -> dict:
    actual = leer_estado()
    actual.update({k: v for k, v in estado.items() if k in ("activado", "perfil")})
    perfiles = cargar_perfiles()["perfiles"]
    if actual["perfil"] not in perfiles:
        raise ValueError(f"Perfil desconocido: {actual['perfil']}")
    temporal = ESTADO_PATH.with_suffix(".tmp")
    with temporal.open("w", encoding="utf-8") as f:
        json.dump(actual, f, ensure_ascii=False, indent=2)
    temporal.replace(ESTADO_PATH)
    return actual


def resolver_perfil(nombre: str | None = None, agente: str | None = None) -> tuple[str, dict]:
    data = cargar_perfiles()
    perfiles = data["perfiles"]
    if nombre is not None:
        if nombre not in perfiles:
            raise ValueError(f"Perfil desconocido: {nombre}. Disponibles: {', '.join(perfiles)}")
        return nombre, perfiles[nombre]
    if agente and agente in data.get("agentes", {}):
        elegido = data["agentes"][agente]
        if elegido in perfiles:
            return elegido, perfiles[elegido]
    elegido = leer_estado()["perfil"]
    return elegido, perfiles[elegido]


def limpiar_texto(texto: str, max_caracteres: int = MAX_CARACTERES) -> str:
    """Deja solo prosa legible: sin codigo, tablas, rutas ni markdown."""
    if not texto:
        return ""
    s = re.sub(r"```.*?```", " ", texto, flags=re.DOTALL)
    s = re.sub(r"`[^`\n]+`", " ", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"^\s*\|.*\|\s*$", " ", s, flags=re.MULTILINE)
    s = re.sub(r"^\s{4,}.*$", " ", s, flags=re.MULTILINE)
    s = re.sub(r"[A-Za-z]:\\[^\s]+", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"^#{1,6}\s*", "", s, flags=re.MULTILINE)
    s = re.sub(r"^\s*[-*+]\s+", "", s, flags=re.MULTILINE)
    s = re.sub(r"[*_~>]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > max_caracteres:
        corte = s[:max_caracteres]
        ultimo = max(corte.rfind("."), corte.rfind(","), corte.rfind(";"))
        if ultimo > max_caracteres // 2:
            corte = corte[: ultimo + 1]
        s = corte.rstrip() + "…"
    return s


_FRASES_DISCURSO = (
    "cabe destacar|cabe señalar|es importante señalar|es importante destacar|"
    "es importante tener en cuenta|hay que tener en cuenta|"
    "vale la pena señalar|vale la pena destacar|en conclusión|en resumen|"
    "en definitiva|para concluir|por otro lado|por otra parte|"
    "por supuesto|claro que sí"
)
_FRASES_SOLO_INICIO = "muy bien|perfecto|excelente|de acuerdo|a continuación"
_LIMITE_FRASE = {"amiga": 120, "claro": 170}


def modo_humanizar(perfil: dict | None) -> str:
    """Modo de humanizado de un perfil: 'amiga' (conversacional) o 'claro'."""
    if not isinstance(perfil, dict):
        return "claro"
    modo = str(perfil.get("humanizar_modo") or perfil.get("estilo") or "").lower()
    return "amiga" if "amiga" in modo else "claro"


def _normalizar_modo(modo) -> str:
    if isinstance(modo, dict):
        return modo_humanizar(modo)
    return "amiga" if "amiga" in str(modo or "").lower() else "claro"


def _subir_letra(texto: str, indice: int) -> str:
    if 0 <= indice < len(texto):
        return texto[:indice] + texto[indice].upper() + texto[indice + 1:]
    return texto


def _quitar_muletillas(s: str) -> str:
    # Al inicio de frase: se quita la muletilla y se sube la letra siguiente.
    patron_inicio = re.compile(
        r"(?i)(^|[.!?]\s+)(?:"
        + _FRASES_DISCURSO
        + "|"
        + _FRASES_SOLO_INICIO
        + r")\b(?:\s+que)?\s*[,.:]?\s+(?P<letra>[A-Za-zÁÉÍÓÚÜÑáéíóúüñ])"
    )
    s = patron_inicio.sub(lambda m: m.group(1) + m.group("letra").upper(), s)
    # En mitad de frase: solo marcadores de discurso, sin tocar adjetivos.
    patron_medio = re.compile(
        r"(?i)\b(?:"
        + _FRASES_DISCURSO
        + r")\b(?:\s+que)?\s*[,.:]?\s*"
    )
    return patron_medio.sub("", s)


def _partir_frase_larga(frase: str, maximo: int) -> str:
    while len(frase) > maximo:
        # Corte preferido: una conjunción coordinante tras una coma.
        m = re.search(r"(?i),\s+(y|pero|así que)\s+", frase[maximo // 2:])
        if m:
            corte = maximo // 2 + m.start(1)
            frase = frase[: maximo // 2 + m.start()] + ". " + _subir_letra(
                frase[corte:], 0
            )
            continue
        # Si no hay conjunción, partir en la última coma que quepa.
        corte = frase.rfind(",", maximo // 2, maximo)
        if corte == -1:
            break
        frase = frase[:corte] + ". " + _subir_letra(frase[corte + 1:].lstrip(), 0)
    return frase


def _partir_frases_largas(s: str, maximo: int) -> str:
    partes = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÜÑ¿¡])", s)
    return " ".join(
        _partir_frase_larga(p.strip(), maximo) for p in partes if p.strip()
    )


def humanizar_texto(texto: str, modo=None) -> str:
    """Da un ritmo mas conversacional al texto antes de pronunciarlo.

    No inventa ni cambia el contenido: solo quita formulas rigidas y suaviza
    los signos que hacen que el TTS suene a lectura (dos puntos, guiones).

    Modos (inspirados en los estilos de los humanizadores web, pero en
    local y sin reescribir): ``amiga`` parte antes las frases largas para
    un tono cercano; ``claro`` conserva frases mas largas y ordenadas.
    """
    if not texto:
        return ""
    limite = _LIMITE_FRASE[_normalizar_modo(modo)]
    s = re.sub(r"(?<!\d):(?!\d)", ",", texto)
    s = re.sub(r"[;—–]", ",", s)
    s = re.sub(r"!{2,}", "!", s)
    s = re.sub(r"\?{2,}", "?", s)
    s = re.sub(r"\s*,\s*,+", ", ", s)
    s = _quitar_muletillas(s)
    s = re.sub(r"\s*,\s*,+", ", ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = _partir_frases_largas(s, limite)
    return re.sub(r"\s+", " ", s).strip()


async def _sintetizar_edge(texto: str, perfil: dict, salida: Path) -> None:
    import edge_tts

    comm = edge_tts.Communicate(
        texto,
        voice=perfil["voz"],
        rate=perfil.get("rate", "+0%"),
        pitch=perfil.get("pitch", "+0Hz"),
        volume=perfil.get("volume", "+0%"),
    )
    with _EDGE_LOCK:
        await comm.save(str(salida))


async def _sintetizar_kokoro(texto: str, perfil: dict, salida: Path) -> None:
    import soundfile as sf
    from kokoro import KPipeline

    kokoro_local = MODELOS_PATH / "kokoro" / "cache"
    repo_id = str(kokoro_local) if kokoro_local.exists() else "hexgrad/Kokoro-82M"
    with _CACHE_LOCK:
        pipe = _MOTORES_CACHE.get("kokoro")
        if pipe is None:
            pipe = KPipeline(lang_code="e", repo_id=repo_id)
            _MOTORES_CACHE["kokoro"] = pipe
    generator = pipe(texto, voice=perfil.get("voz", "em_alex"), speed=float(perfil.get("speed", 1.0)))
    chunks = []
    for _, _, audio in generator:
        chunks.append(audio)
    if not chunks:
        raise RuntimeError("Kokoro no devolvio audio")
    import numpy as np

    sf.write(str(salida), np.concatenate(chunks), 24000)


async def _sintetizar_qwen3(texto: str, perfil: dict, salida: Path) -> None:
    from qwen_tts import Qwen3TTSModel

    modelo_id = perfil.get("modelo", "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign")
    device = perfil.get("device", "cpu")
    qwen_local = MODELOS_PATH / "qwen3" / "cache"
    if qwen_local.exists():
        modelo_id = str(qwen_local)
    clave = f"qwen3:{modelo_id}:{device}"
    with _CACHE_LOCK:
        modelo = _MOTORES_CACHE.get(clave)
        if modelo is None:
            modelo = Qwen3TTSModel.from_pretrained(modelo_id, device_map=device, dtype="bfloat16" if device != "cpu" else "float32")
            _MOTORES_CACHE[clave] = modelo
    instruccion = perfil.get("instruccion", "Habla en español con tono cálido y natural.")
    wavs, sample_rate = modelo.generate_voice_design(
        text=texto,
        language="Spanish",
        instruct=instruccion,
    )
    import soundfile as sf
    import torch

    audio = wavs[0]
    if isinstance(audio, torch.Tensor):
        audio = audio.cpu().numpy()
    if audio.ndim > 1:
        audio = audio.mean(axis=-1)
    sf.write(str(salida), audio, sample_rate)


_SINTETIZADORES = {
    "edge": _sintetizar_edge,
    "kokoro": _sintetizar_kokoro,
    "qwen3": _sintetizar_qwen3,
}


async def sintetizar(texto: str, perfil: dict, salida: Path) -> Path:
    motor = perfil.get("motor")
    if motor not in _SINTETIZADORES:
        raise ValueError(f"Motor de voz desconocido: {motor}")
    salida.parent.mkdir(parents=True, exist_ok=True)
    await _SINTETIZADORES[motor](texto, perfil, salida)
    return salida


def sintetizar_sync(texto: str, perfil: dict, salida: Path) -> Path:
    return asyncio.run(sintetizar(texto, perfil, salida))


def reproducir(ruta: Path | str) -> None:
    ruta = str(Path(ruta).resolve())
    if sys.platform == "win32":
        # winsound.PlaySound acepta MP3 sin error pero no lo hace sonar en este
        # equipo; el reproductor nativo de Windows (WPF) sí lo reproduce.
        import subprocess

        helper = Path(__file__).resolve().parent / "reproducir.ps1"
        if helper.exists():
            res = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                 "-File", str(helper), "-Ruta", ruta],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if res.returncode == 0:
                return
        import winsound

        winsound.PlaySound(ruta, winsound.SND_FILENAME)
    elif sys.platform == "darwin":
        import subprocess

        subprocess.run(["afplay", ruta], check=True)
    else:
        import subprocess

        subprocess.run(["paplay", ruta], check=True)


def limpiar_cache() -> dict:
    """Libera los modelos locales cargados en memoria (Qwen3, Kokoro, Whisper).

    Devuelve cuántos motores se descartaron. Edge TTS no usa cache local, así que
    no se ve afectado.
    """
    import gc

    with _CACHE_LOCK:
        n = len(_MOTORES_CACHE)
        _MOTORES_CACHE.clear()
    gc.collect()
    return {"liberados": n}


def transcribir(audio: bytes, cfg: dict) -> str:
    """Transcribe audio WAV/PCM en CPU con faster-whisper (bajo demanda).

    cfg debe contener "modelo_whisper" con el nombre del modelo (ej. "small").

    Se lee el WAV desde memoria con soundfile y se pasa como array numpy a
    faster-whisper, evitando av/PyAV (que fallaba con metadata_errors).
    """
    from faster_whisper import WhisperModel
    import soundfile as sf
    import io
    import numpy as np

    modelo_nombre = str(cfg.get("modelo_whisper", "small"))
    with _CACHE_LOCK:
        modelo = _MOTORES_CACHE.get("whisper")
        if modelo is None:
            modelo = WhisperModel(
                modelo_nombre, device="cpu", compute_type="int8",
            )
            _MOTORES_CACHE["whisper"] = modelo

    audio_array, sample_rate = sf.read(io.BytesIO(audio))
    if audio_array.ndim > 1:
        audio_array = audio_array.mean(axis=1)
    if audio_array.dtype != np.float32:
        audio_array = audio_array.astype(np.float32)
    pico = float(np.abs(audio_array).max())
    if pico > 1.0:
        audio_array = audio_array / pico

    segmentos, _ = modelo.transcribe(audio_array, language="es", vad_filter=True)
    return " ".join(seg.text.strip() for seg in segmentos).strip()
