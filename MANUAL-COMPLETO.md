# MANUAL-COMPLETO.md — Proyecto Voz (D:\proyectos\Voz)

> Biblia completa del proyecto **Voz**: da voz a los agentes y subagentes de OpenCode en
> todos los proyectos de `D:\proyectos`, en **TUI** y **Desktop**. Escucha al usuario
> por micrófono y pronuncia en voz alta **solo las respuestas finales**, nunca el
> texto intermedio ni las llamadas a herramientas.
>
> Este manual sirve para que alguien nuevo entienda el proyecto de cero a cien:
> qué es, cómo funciona, qué archivos intervienen, cómo arrancar/detener todo y cómo
> añadir o cambiar una voz.

---

## 1. Qué hace este proyecto

| Qué | Cómo |
|-----|------|
| **Salida de voz** (el agente te habla) | Un servidor local (`127.0.0.1:17890`) genera un MP3/WAV con Edge TTS (nube, sin VRAM) o con motores locales (Kokoro, Qwen3-TTS) y lo reproduce por la salida por defecto de Windows. |
| **Entrada de voz** (tú le hablas al agente) | Por defecto usas **hex** (mantienes una tecla en hex, hablas y lo pasas a texto). Opcionalmente, push-to-talk propio con `micro.bat` (tecla mantenida + `faster-whisper` en CPU). |
| **Cuándo habla** | Solo en la **respuesta final** del agente o subagente (descarta títulos, compactaciones, errores y mensajes del usuario). No habla mientras piensa ni mientras usa herramientas. |
| **Dónde** | Cualquier proyecto de `D:\proyectos`, tanto en la TUI 1.19.6 como en la Desktop V2. El plugin está registrado en la configuración global de OpenCode. |

---

## 2. Arquitectura y procesos

```
Usuario (hex o micro propio)
        │
        ▼
OpenCode (TUI o Desktop) ──► plugin server.js (D:\proyectos\Voz\plugin\server.js)
        │                          │
        │  evento message.updated  │ filtra solo respuestas finales (con time.completed,
        │  de la respuesta final   │ sin summary/error, con agente identificado)
        ▼                          ▼
Servidor local de voz ────────────► motor.py ────────────► Edge TTS / Kokoro / Qwen3-TTS
(D:\proyectos\Voz\voz_servidor.py)            (127.0.0.1:17890)       limpieza + humanizado
        │                          │                      reproducir.ps1 (WPF nativo)
        ▼                          ▼
Altavoces / cascos de Windows (salida por defecto)
```

### Procesos que arranca/detiene `Voz`

1. **Servidor de voz** (`voz_servidor.py`): escucha en `127.0.0.1:17890`. Siempre arrancado cuando se usa la voz.
2. **Push-to-talk propio** (`push_to_talk.py`, opcional): solo si `entrada.json` tiene `"modo": "propio"`. Graba el micrófono mientras mantienes la tecla, transcribe con `faster-whisper` en CPU y pega el texto en OpenCode.

No hay otros procesos. No hay base de datos, ni colas, ni servicios externos además de Edge TTS (internet) y, opcionalmente, Hugging Face para descargar modelos locales la primera vez.

---

## 3. Archivos del proyecto (y qué hace cada uno)

