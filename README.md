# Voz para agentes de OpenCode

> Dale voz a tus agentes en **TUI y Desktop**, sin tocar la configuración de cada proyecto.
> Habla **solo en las respuestas finales**: nunca interrumpe con texto intermedio ni con llamadas a herramientas.

**Tecnologías:** Python 3 · JavaScript (plugin de OpenCode) · Edge TTS · faster-whisper · Kokoro · Qwen3-TTS · PowerShell · HTML/JS (web móvil)

## Qué hace

| Función | Cómo funciona |
|---|---|
| **El agente te habla** | Un servidor local genera audio con Edge TTS (nube, **sin usar VRAM**) o con motores locales bajo demanda (Kokoro / Qwen3-TTS en CPU) y lo reproduce por la salida de Windows. |
| **Tú le hablas al agente** | Por defecto con tu método de entrada habitual (hex); incluye push-to-talk propio opcional: mantienes pulsada **ALT**, hablas, y al soltar se transcribe en CPU con `faster-whisper` y se pega en OpenCode. |
| **Cuándo habla** | Solo al terminar una respuesta (`message.updated` final, sin `summary`/`error`, con `time.completed`). Cada agente puede tener su propia voz. |
| **También en el móvil** | El servidor escucha en la misma Wi‑Fi (`0.0.0.0:17890`) y sirve `voz_web.html`: abre el enlace en el móvil y escucha las respuestas con la pestaña abierta. |

## Arrancar y parar

```bat
D:\proyectos\Voz\arrancar.bat   :: levanta servidor y push-to-talk
D:\proyectos\Voz\detener.bat    :: detiene todo (servidor + push-to-talk)
```

Dentro de OpenCode:

- `/voz on` — activa la voz y arranca los servicios
- `/voz off` — desactiva la voz y **detiene todo** (sin enlace de audio)
- `/voz perfil ximena-amiga` — cambia de voz
- `/voz estado` — consulta estado y perfil activo

El plugin se registra una sola vez en la configuración global de OpenCode:

```json
"plugin": ["D:/proyectos/Voz/plugin/server.js"],
"command": { "voz": { "template": "!`D:/proyectos/Voz/voz.bat $ARGUMENTS`" } }
```

## Perfiles de voz

Perfil por defecto: **`ximena-amiga`** (`es-ES-XimenaNeural`, cercana y con humor). Hay acentos de España, México, Argentina y Colombia, un perfil local sin internet (`kokoro-alex`) y `qwen-acento-caracter` (Qwen3-TTS VoiceDesign) para acento y carácter a medida. Se configuran en `perfiles.json`.

## Regla de VRAM

Los 16 GB de VRAM son compartidos. **Edge TTS no usa GPU**, y los motores locales (Kokoro / Qwen3-TTS / faster-whisper) corren en **CPU**, así que la voz puede convivir con Strata o ComfyUI sin desalojar modelos.

## Escuchar en el móvil (misma Wi‑Fi)

Con la voz activada, el servidor sirve `http://<IP-del-PC>:17890/voz_web.html`. Tiene modo **Auto** (escucha respuestas nuevas cada 2 s, con cola para no cortar audios), botón **Escuchar ahora**, **Probar conexión** y **Reproducir último**. El enlace solo se comparte cuando la voz está activada; con `/voz off` el servicio queda parado.

> Nota: al abrir el enlace desde una app externa en Android, el navegador puede pedir un toque a Play la primera vez. Después, las respuestas nuevas suenan solas mientras la pestaña siga abierta.

## Estructura

```text
Voz/
├── plugin/server.js       Plugin de OpenCode (solo respuestas finales)
├── voz_servidor.py        Servidor HTTP local (0.0.0.0:17890)
├── motor.py               Síntesis, humanizado, estado y reproducción
├── voz_cli.py / voz.bat   Comandos /voz on|off|perfil|estado|decir
├── arrancar.bat / .ps1    Inicio de servidor + push-to-talk
├── detener.bat / .ps1     Parada total
├── push_to_talk.py        Micrófono ALT + faster-whisper (CPU)
├── voz_web.html           Interfaz web (PC y móvil)
├── perfiles.json          Perfiles de voz y voz por agente
├── LEEME.md               Guía rápida
├── MANUAL-COMPLETO.md     Biblia completa
└── tests/                 13 tests unittest
```

## Tests

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

## Seguridad

Sin claves ni tokens en el repo. Los modelos descargados viven en `modelos/` (ignorado), y `estado.json` es local. La IP del PC y el puerto se ajustan en el entorno local, no en código con secretos.
