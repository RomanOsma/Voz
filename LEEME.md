# Voz para los agentes de OpenCode

Da voz a los agentes y subagentes de OpenCode en **todos los proyectos** de
`D:\proyectos`, tanto en la **TUI** como en la **Desktop**: escucha lo que dices
por micrófono y pronuncia en voz alta **solo las respuestas finales**, nunca
el texto intermedio ni las llamadas a herramientas.

## Cómo se activa

1. Arranca el servidor (una vez por sesión; si ya está, no hace nada):
   `D:\proyectos\Voz\arrancar.bat`
2. En OpenCode escribe `/voz on` (o `D:\proyectos\Voz\voz.bat on`).
3. Para silenciar: `/voz off`. Para cambiar de voz: `/voz perfil dalia-mexicana`.

El plugin ya está registrado en `C:\Users\roman\.config\opencode\opencode.json`
bajo `"plugin": ["D:/proyectos/Voz/plugin/server.js"]`, así que se carga en
cualquier proyecto sin tocar su configuración.

## Entrada de voz (hablar tú)

Por defecto **usas hex** (mantienes pulsada una tecla en hex, hablas y lo pasas
a texto), tal como pediste. `entrada.json` deja abierto el camino al micro
propio con push-to-talk:

- `modo`: `"propio"` (actual) o `"hex"`.
- `tecla`: tecla que usas para grabar (por defecto `alt` izquierda).
- El micro propio está activo por defecto: instala `requirements-opcional.txt`
  (ya instalado), ejecuta `micro.bat` y mantén pulsada ALT mientras hablas.
  Al soltar, el texto se transcribe en CPU (`faster-whisper`) y se pega en
  OpenCode. El envío automático con Enter está en pruebas; por ahora pulsa
  Enter tú para enviar el mensaje. No usa GPU ni VRAM.
- Si prefieres volver a hex (app externa), cambia `"modo"` a `"hex"` en
  `entrada.json`.

## Salida de voz (habla el agente)

Motor inicial: **Edge TTS** (online, sin descargas ni VRAM, acentos regionales
reales). El servicio gratuito rechaza estilos SSML (`mstts:express-as`), así
que el **acento y carácter a medida** quedan preparados en el perfil local
`qwen-acento-caracter` (`Qwen3-TTS VoiceDesign`, bajo demanda y en CPU) para
activarlos cuando quieras sin depender de internet.

Perfiles en `perfiles.json` (se pueden añadir más):

| Perfil | Motor | Acento / carácter |
|---|---|---|
| `ximena-amiga` (por defecto) | edge | España, chica joven, cercana y con humor; habla como una amiga con confianza |
| `elvira-calida` | edge | España, mujer, cálida y pausada |
| `alvaro-claro` | edge | España, hombre, claro y directo |
| `dalia-mexicana` / `jorge-mexicano` | edge | México |
| `elena-argentina` | edge | Argentina (rioplatense) |
| `salome-colombiana` | edge | Colombia |
| `kokoro-alex` | kokoro | Local sin internet (~330 MB) |
| `qwen-acento-caracter` | qwen3 | Local a medida: acento y carácter por instrucción |

Cada agente tiene su voz en el bloque `"agentes"` de `perfiles.json`
(`teamleader`, `explore`, `general`, `reviewer`, `planner`, `implementer`,
`montador`), de modo que oirás de quién viene cada respuesta final.

## Archivos

- `voz_servidor.py`: servidor local en `127.0.0.1:17890` (`/salud`, `/estado`,
  `/hablar`, `/escuchar`, `/salir`). Solo escucha en localhost.
- `voz_cli.py` + `voz.bat`: `estado`, `on`, `off`, `perfil [nombre]`,
  `decir <frase>`, `escuchar <wav>`, `salir`, `limpiar-cache`.
- `arrancar.bat` / `detener.bat`: arrancar/apagar el servidor **y** el
  push-to-talk propio si corresponde.
- `plugin/server.js`: plugin de OpenCode 1.19.6 (hook `event` sobre
  `message.updated`, filtra `summary`, `error` y mensajes sin `completed`),
  más la herramienta opcional `hablar`.
- `motor.py`: limpieza de texto (quita código, tablas y markdown), síntesis y
  transcripción. Busca los modelos locales en `Voz/modelos/`.
- `modelos/`: carpeta con los modelos de voz descargados (kokoro, whisper,
  qwen3). Nunca se sube a git.
- `reproducir.ps1`: reproductor nativo de Windows (WPF) para MP3/WAV.
- `push_to_talk.py` + `micro.bat`: entrada de voz propia opcional.
- `tests/test_voz.py`: tests con `unittest`.

## Regla de oro de VRAM

Edge TTS corre en la nube y no toca la GPU. Los motores locales (`kokoro`,
`qwen3`) y `faster-whisper` van **en CPU o bajo demanda** para no competir con
Strata ni con ComfyUI/LM Studio (RX 7800 XT de 16 GB).

## Modelos de voz (dónde están)

Los modelos locales viven en `D:\proyectos\Voz\modelos/`:

| Subcarpeta | Modelo | Tamaño |
|------------|--------|--------|
| `modelos/kokoro/cache` | Kokoro-82M | ~0,3 GB |
| `modelos/whisper/cache` | faster-whisper base | ~0,1 GB |
| `modelos/qwen3/cache` | Qwen3-TTS 12Hz-1.7B VoiceDesign | ~4,2 GB |

Nunca se suben a git (están en `.gitignore`). El código busca primero en
`Voz/modelos/`; si no están, usa la caché de HuggingFace de Windows.

## Verificación

```powershell
& "C:\Users\roman\AppData\Local\Programs\Python\Python312\python.exe" -m unittest discover -s "D:\proyectos\Voz\tests" -v
node --check "D:\proyectos\Voz\plugin\server.js"
```
