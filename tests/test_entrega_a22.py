"""ec1–ec4: versión candidata a22 (ec1), el wheel instalado responde y habla `revisores` (ec2), la VSIX 0.7.0 viaja con la
entrega (ec3) y el registro conserva los hashes (ec4)."""
import importlib
import json
from pathlib import Path
import tempfile
import tomllib
import unittest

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
            if probador().main(["--salida", str(salida)]) != 0:
                raise AssertionError("el probador de la entrega a22 falló")
        return cls._entrega

    def registro(self):
        return json.loads((self.entrega() / "registro.json").read_text(encoding="utf-8"))

    # --- ec1: la versión es a22 y las notas dicen qué trae -----------------------------------------------------------------
    def test_ec1_version_metadatos_cli_lock_y_notas(self):
        import oracle_factory
        self.assertEqual(tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"], VERSION)
        self.assertEqual(oracle_factory.__version__, VERSION)
        [propio] = [p for p in tomllib.loads((ROOT / "uv.lock").read_text())["package"] if p["name"] == "oracle-factory"]
        self.assertEqual(propio["version"], VERSION)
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
        self.assertEqual(obs["cli_version"], {"rc": 0, "salida": f"oracle-factory {VERSION}"})
        self.assertFalse(obs["importacion"]["desde_el_checkout"])
        self.assertEqual(obs["proyecto"], {"rc": 0, "esquema": "oracle-factory.proyecto/1", "version": VERSION})
        self.assertEqual(obs["revisores"], {"rc": 0, "esquema": "oracle-factory.revisores/1", "en_contratos": True})
        self.assertEqual(registro["descripcion_pide"], [VERSION])

    def test_ec2_sin_revisores_se_rechaza(self):
        obs = dict(self.registro()["observaciones"])
        obs["revisores"] = {"rc": 2, "esquema": None, "en_contratos": False}
        self.assertTrue(any("revisores --json" in p for p in probador().validar(obs)))

    # --- ec3: la VSIX 0.7.0 --------------------------------------------------------------------------------------------
    def test_ec3_la_vsix_de_la_entrega(self):
        herramienta = probador()
        vsix = self.registro()["vsix"]
        self.assertEqual((vsix["archivo"], vsix["version"]), ("oracle-factory-0.7.0.vsix", "0.7.0"))
        self.assertTrue(vsix["restringido"] and vsix["proyecto"] and vsix["contenedor"] and vsix["abrir_cambio"])
        self.assertEqual(vsix["sha256"], herramienta.sha256(self.entrega() / "dist" / vsix["archivo"]))
        self.assertEqual(herramienta.problemas_de_las_guias(vsix["sha256"]), [])

    def test_ec3_una_guia_con_otra_vsix_se_nombra(self):
        problemas = probador().problemas_de_las_guias("a" * 64, {"docs/tablero.md": "oracle-factory-0.6.0.vsix"})
        self.assertTrue(any("0.6.0" in p for p in problemas), problemas)
        self.assertTrue(any("v0.1.0a22" in p for p in problemas), problemas)

    # --- ec4: el registro --------------------------------------------------------------------------------------------------
    def test_ec4_registro_con_hashes_y_sin_sobrescribir(self):
        herramienta = probador()
        registro = self.registro()
        self.assertEqual(registro["version"], VERSION)
        self.assertIs(registro["publicada"], False)
        self.assertEqual(herramienta.problemas_del_registro(registro), [])
        for tipo in ("wheel", "sdist"):
            self.assertEqual(registro["hashes"][tipo], herramienta.sha256(self.entrega() / "dist" / registro["archivos"][tipo]))
        with self.assertRaises(FileExistsError):
            herramienta.main(["--salida", str(self.entrega())])


if __name__ == "__main__":
    unittest.main()
