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

- `modo`: `"hex"` (actual) o `"propio"`.
- `tecla`: tecla que mantienes pulsada para grabar (por defecto `f8`).
- Para activar el micro propio: instala `requirements-opcional.txt`, cambia
  `modo` a `"propio"` y ejecuta `micro.bat`. Funciona igual en TUI y Desktop:
  graba mientras mantienes la tecla, transcribe en CPU (`faster-whisper`) y
  pega el texto en el campo activo de OpenCode. No usa GPU ni VRAM.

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
  `decir <frase>`, `escuchar <wav>`, `salir`.
- `arrancar.bat` / `detener.bat`: arrancar/apagar el servidor.
- `plugin/server.js`: plugin de OpenCode 1.19.6 (hook `event` sobre
  `message.updated`, filtra `summary`, `error` y mensajes sin `completed`),
  más la herramienta opcional `hablar`.
- `motor.py`: limpieza de texto (quita código, tablas y markdown), síntesis y
  transcripción. En Windows reproduce con `reproducir.ps1` (reproductor nativo
  WPF): `winsound.PlaySound` aceptaba el MP3 sin error pero no lo hacía sonar.
- `push_to_talk.py` + `micro.bat`: entrada de voz propia opcional.
- `tests/test_voz.py`: tests con `unittest`.

## Regla de oro de VRAM

Edge TTS corre en la nube y no toca la GPU. Los motores locales (`kokoro`,
`qwen3`) y `faster-whisper` van **en CPU o bajo demanda** para no competir con
Strata ni con ComfyUI/LM Studio (RX 7800 XT de 16 GB).

## Verificación

```powershell
& "C:\Users\roman\AppData\Local\Programs\Python\Python312\python.exe" -m unittest discover -s "D:\proyectos\Voz\tests" -v
node --check "D:\proyectos\Voz\plugin\server.js"
```