| Archivo | Función |
|---------|---------|
| `MANUAL-COMPLETO.md` | Esta biblia: arquitectura, procesos, instalación, uso, solución de problemas. |
| `LEEME.md` | Guía rápida de uso para el día a día. |
| `voz_servidor.py` | Servidor HTTP local (`127.0.0.1:17890`). Rutas: `/salud`, `/estado`, `/hablar`, `/escuchar`, `/salir`. |
| `voz_cli.py` | CLI de control: `estado`, `on`, `off`, `perfil [nombre]`, `decir <frase>`, `escuchar <wav>`, `salir`. |
| `voz.bat` | Envolvente de Windows para `voz_cli.py`. |
| `motor.py` | Núcleo: carga perfiles, resuelve perfil por agente, limpia texto, humaniza texto, sintetiza (edge/kokoro/qwen3), reproduce. Busca los modelos primero en `Voz/modelos/`. |
| `modelos/` | Carpeta con los modelos de voz descargados (kokoro, whisper, qwen3). Nunca se sube a git (ver `.gitignore`). |
| `reproducir.ps1` | Reproductor nativo de Windows (WPF) para MP3/WAV. Espera a que termine y añade margen para no cortar el final. |
| `plugin/server.js` | Plugin de OpenCode 1.19.6. Hook `event` sobre `message.updated`; filtra y manda solo respuestas finales al servidor de voz. |
| `perfiles.json` | Catálogo de voces: motor, voz, rate, pitch, volumen, estilo y descripción. Mapeo agente → perfil. |
| `entrada.json` | Configuración de entrada: `"modo": "hex"` (por defecto) o `"propio"`; tecla, modelo Whisper, idioma. |
| `push_to_talk.py` | Entrada de voz propia opcional: tecla mantenida, grabación, transcripción CPU y pegado en OpenCode. |
| `micro.bat` | Arranca `push_to_talk.py`. |
| `arrancar.bat` | **BAT de inicio de TODO**: llama a `arrancar.ps1` (servidor + push-to-talk si corresponde + estado). |
| `detener.bat` | **BAT de detención de TODO**: para el servidor y mata el push-to-talk si está activo. |
| `arrancar.ps1` | Orquestador PowerShell: arranca servidor de voz, arranca push-to-talk si `modo: propio`, muestra estado. |
| `tests/test_voz.py` | Tests `unittest` (13 pruebas): motor, servidor, perfiles, entrada hex, reproducción nativa. |
| `requirements.txt` | Dependencias base (`edge-tts`). |
| `requirements-opcional.txt` | Dependencias opcionales (push-to-talk, kokoro, qwen3, faster-whisper). |
| `estado.json` | Estado persistente: `activado` y `perfil` activo (generado automáticamente). |

---

## 4. Modelos de voz (dónde viven)

Todos los modelos de voz se descargan y guardan dentro del proyecto, en `D:\proyectos\Voz\modelos/`:

| Subcarpeta | Modelo | Tamaño aprox. | Origen |
|------------|--------|---------------|--------|
| `modelos/kokoro/cache` | Kokoro-82M (voz local ligera) | ~0,3 GB | HuggingFace `hexgrad/Kokoro-82M` |
| `modelos/whisper/cache` | faster-whisper base (push-to-talk) | ~0,1 GB | HuggingFace `Systran/faster-whisper-base` |
| `modelos/qwen3/cache` | Qwen3-TTS 12Hz-1.7B VoiceDesign (voz de anime/niña) | ~4,2 GB | HuggingFace `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` |

Edge TTS no descarga nada (va por la nube).

**Nunca se suben a git:** `Voz/modelos/` está en `.gitignore`. Si alguien clona el proyecto, los modelos se descargan automáticamente la primera vez que se usa cada motor (o se pueden copiar a mano desde otra instalación).

El código (`motor.py`) busca primero en `Voz/modelos/<motor>/cache`; si no está ahí, usa la caché de HuggingFace de Windows (`~/.cache/huggingface/hub`) como fallback.

## 5. Flujo de una respuesta hablada (paso a paso)

1. El agente de OpenCode genera su respuesta final.
2. OpenCode lanza el evento `message.updated` con `time.completed` y el `mode` del agente.
3. `plugin/server.js` intercepta el evento:
   - Ignora si no es `assistant`, si tiene `summary`, `error` o no tiene `completed`.
   - Extrae el texto de las partes no sintéticas del mensaje.
   - Resuelve el perfil de voz por agente (ej. `teamleader` → `ximena-amiga`).
   - Envía `POST /hablar` al servidor local con texto, perfil y agente.
