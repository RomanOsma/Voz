"""Utilidad de linea de comandos para controlar el servidor de voz."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import motor

URL = os.environ.get("VOZ_URL", "http://127.0.0.1:17890")
RAIZ = Path(__file__).resolve().parent


def _estado_local_o_remoto(activado: bool) -> None:
    """Guarda el estado aunque el servidor no esté arrancado."""
    try:
        peticion("POST", "/estado", {"activado": activado})
    except (urllib.error.URLError, ConnectionError):
        motor.guardar_estado({"activado": activado})


def _ejecutar_bat(nombre: str) -> None:
    subprocess.run(
        ["cmd", "/c", str(RAIZ / nombre)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def peticion(metodo: str, ruta: str, datos: dict | None = None) -> dict:
    cuerpo = json.dumps(datos or {}).encode("utf-8") if datos is not None else None
    req = urllib.request.Request(
        URL + ruta,
        data=cuerpo,
        method=metodo,
        headers={"Content-Type": "application/json"} if cuerpo else {},
    )
    with urllib.request.urlopen(req, timeout=40) as res:
        return json.loads(res.read().decode("utf-8"))


def main(argv: list[str]) -> int:
    accion = argv[0].lower() if argv else "estado"
    args = argv[1:]
    try:
        if accion == "estado":
            res = peticion("GET", "/estado")
            print(f"Voz: {'ACTIVADA' if res['activado'] else 'DESACTIVADA'} | perfil: {res['perfil']}")
        elif accion in ("on", "off"):
            activado = accion == "on"
            _estado_local_o_remoto(activado)
            _ejecutar_bat("arrancar.bat" if activado else "detener.bat")
            print(f"Voz: {'ACTIVADA' if activado else 'DESACTIVADA'} | {'servicios arrancados' if activado else 'todo detenido'}")
        elif accion in ("perfil", "voz"):
            if not args:
                res = peticion("GET", "/salud")
                print("Perfiles disponibles:")
                for nombre in res["perfiles"]:
                    print(" -", nombre)
            else:
                res = peticion("POST", "/estado", {"perfil": args[0]})
                print("Perfil activo:", res["perfil"])
        elif accion == "decir":
            texto = " ".join(args)
            if not texto:
                print("Uso: voz decir <frase>")
                return 2
            res = peticion("POST", "/hablar", {"texto": texto})
            print(json.dumps({k: v for k, v in res.items() if k != "audio"}, ensure_ascii=False))
        elif accion == "escuchar":
            if not args:
                print("Uso: voz escuchar <archivo.wav>")
                return 2
            crudo = Path(args[0]).read_bytes()
            res = peticion("POST", "/escuchar", {"audio_base64": base64.b64encode(crudo).decode("ascii")})
            print(res.get("texto", ""))
        elif accion == "salir":
            print(peticion("POST", "/salir"))
        elif accion == "limpiar-cache":
            res = peticion("POST", "/limpiar-cache")
            n = res.get("liberados", 0)
            print(f"Modelos locales liberados: {n}")
        else:
            print("Uso: voz [estado|on|off|perfil [nombre]|decir <frase>|escuchar <wav>|salir|limpiar-cache]")
            return 2
        return 0
    except (urllib.error.URLError, ConnectionError):
        print("El servidor de voz no esta arrancado. Ejecuta Voz\\arrancar.bat")
        return 1
    except urllib.error.HTTPError as e:
        print("Error del servidor:", e.code, e.read().decode("utf-8", errors="replace"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
