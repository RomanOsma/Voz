"""Push-to-talk opcional para OpenCode (TUI y Desktop) en Windows.

Con entrada.json -> "modo": "hex" no hace nada (usas la app hex como ahora).
Con "modo": "propio", mantén pulsada la tecla configurada (por defecto F8):
  - al pulsar: empieza a grabar el micrófono
  - al soltar: transcribe en el servidor local (/escuchar, faster-whisper CPU)
    y pega el texto en el campo activo de OpenCode (portapapeles + Ctrl+V).

Dependencias opcionales: ver requirements-opcional.txt.
No usa GPU ni VRAM (faster-whisper corre en CPU e int8).
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ENTRADA_PATH = RAIZ / "entrada.json"

TECLAS_ESPECIALES = {
    "f1": "f1", "f2": "f2", "f3": "f3", "f4": "f4",
    "f5": "f5", "f6": "f6", "f7": "f7", "f8": "f8",
    "f9": "f9", "f10": "f10", "f11": "f11", "f12": "f12",
    "espacio": "space", "space": "space",
}


def leer_config() -> dict:
    with ENTRADA_PATH.open("r", encoding="utf-8") as f:
        cfg = json.load(f)
    return {
        "modo": str(cfg.get("modo", "hex")).lower(),
        "tecla": TECLAS_ESPECIALES.get(str(cfg.get("tecla", "f8")).lower(), "f8"),
        "modelo_whisper": str(cfg.get("modelo_whisper", "small")),
        "idioma": str(cfg.get("idioma", "es")),
    }


def pegar_texto(texto: str) -> None:
    """Copia al portapapeles y pulsa Ctrl+V en la ventana activa."""
    import pyperclip
    from pynput import keyboard

    pyperclip.copy(texto)
    time.sleep(0.08)
    control = keyboard.Controller()
    with control.pressed(keyboard.Key.ctrl):
        control.press("v")
        control.release("v")


def transcribir(audio: bytes, cfg: dict) -> str:
    import base64
    import io
    import wave

    import voz_cli

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(audio)
    res = voz_cli.peticion("POST", "/escuchar", {
        "audio_base64": base64.b64encode(buf.getvalue()).decode("ascii"),
        "modelo": cfg["modelo_whisper"],
    })
    return str(res.get("texto", "")).strip()


def main() -> int:
    cfg = leer_config()
    if cfg["modo"] != "propio":
        print("[voz] Entrada configurada en modo 'hex' (tal como pediste).")
        print("[voz] Para usar el micro propio con push-to-talk:")
        print("      1) instala requirements-opcional.txt")
        print("      2) cambia 'modo' a 'propio' en D:\\proyectos\\Voz\\entrada.json")
        print("      3) ejecuta micro.bat y mantén pulsada la tecla configurada")
        return 0

    try:
        import sounddevice as sd  # noqa: F401
        from pynput import keyboard
    except ImportError as e:
        print(f"[voz] Falta una dependencia opcional: {e}. Instala requirements-opcional.txt")
        return 1

    nombre_tecla = cfg["tecla"]
    print(
        f"[voz] Push-to-talk activo: mantén pulsada {nombre_tecla.upper()} para hablar "
        "(Ctrl+C para salir).",
        flush=True,
    )

    estado = {"grabando": False, "chunks": [], "parar": threading.Event()}

    def grabar_y_dictar() -> None:
        with sd.InputStream(samplerate=16000, channels=1, dtype="int16", callback=cb):
            while not estado["parar"].is_set():
                time.sleep(0.05)
        audio = b"".join(estado["chunks"])
        estado["grabando"] = False
        if len(audio) < 3200:  # menos de 0,1 s: ignora toques accidentales
            return
        try:
            texto = transcribir(audio, cfg)
            if texto:
                pegar_texto(texto)
                print(f"[voz] Dictado: {texto}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[voz] Error al dictar: {e}", flush=True)

    def cb(indata, frames, time_info, status):  # noqa: ARG001
        if estado["grabando"]:
            estado["chunks"].append(bytes(indata))

    def al_pulsar(key):
        if getattr(key, "name", None) != nombre_tecla or estado["grabando"]:
            return True
        estado["parar"].clear()
        estado["chunks"] = []
        estado["grabando"] = True
        print("[voz] Grabando…", flush=True)
        threading.Thread(target=grabar_y_dictar, daemon=True).start()
        return True

    def al_soltar(key):
        if getattr(key, "name", None) == nombre_tecla and estado["grabando"]:
            estado["parar"].set()
            print("[voz] Transcribiendo…", flush=True)
        return True

    try:
        with keyboard.Listener(on_press=al_pulsar, on_release=al_soltar) as listener:
            listener.join()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