4. `voz_servidor.py`:
   - Comprueba que la voz esté activada (`/estado`).
   - Limpia el texto (`motor.limpiar_texto`: quita código, rutas, markdown, tablas).
   - Humaniza el texto (`motor.humanizar_texto`: quita fórmulas robóticas y muletillas, suaviza signos y parte frases largas; modo `amiga` o `claro` según `humanizar_modo` del perfil, en local y sin reescribir el contenido).
   - Sintetiza con el motor del perfil (Edge TTS por defecto; Kokoro/Qwen3 si corresponde).
   - Guarda MP3 o WAV y lo reproduce con `reproducir.ps1` (WPF nativo, salida por defecto de Windows).
5. Tú oyes la respuesta por los altavoces/cascos por defecto de Windows.

---

## 5. Entrada de voz (tú le hablas al agente)

### Modo hex (por defecto)
Usas la aplicación **hex**: mantienes una tecla, hablas, y hex lo pasa a texto en el campo activo de OpenCode. No instala nada adicional.

### Modo push-to-talk propio (opcional)
Si cambias `entrada.json` a `"modo": "propio"`:

1. Instala `requirements-opcional.txt` (`pynput`, `sounddevice`, `pyperclip`, `faster-whisper`).
2. Ejecuta `micro.bat`.
3. Mantén pulsada la tecla configurada (por defecto **F8**) para grabar; al soltar, transcribe en CPU y pega el texto en OpenCode.
4. `faster-whisper` corre en CPU e int8; no usa GPU ni compite con Strata/ComfyUI por la VRAM.

El modelo Whisper se descarga la primera vez (~460 MB para `small`).

---

## 6. Perfiles de voz

Cada perfil tiene: motor, voz, rate, pitch, volume, estilo y descripción. El mapeo agente → perfil está en el bloque `"agentes"`.

### Perfiles actuales

| Perfil | Motor | Voz | Estilo | Para agente |
|--------|-------|-----|--------|-------------|
| `ximena-amiga` (por defecto) | edge | `es-ES-XimenaNeural` | `amiga-confianza` | teamleader, general, planner |
| `alvaro-claro` | edge | `es-ES-AlvaroNeural` | directo | explore, reviewer, implementer |
| `elena-argentina` | edge | `es-AR-ElenaNeural` | rioplatense | montador |
| `elvira-calida` | edge | `es-ES-ElviraNeural` | cálida | (disponible) |
| `dalia-mexicana` | edge | `es-MX-DaliaNeural` | mexicana | (disponible) |
| `jorge-mexicano` | edge | `es-MX-JorgeNeural` | mexicano | (disponible) |
| `salome-colombiana` | edge | `es-CO-SalomeNeural` | colombiana | (disponible) |
| `kokoro-alex` | kokoro | `em_alex` | local, sin internet | (disponible) |
| `qwen-acento-caracter` | qwen3 | Qwen3-TTS VoiceDesign | local a medida | (disponible) |

### Cómo añadir un perfil nuevo

1. Añade una entrada en `"perfiles"` de `perfiles.json` con `motor`, `voz` (o `instrucción` si es qwen3), `rate`, `pitch`, `volume`, `estilo`, `descripcion`.
2. Opcional: añádelo al bloque `"agentes"` si quieres que un agente use esa voz por defecto.
3. Reinicia el servidor (`detener.bat` → `arrancar.bat`) o cámbialo en caliente con `/voz perfil <nombre>`.

### Voces de anime / niña de dibujos

