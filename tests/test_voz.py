"""Tests del motor y del servidor de voz (unittest, sin dependencias extra)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import motor  # noqa: E402
import voz_servidor  # noqa: E402


class PruebasMotor(unittest.TestCase):
    def test_limpiar_texto_quita_codigo_y_markdown(self):
        texto = "```python\nprint('hola')\n```\n**Ya está** `C:\\temp\\a.py` [ver](https://x)\n- Listo."
        limpio = motor.limpiar_texto(texto)
        self.assertNotIn("print", limpio)
        self.assertNotIn("C:\\temp", limpio)
        self.assertNotIn("https://", limpio)
        self.assertNotIn("**", limpio)
        self.assertIn("Ya está", limpio)
        self.assertIn("Listo.", limpio)

    def test_limpiar_texto_acota_longitud(self):
        limpio = motor.limpiar_texto("palabra " * 200, max_caracteres=80)
        self.assertLessEqual(len(limpio), 82)
        self.assertTrue(limpio.endswith("…"))

    def test_perfiles_incluyen_acentos_y_caracter(self):
        data = motor.cargar_perfiles()
        nombres = data["perfiles"]
        self.assertIn("elvira-calida", nombres)
        self.assertIn("dalia-mexicana", nombres)
        self.assertIn("elena-argentina", nombres)
        self.assertIn("salome-colombiana", nombres)
        self.assertEqual(nombres["qwen-acento-caracter"]["motor"], "qwen3")
        self.assertIn("acento", nombres["qwen-acento-caracter"]["instruccion"].lower())

    def test_resolver_por_agente_y_por_nombre(self):
        nombre, perfil = motor.resolver_perfil(agente="montador")
        self.assertEqual(nombre, "elena-argentina")
        self.assertEqual(perfil["motor"], "edge")
        nombre, _ = motor.resolver_perfil("alvaro-claro")
        self.assertEqual(nombre, "alvaro-claro")
        with self.assertRaises(ValueError):
            motor.resolver_perfil("inexistente")

    def test_estado_se_guarda_y_respeta_perfil(self):
        with tempfile.TemporaryDirectory() as tmp:
            estado = Path(tmp) / "estado.json"
            with mock.patch.object(motor, "ESTADO_PATH", estado):
                guardado = motor.guardar_estado({"activado": False, "perfil": "jorge-mexicano"})
                self.assertEqual(guardado, {"activado": False, "perfil": "jorge-mexicano"})
                self.assertEqual(motor.leer_estado(), guardado)
                nombre, _ = motor.resolver_perfil()
                self.assertEqual(nombre, "jorge-mexicano")
                with self.assertRaises(ValueError):
                    motor.guardar_estado({"perfil": "no-existe"})

    def test_perfil_por_defecto_es_ximena_amiga(self):
        data = motor.cargar_perfiles()
        self.assertEqual(data["por_defecto"], "ximena-amiga")
        self.assertEqual(data["agentes"]["teamleader"], "ximena-amiga")
        perfil = data["perfiles"]["ximena-amiga"]
        self.assertEqual(perfil["voz"], "es-ES-XimenaNeural")
        self.assertEqual(perfil["estilo"], "amiga-confianza")

    def test_humanizar_texto_suaviza_signos_y_formulas(self):
        resultado = motor.humanizar_texto(
            "Por supuesto, Román: ya está; lo dejamos listo — ¿vale?!!"
        )
        self.assertTrue(resultado.startswith("Román,"))
        self.assertNotIn(":", resultado)
        self.assertNotIn(";", resultado)
        self.assertNotIn("—", resultado)
        self.assertNotIn("!!", resultado)
        self.assertIn("¿vale?", resultado)
        self.assertEqual(motor.humanizar_texto("Las 12:30 están bien"), "Las 12:30 están bien")

    def test_humanizar_quita_muletillas_trabadas(self):
        resultado = motor.humanizar_texto(
            "Cabe destacar que el puerto 17890 responde, y es importante señalar que Tailscale estaba parado. "
            "En conclusión, lo dejamos así.",
            modo="amiga",
        )
        self.assertTrue(resultado.startswith("El puerto 17890 responde"))
        self.assertNotIn("Cabe destacar", resultado)
        self.assertNotIn("es importante señalar", resultado.lower())
        self.assertNotIn("En conclusión", resultado)
        self.assertIn("Lo dejamos así.", resultado)

    def test_humanizar_modo_amiga_parte_frases_largas_y_claro_no(self):
        texto = (
            "Arranqué el servidor local de voz, comprobé el puerto 17890 con calma, "
            "y después probé la página desde el móvil para ver si el audio sonaba bien y sin cortes raros."
        )
        self.assertGreater(len(texto), 140)
        amiga = motor.humanizar_texto(texto, modo="amiga")
        claro = motor.humanizar_texto(texto, modo="claro")
        self.assertIn(". Y después", amiga)
        self.assertNotIn(". Y después", claro)

    def test_perfiles_definen_modo_humanizar(self):
        data = motor.cargar_perfiles()
        self.assertEqual(data["perfiles"]["ximena-amiga"]["humanizar_modo"], "amiga")
        self.assertEqual(data["perfiles"]["alvaro-claro"]["humanizar_modo"], "claro")
        self.assertEqual(motor.modo_humanizar(data["perfiles"]["ximena-amiga"]), "amiga")
        self.assertEqual(motor.modo_humanizar({}), "claro")

    def test_entrada_por_defecto_es_propio_con_alt(self):
        with (RAIZ / "entrada.json").open("r", encoding="utf-8") as f:
            cfg = json.load(f)
        self.assertEqual(cfg["modo"], "propio")
        self.assertEqual(cfg["tecla"].lower(), "alt")

    def test_reproducir_usa_reproductor_nativo_en_windows(self):
        with mock.patch.object(motor.sys, "platform", "win32"), \
             mock.patch("subprocess.run") as run, \
             mock.patch("winsound.PlaySound") as play:
            run.return_value.returncode = 0
            motor.reproducir("C:/temp/voz.mp3")
        args = run.call_args.args[0]
        self.assertIn("reproducir.ps1", " ".join(args))
        self.assertIn("-Ruta", args)
        play.assert_not_called()

    def test_reproducir_hace_respaldo_si_falla_el_nativo(self):
        with mock.patch.object(motor.sys, "platform", "win32"), \
             mock.patch("subprocess.run") as run, \
             mock.patch("winsound.PlaySound") as play:
            run.return_value.returncode = 1
            motor.reproducir("C:/temp/voz.mp3")
        play.assert_called_once()


class PruebasServidor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.estado = Path(self.tmp.name) / "estado.json"
        self.parches = [
            mock.patch.object(motor, "ESTADO_PATH", self.estado),
            mock.patch.object(motor, "sintetizar_sync", return_value=Path(self.tmp.name) / "voz.mp3"),
            mock.patch.object(motor, "reproducir"),
            mock.patch.object(voz_servidor, "tempfile_dir", return_value=self.tmp.name),
        ]
        for p in self.parches:
            p.start()
        self.handler = voz_servidor.Manejador
        self.servidor = voz_servidor.ThreadingHTTPServer(("127.0.0.1", 0), self.handler)
        self.hilo = __import__("threading").Thread(target=self.servidor.serve_forever, daemon=True)
        self.hilo.start()
        self.url = f"http://127.0.0.1:{self.servidor.server_address[1]}"
        self.original_url = voz_servidor.__dict__.get("VOZ_URL")

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        for p in reversed(self.parches):
            p.stop()
        self.tmp.cleanup()

    def _post(self, ruta, datos):
        import urllib.request

        req = urllib.request.Request(
            self.url + ruta,
            data=json.dumps(datos).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as res:
            return json.loads(res.read().decode("utf-8"))

    def _get(self, ruta):
        import urllib.request

        with urllib.request.urlopen(self.url + ruta, timeout=5) as res:
            return json.loads(res.read().decode("utf-8"))

    def test_salud_y_estado(self):
        salud = self._get("/salud")
        self.assertTrue(salud["ok"])
        self.assertIn("elvira-calida", salud["perfiles"])
        self.assertEqual(self._get("/estado")["activado"], True)
        res = self._post("/estado", {"activado": False})
        self.assertEqual(res["activado"], False)
        self.assertEqual(self._get("/estado")["activado"], False)

    def test_hablar_respeta_interruptor_y_perfil(self):
        self._post("/estado", {"activado": False})
        res = self._post("/hablar", {"texto": "Hola"})
        self.assertEqual(res["omitido"], "desactivado")

        self._post("/estado", {"activado": True, "perfil": "dalia-mexicana"})
        res = self._post("/hablar", {"texto": "Hola Román", "reproducir": False})
        self.assertTrue(res["ok"])
        self.assertEqual(res["perfil"], "dalia-mexicana")
        self.assertEqual(res["texto"], "Hola Román")
        motor.reproducir.assert_not_called()

    def test_hablar_aplica_modo_del_perfil(self):
        self._post("/estado", {"activado": True, "perfil": "alvaro-claro"})
        res = self._post("/hablar", {"texto": "En conclusión, Román, el puerto responde.", "reproducir": False})
        self.assertTrue(res["ok"])
        self.assertEqual(res["perfil"], "alvaro-claro")
        self.assertEqual(res["texto"], "Román, el puerto responde.")

    def test_hablar_omite_texto_sin_prosa(self):
        res = self._post("/hablar", {"texto": "```js\nconsole.log(1)\n```"})
        self.assertEqual(res["omitido"], "sin_texto_legible")


if __name__ == "__main__":
    unittest.main()
