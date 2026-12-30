"""Utilidad de linea de comandos para controlar el servidor de voz."""

from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

URL = os.environ.get("VOZ_URL", "http://127.0.0.1:17890")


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
            res = peticion("POST", "/estado", {"activado": accion == "on"})
            print(f"Voz: {'ACTIVADA' if res['activado'] else 'DESACTIVADA'}")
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
        else:
            print("Uso: voz [estado|on|off|perfil [nombre]|decir <frase>|escuchar <wav>|salir]")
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