El motor Edge TTS no tiene voces de anime. Para ese estilo usa el perfil local `qwen-acento-caracter` (Qwen3-TTS VoiceDesign, CPU, ~4 GB, bajo demanda). Su `instruccion` en `perfiles.json` describe la voz con palabras naturales (ej. *«voz femenina joven de dibujos, juguetona, brillante, español de España»`). Se activa cuando quieras sin internet para la síntesis (solo para la descarga inicial del modelo).

---

## 7. Plugin de OpenCode (`plugin/server.js`)

- Se registra en `C:\Users\roman\.config\opencode\opencode.json` bajo `"plugin": ["D:/proyectos/Voz/plugin/server.js"]`.
- Hook `event` sobre `message.updated`.
- **Solo habla** si: `role === "assistant"`, tiene `time.completed`, no tiene `summary`, no tiene `error`, y el texto tiene prosa legible.
- Resuelve el perfil con `info.mode` (el agente que respondió).
- Expone también la herramienta opcional `hablar` para decir frases manuales.
- Carga en cualquier proyecto sin tocar su configuración propia.

---

## 8. Configuración global de OpenCode

Fichero: `C:\Users\roman\.config\opencode\opencode.json`

- Modelo activo: `strata/qwen4-35b-a3b-compact` (clave en `{env:STRATA_API_KEY}`, nunca en claro).
- Plugin: `["D:/proyectos/Voz/plugin/server.js"]`.
- Comando `/voz` registrado.
- Proveedores V1 (`provider`) para TUI y V2 (`providers`) para Desktop, ambos con `strata` y `lmstudio`.
- Soporte de voz independiente del modelo: funciona igual con el modelo gratuito, OpenRouter o Strata.

---

## 9. Cómo arrancar TODO (BAT de inicio)

`D:\proyectos\Voz\arrancar.bat`

Hace, en orden:
1. Comprueba si el servidor de voz ya está en `127.0.0.1:17890`; si no, lo arranca oculto.
2. Lee `entrada.json`; si `"modo": "propio"` y `push_to_talk.py` no está arrancado, lo lanza oculto.
3. Muestra el estado final (`voz_cli.py estado`).

Uso:
```powershell
D:\proyectos\Voz\arrancar.bat
```

---

## 10. Cómo detener TODO (BAT de detención)

`D:\proyectos\Voz\detener.bat`

Hace, en orden:
1. Envía `POST /salir` al servidor de voz para apagarlo limpio.
2. Mata cualquier proceso `python.exe` que esté ejecutando `push_to_talk.py` (si existía).

Uso:
```powershell
D:\proyectos\Voz\detener.bat
```

---

## 11. Comandos de control diario

Desde cualquier carpeta de OpenCode o desde PowerShell:

| Comando | Efecto |
|---------|--------|
| `D:\proyectos\Voz\voz.bat estado` | Muestra si la voz está activada y el perfil activo. |
| `D:\proyectos\Voz\voz.bat on` | Activa la voz. |
| `D:\proyectos\Voz\voz.bat off` | Desactiva la voz (silencio). |
| `D:\proyectos\Voz\voz.bat perfil ximena-amiga` | Cambia al perfil indicado (lista con `perfil` sin args). |
| `D:\proyectos\Voz\voz.bat decir "Hola Román"` | Prueba la voz sin agente. |
| `/voz on`, `/voz off`, `/voz perfil <nombre>` | Igual desde dentro de OpenCode. |

---

## 12. Regla de oro de VRAM

Edge TTS corre en la nube y **no toca la GPU**. Los motores locales (`kokoro`, `qwen3`) y `faster-whisper` van en **CPU o bajo demanda** para no competir con Strata ni con ComfyUI/LM Studio (RX 7800 XT de 16 GB). Nunca instales modelos locales en GPU sin comprobar la VRAM libre.

---

## 13. Pruebas y verificación

```powershell
# Tests de unidad (unittest, sin dependencias extra)
& "C:\Users\roman\AppData\Local\Programs\Python\Python312\python.exe" -m unittest discover -s "D:\proyectos\Voz\tests" -v

# Sintaxis del plugin JS
node --check "D:\proyectos\Voz\plugin\server.js"

# Prueba de voz real (servidor debe estar arrancado)
D:\proyectos\Voz\voz.bat decir "Prueba de sonido, Román. ¿Me oyes?"
```

Los tests deben estar **en verde** antes de considerar el proyecto terminado.

---

## 14. Solución de problemas

| Síntoma | Posible causa | Solución |
|---------|---------------|----------|
| No se oye nada | Salida por defecto de Windows no es la que esperas | Comprueba *Configuración → Sistema → Sonido → Salida* (ahora: Auriculares HyperX Cloud III). |
| No se oye nada | Servidor parado | Ejecuta `D:\proyectos\Voz\arrancar.bat`. |
| Se corta el final de la frase | Reproductor antiguo | Ya se usa `reproducir.ps1` con 1,5 s de margen. |
| `/voz` no funciona en un proyecto | Plugin no cargado | Comprueba `opencode debug config` en esa carpeta; debe mostrar el plugin y el comando `voz`. |
| Strata no responde | Strata parado | No afecta a la voz; la voz usa Edge TTS (internet), no Strata. |
| Push-to-talk no graba | Falta `requirements-opcional.txt` | Instálalo y confirma `"modo": "propio"` en `entrada.json`. |
| Qwen3/Kokoro lento | Primera descarga del modelo | Se descarga una vez (~4 GB para Qwen3, ~330 MB para Kokoro); luego va en CPU. |

---

## 15. Estructura de carpetas

```
D:\proyectos\Voz\
├── MANUAL-COMPLETO.md   # esta biblia
├── LEEME.md             # guía rápida de uso
├── arrancar.bat         # BAT de inicio de TODO (llama a arrancar.ps1)
├── detener.bat          # BAT de detención de TODO
├── arrancar.ps1         # orquestador PowerShell (servidor + push-to-talk + estado)
├── voz.bat              # CLI de control (voz decir/estado/perfil/on/off/salir)
├── voz_cli.py           # CLI de control (implementación)
├── voz_servidor.py      # servidor local 127.0.0.1:17890
├── motor.py             # núcleo (perfiles, limpieza, humanizado, síntesis, reproducción)
├── reproducir.ps1       # reproductor nativo WPF (MP3/WAV)
├── plugin\server.js     # plugin de OpenCode (solo respuestas finales)
├── perfiles.json        # catálogo de voces y mapeo agente → perfil
├── entrada.json         # configuración de entrada (hex / push-to-talk propio)
├── push_to_talk.py      # entrada de voz propia opcional
├── micro.bat            # arranca push_to_talk.py
├── requirements.txt     # dependencias base
├── requirements-opcional.txt  # dependencias opcionales
├── estado.json          # estado persistente (generado automáticamente)
└── tests\test_voz.py    # 13 pruebas unittest
```

---

## 16. Checklist para alguien nuevo (cero a cien)

- [ ] Lee `MANUAL-COMPLETO.md` y `LEEME.md`.
- [ ] Ejecuta `D:\proyectos\Voz\arrancar.bat` y confirma `Voz: ACTIVADA`.
- [ ] Prueba: `D:\proyectos\Voz\voz.bat decir "Hola, ¿me oyes?"`.
- [ ] Cambia de voz: `D:\proyectos\Voz\voz.bat perfil alvaro-claro`, prueba, vuelve a `ximena-amiga`.
- [ ] Ejecuta los tests: deben estar en verde.
- [ ] Para detener todo: `D:\proyectos\Voz\detener.bat`.
- [ ] Si quieres push-to-talk propio: edita `entrada.json` (`modo: "propio"`), instala `requirements-opcional.txt`, ejecuta `micro.bat`.
- [ ] Nunca commitees secretos; la clave de Strata vive en `{env:STRATA_API_KEY}`.

---

Última actualización: 2026-12-30. Voz por defecto: `ximena-amiga` (Edge TTS, chica joven, tono de amiga con confianza).
