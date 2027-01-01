"""Servidor local de voz para OpenCode (solo 127.0.0.1).

Rutas:
  GET  /salud   -> motores, perfiles y estado
  GET  /estado  -> activado, perfil
  POST /estado  -> {"activado": bool, "perfil": str}
  POST /hablar  -> {"texto": str, "perfil": str|null, "agente": str|null, "reproducir": bool}
  POST /escuchar-> {"audio_base64": str, "modelo": "small"} (faster-whisper opcional)
  POST /salir   -> apaga el servidor

Arrancar: python voz_servidor.py
"""

from __future__ import annotations

import base64
import json
import os
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import motor

PUERTO = int(os.environ.get("VOZ_PUERTO", "17890"))
MAX_BODY = 12 * 1024 * 1024

_ultimo_lock = threading.Lock()
_ultimo_audio: dict | None = None
_ultimo_id = 0


class Manejador(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, formato: str, *args) -> None:
        sys.stderr.write("[voz] " + (formato % args) + "\n")

    def _json(self, codigo: int, datos: dict) -> None:
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _cuerpo(self) -> dict:
        longitud = int(self.headers.get("Content-Length", "0"))
        if longitud > MAX_BODY:
            raise ValueError("Cuerpo demasiado grande")
        crudo = self.rfile.read(longitud) if longitud else b"{}"
        return json.loads(crudo.decode("utf-8") or "{}")

    def do_GET(self) -> None:
        if self.path == "/salud":
            data = motor.cargar_perfiles()
            return self._json(200, {
                "ok": True,
                "servicio": "voz",
                "por_defecto": data["por_defecto"],
                "perfiles": list(data["perfiles"].keys()),
                "estado": motor.leer_estado(),
            })
        if self.path == "/estado":
            return self._json(200, {"ok": True, **motor.leer_estado()})
        if self.path == "/ultimo":
            with _ultimo_lock:
                if _ultimo_audio is None:
                    return self._json(200, {"ok": True, "vacio": True})
                return self._json(200, {"ok": True, "vacio": False, **_ultimo_audio})
        if self.path.startswith("/"):
            ruta_relativa = self.path.lstrip("/").split("?")[0]
            archivo = (Path(__file__).resolve().parent / ruta_relativa).resolve()
            raiz = Path(__file__).resolve().parent
            if archivo.is_file() and raiz in archivo.parents:
                return self._enviar_archivo(archivo)
        return self._json(404, {"ok": False, "error": "Ruta no encontrada"})

    def _enviar_archivo(self, ruta: Path) -> None:
        ext = ruta.suffix.lower()
        tipos = {
            ".html": "text/html; charset=utf-8",
            ".htm": "text/html; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".ico": "image/x-icon",
        }
        contenido = ruta.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipos.get(ext, "application/octet-stream"))
        self.send_header("Content-Length", str(len(contenido)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(contenido)

    def do_POST(self) -> None:
        try:
            datos = self._cuerpo()
            if self.path == "/estado":
                cambios = {}
                if "activado" in datos:
                    cambios["activado"] = bool(datos["activado"])
                if "perfil" in datos:
                    cambios["perfil"] = datos["perfil"]
                return self._json(200, {"ok": True, **motor.guardar_estado(cambios)})

            if self.path == "/hablar":
                global _ultimo_audio, _ultimo_id
                estado = motor.leer_estado()
                if not estado["activado"]:
                    return self._json(200, {"ok": True, "omitido": "desactivado"})
                limpio = motor.limpiar_texto(str(datos.get("texto", "")))
                if not limpio:
                    return self._json(200, {"ok": True, "omitido": "sin_texto_legible"})
                nombre, perfil = motor.resolver_perfil(datos.get("perfil"), datos.get("agente"))
                texto = motor.humanizar_texto(limpio, modo=perfil)
                extension = ".wav" if perfil.get("motor") in ("kokoro", "qwen3") else ".mp3"
                salida = Path(tempfile_dir()) / f"voz_{threading.get_ident()}{extension}"
                motor.sintetizar_sync(texto, perfil, salida)
                if datos.get("reproducir", True):
                    threading.Thread(target=motor.reproducir, args=(salida,), daemon=True).start()
                audio_b64 = audio_to_base64(str(salida))
                mime = "audio/wav" if extension == ".wav" else "audio/mpeg"
                with _ultimo_lock:
                    _ultimo_id += 1
                    _ultimo_audio = {
                        "id": _ultimo_id,
                        "perfil": nombre,
                        "motor": perfil["motor"],
                        "texto": texto,
                        "audio_base64": audio_b64,
                        "mime": mime,
                        "ts": time.time(),
                    }
                return self._json(200, {
                    "ok": True,
                    "perfil": nombre,
                    "motor": perfil["motor"],
                    "texto": texto,
                    "audio": str(salida),
                    "audio_base64": audio_b64,
                    "mime": mime,
                    "id": _ultimo_id,
                })

            if self.path == "/escuchar":
                crudo = base64.b64decode(datos.get("audio_base64", ""))
                texto = motor.transcribir(crudo, {"modelo_whisper": datos.get("modelo", "small")})
                return self._json(200, {"ok": True, "texto": texto})

            if self.path == "/salir":
                self._json(200, {"ok": True})
                if servidor_activo is not None:
                    threading.Thread(target=servidor_activo.shutdown, daemon=True).start()
                return

            if self.path == "/limpiar-cache":
                resultado = motor.limpiar_cache()
                return self._json(200, {"ok": True, **resultado})

            return self._json(404, {"ok": False, "error": "Ruta no encontrada"})
        except (ValueError, KeyError, json.JSONDecodeError) as e:
            return self._json(400, {"ok": False, "error": str(e)})
        except ImportError as e:
            return self._json(503, {"ok": False, "error": f"Falta instalar dependencia: {e}"})
        except Exception as e:  # noqa: BLE001
            return self._json(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})


def tempfile_dir() -> str:
    ruta = Path(tempfile.gettempdir()) / "opencode" / "voz"
    ruta.mkdir(parents=True, exist_ok=True)
    return str(ruta)


def audio_to_base64(path: str) -> str:
    """Lee un archivo de audio y lo devuelve como base64 (string)."""
    if not Path(path).is_file():
        return ""
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


servidor_activo: ThreadingHTTPServer | None = None


def main() -> None:
    global servidor_activo
    servidor_activo = ThreadingHTTPServer(("0.0.0.0", PUERTO), Manejador)
    print(f"[voz] Servidor escuchando en http://0.0.0.0:{PUERTO}", flush=True)
    try:
        servidor_activo.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor_activo.server_close()


if __name__ == "__main__":
    main()
