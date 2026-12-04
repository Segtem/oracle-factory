"""ec1–ec4: versión candidata a22 (ec1), el wheel instalado responde y habla `revisores` (ec2), la VSIX 0.7.0 viaja con la
entrega (ec3) y el registro conserva los hashes (ec4)."""
import importlib
import json
from pathlib import Path
import tempfile
import tomllib
import unittest

from oracle_factory import __version__
from tools import docs_al_dia

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.0a22"


def probador():
    return importlib.import_module("tools.probar_entrega_a22")


class EntregaA22(unittest.TestCase):
    _entrega = None

    @classmethod
    def entrega(cls):
        if cls._entrega is None:
            temporal = tempfile.TemporaryDirectory(prefix="test-entrega-a22-")

            def limpiar():
                cls._entrega = None
                temporal.cleanup()
            cls.addClassCleanup(limpiar)
            salida = Path(temporal.name) / "entrega"
            cls._entrega = salida
            if probador().main(["--salida", str(salida)], version=__version__) != 0:
                raise AssertionError(f"el probador a22 falló con la versión {__version__}")
        return cls._entrega

    def registro(self):
        return json.loads((self.entrega() / "registro.json").read_text(encoding="utf-8"))

    # --- ec1: la versión es a22 y las notas dicen qué trae -----------------------------------------------------------------
    def test_ec1_version_metadatos_cli_lock_y_notas(self):
        self.assertEqual(tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"], __version__)
        [propio] = [p for p in tomllib.loads((ROOT / "uv.lock").read_text())["package"] if p["name"] == "oracle-factory"]
        self.assertEqual(propio["version"], __version__)
        notas = (ROOT / "NOTAS-DE-RELEASE.md").read_text(encoding="utf-8")
        encabezado = next(e for e in (f"# Oracle Factory {VERSION} (en preparación)\n", f"# Oracle Factory {VERSION}\n") if e in notas)
        seccion = notas.split(encabezado, 1)[1].split("\n# Oracle Factory ", 1)[0]
        for trae in ("revisores --json", "esfuerzo", "proyecto --json", "0.7.0", "revisor local"):
            self.assertIn(trae, seccion)
        self.assertEqual(docs_al_dia.problemas(ROOT), [])

    # --- ec2: el wheel instalado responde y habla revisores ----------------------------------------------------------------
    def test_ec2_wheel_instalado_responde(self):
        registro = self.registro()
        obs = registro["observaciones"]
        self.assertTrue(registro["ok"], registro["problemas"])
        self.assertEqual(obs["cli_version"], {"rc": 0, "salida": f"oracle-factory {__version__}"})
        self.assertFalse(obs["importacion"]["desde_el_checkout"])
        self.assertEqual(obs["proyecto"], {"rc": 0, "esquema": "oracle-factory.proyecto/1", "version": __version__})
        self.assertEqual(obs["revisores"], {"rc": 0, "esquema": "oracle-factory.revisores/1", "en_contratos": True})
        self.assertEqual(registro["descripcion_pide"], [__version__])

    def test_ec2_sin_revisores_se_rechaza(self):
        herramienta = probador()
        bien = dict(self.registro()["observaciones"], vsix=self.registro()["vsix"],
                    archivos_del_wheel=list(herramienta.OBLIGATORIOS))  # el registro guarda la cantidad, no la lista
        self.assertEqual(herramienta.validar(bien, version=__version__), [])
        # Cada condición por separado alcanza para rechazar.
        for clave, valor, texto in (
                ("revisores", {"rc": 2, "esquema": None, "en_contratos": False}, "revisores --json"),
                ("revisores", {"rc": 0, "esquema": "oracle-factory.revisores/1", "en_contratos": False}, "revisores --json"),
                ("proyecto", {"rc": 1, "esquema": "oracle-factory.proyecto/1", "version": __version__}, "proyecto --json"),
                ("proyecto", {"rc": 0, "esquema": "oracle-factory.proyecto/1", "version": "0.1.0a21"}, "proyecto --json"),
                ("vsix", dict(bien["vsix"], contenedor=False), "VSIX"),
                ("vsix", dict(bien["vsix"], version="0.6.0"), "VSIX")):
            with self.subTest(clave=clave, valor=valor):
                self.assertTrue(any(texto in p for p in herramienta.validar(dict(bien, **{clave: valor}), version=__version__)))

    # --- ec3: la VSIX 0.7.0 --------------------------------------------------------------------------------------------
    def test_ec3_la_vsix_de_la_entrega(self):
        herramienta = probador()
        vsix = self.registro()["vsix"]
        self.assertEqual((vsix["archivo"], vsix["version"]), ("oracle-factory-0.7.0.vsix", "0.7.0"))
        self.assertTrue(vsix["restringido"] and vsix["proyecto"] and vsix["contenedor"] and vsix["abrir_cambio"])
        self.assertEqual(vsix["sha256"], herramienta.sha256(self.entrega() / "dist" / vsix["archivo"]))
        self.assertEqual(herramienta.problemas_de_las_guias(vsix["sha256"]), [])

    def test_ec3_una_guia_con_otra_vsix_se_nombra(self):
        herramienta = probador()
        paquete = {"capabilities": {"untrustedWorkspaces": {"supported": "limited"}},
                   "contributes": {"viewsContainers": {"activitybar": [{"id": "factory", "icon": "factory.svg"}]},
                                   "views": {"factory": [{"id": "factory.cambios"}]},
                                   "commands": [{"command": "factory.cambio.abrir"}]}}
        codigo = "workbench.trust.manage; correr(raiz, ['proyecto', '--json']); registerCommand('factory.cambio.abrir', f)"
        completo = herramienta.rasgos(paquete, codigo, {"extension/factory.svg"})
        self.assertTrue(all(completo.values()), completo)
        for falta, codigo_, nombres in (("restringido", codigo.replace("workbench.trust.manage", ""), {"extension/factory.svg"}),
                                        ("abrir_cambio", codigo.replace("'factory.cambio.abrir'", "'otro'"), {"extension/factory.svg"}),
                                        ("contenedor", codigo, set())):
            with self.subTest(falta=falta):
                self.assertFalse(herramienta.rasgos(paquete, codigo_, nombres)[falta])
        problemas = probador().problemas_de_las_guias("a" * 64, {"docs/tablero.md": "oracle-factory-0.6.0.vsix"})
        self.assertTrue(any("0.6.0" in p for p in problemas), problemas)
        publicada = next(iter(docs_al_dia.versiones_admitidas(ROOT, __version__) - {__version__}), __version__)
        self.assertIn(
            f"docs/tablero.md: no descarga la VSIX desde releases/download/v{publicada}/oracle-factory-0.7.0.vsix",
            problemas,
        )

    # --- ec4: el registro --------------------------------------------------------------------------------------------------
    def test_ec4_registro_con_hashes_y_sin_sobrescribir(self):
        herramienta = probador()
        registro = self.registro()
        self.assertEqual(registro["version"], __version__)
        self.assertIs(registro["publicada"], False)
        self.assertEqual(herramienta.problemas_del_registro(registro), [])
        for tipo in ("wheel", "sdist"):
            self.assertEqual(registro["hashes"][tipo], herramienta.sha256(self.entrega() / "dist" / registro["archivos"][tipo]))
        self.assertEqual(registro["archivos_obligatorios"], list(herramienta.OBLIGATORIOS))
        self.assertTrue((self.entrega() / "registro.json").read_text(encoding="utf-8").startswith('{\n  "'))
        with self.assertRaises(FileExistsError):
            herramienta.main(["--salida", str(self.entrega())])
        with tempfile.TemporaryDirectory() as tmp:  # un enlace roto en lugar del registro tampoco se pisa
            destino = Path(tmp) / "entrega"
            destino.mkdir()
            (destino / "registro.json").symlink_to(destino / "ausente")
            with self.assertRaises(FileExistsError):
                herramienta.main(["--salida", str(destino)])
        # Una entrega que falla sale con 1 y dice el resumen con los tres hashes cortados a 12.
        import io
        from contextlib import redirect_stdout
        from unittest.mock import patch
        hashes = {"wheel": "a" * 64, "sdist": "b" * 64}
        falso = {"hashes": hashes, "archivos": {"wheel": "w.whl", "sdist": "s.tar.gz"}, "limites": ["l"], "version": VERSION,
                 "publicada": False, "observaciones": {}, "problemas": []}
        with tempfile.TemporaryDirectory() as tmp:
            salida, stdout = Path(tmp) / "entrega", io.StringIO()
            salida.mkdir()
            with patch.object(herramienta.base, "construir", return_value={"wheel": Path("w.whl")}), \
                    patch.object(herramienta.base, "instalar", return_value=(Path("f"), Path("p"))), \
                    patch.object(herramienta, "observar", return_value={"archivos_del_wheel": [], "descripcion_pide": [VERSION]}), \
                    patch.object(herramienta, "armar_vsix", return_value={"sha256": "c" * 64}), \
                    patch.object(herramienta, "validar", return_value=["algo falló"]), \
                    patch.object(herramienta.base, "registro", return_value=falso), redirect_stdout(stdout):
                codigo = herramienta.main(["--salida", str(salida)])
            texto = (salida / "registro.json").read_text(encoding="utf-8")
        self.assertEqual(codigo, 1)
        self.assertTrue(texto.startswith('{\n  "'))
        self.assertIn(f"Entrega {VERSION}: CON PROBLEMAS; wheel aaaaaaaaaaaa, sdist bbbbbbbbbbbb, VSIX cccccccccccc;", stdout.getvalue())
        self.assertIn("algo falló", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
