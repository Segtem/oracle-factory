"""eb1–eb4: versión candidata a21 (eb1), la descripción del wheel —la que muestra PyPI— instala su propia versión (eb2, A4-04
de la cuarta auditoría), el wheel instalado responde (eb3) y el registro de la entrega conserva los hashes (eb4)."""
import importlib
import json
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch
import zipfile

from tools import docs_al_dia

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.0a21"


def probador():
    return importlib.import_module("tools.probar_entrega_a21")


_EXTENSION = json.loads((ROOT / "editores/vscode/package.json").read_text(encoding="utf-8"))["version"]


@unittest.skipUnless(_EXTENSION == "0.6.0", "la entrega a21 arma la VSIX 0.6.0 publicada; la extensión 0.7.0 la prueba la próxima entrega")
class EntregaA21(unittest.TestCase):
    _entrega = None

    @classmethod
    def entrega(cls):
        if cls._entrega is None:
            temporal = tempfile.TemporaryDirectory(prefix="test-entrega-a21-")

            def limpiar():
                cls._entrega = None
                temporal.cleanup()
            cls.addClassCleanup(limpiar)
            salida = Path(temporal.name) / "entrega"
            cls._entrega = salida
            if probador().main(["--salida", str(salida)]) != 0:
                raise AssertionError("el probador de la entrega a21 falló")
        return cls._entrega

    def registro(self):
        return json.loads((self.entrega() / "registro.json").read_text(encoding="utf-8"))

    # --- eb1: la versión es a21 en todos lados y las notas dicen qué trae --------------------------------------------------
    def test_eb1_version_metadatos_cli_lock_y_notas(self):
        import oracle_factory
        self.assertEqual(tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"], VERSION)
        self.assertEqual(oracle_factory.__version__, VERSION)
        [propio] = [p for p in tomllib.loads((ROOT / "uv.lock").read_text())["package"] if p["name"] == "oracle-factory"]
        self.assertEqual(propio["version"], VERSION)
        notas = (ROOT / "NOTAS-DE-RELEASE.md").read_text(encoding="utf-8")
        # Antes de publicarse, «en preparación»; publicada-a21 la declara publicada.
        encabezado = next(e for e in (f"# Oracle Factory {VERSION} (en preparación)\n", f"# Oracle Factory {VERSION}\n") if e in notas)
        seccion = notas.split(encabezado, 1)[1].split("\n# Oracle Factory ", 1)[0]
        for trae in ("A4-01", "A4-02", "A4-03", "proyecto --json", "modo restringido"):
            self.assertIn(trae, seccion)
        self.assertEqual(docs_al_dia.problemas(ROOT), [])

    def test_eb1_publicacion_prematura_nombra_el_archivo(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "NOTAS-DE-RELEASE.md").write_text(f"# Oracle Factory {VERSION} (en preparación)\n")
            problemas = docs_al_dia.publicacion_prematura(raiz, VERSION, {"README.md": f"La {VERSION} ya está publicada en PyPI."})
        self.assertTrue(any("README.md:" in p and VERSION in p for p in problemas), problemas)

    # --- eb2: lo que viaja en el paquete instala su propia versión --------------------------------------------------------
    def test_eb2_la_descripcion_del_wheel_pide_su_version(self):
        registro = self.registro()
        self.assertEqual(registro["descripcion_pide"], [VERSION])
        self.assertEqual(registro["observaciones"]["descripcion_pide"], [VERSION])

    def test_eb2_una_descripcion_que_instala_la_anterior_se_rechaza(self):
        herramienta = probador()
        obs = dict(self.registro()["observaciones"])
        obs["descripcion_pide"] = ["0.1.0a20", VERSION]
        self.assertTrue(any("0.1.0a20" in p and "descripción" in p for p in herramienta.validar(obs)))
        with tempfile.TemporaryDirectory() as tmp:
            wheel = Path(tmp) / f"oracle_factory-{VERSION}-py3-none-any.whl"
            with zipfile.ZipFile(wheel, "w") as z:
                z.writestr(f"oracle_factory-{VERSION}.dist-info/METADATA",
                           f"Metadata-Version: 2.4\nName: oracle-factory\nVersion: {VERSION}\n\n"
                           "uv tool install oracle-factory==0.1.0a20\n")
            self.assertEqual(herramienta.versiones_pedidas(herramienta.descripcion_del_wheel(wheel)), ["0.1.0a20"])

    def test_eb2_el_readme_y_docs_no_instalan_otra_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "pyproject.toml").write_text(f'[project]\nversion = "{VERSION}"\n')
            (raiz / "NOTAS-DE-RELEASE.md").write_text(
                f"# Oracle Factory {VERSION} (en preparación)\n\n# Oracle Factory 0.1.0a20\n\n"
                "- **Publicada.** En PyPI como `oracle-factory==0.1.0a20`.\n")
            casos = {"README.md": "uv tool install oracle-factory==0.1.0a20", "docs/instalacion.md": "pip install oracle-factory==0.1.0a20"}
            for nombre, texto in casos.items():
                with self.subTest(nombre=nombre), patch.object(docs_al_dia, "textos", return_value={nombre: texto}), \
                        patch.object(docs_al_dia, "subcomandos", return_value=set()):
                    problemas = docs_al_dia.problemas(raiz)
                self.assertTrue(any(p.startswith(f"{nombre}:") and "0.1.0a20" in p for p in problemas), problemas)
            # La propia versión, aunque esté en preparación, es lo que pide el paquete.
            with patch.object(docs_al_dia, "textos", return_value={"README.md": f"uv tool install oracle-factory=={VERSION}"}), \
                    patch.object(docs_al_dia, "subcomandos", return_value=set()):
                self.assertEqual(docs_al_dia.problemas(raiz), [])
            # La web se publica desde main antes que el paquete: mientras tanto instala la última publicada.
            with patch.object(docs_al_dia, "textos", return_value={"site/desde-cero.html": "uv tool install oracle-factory==0.1.0a20"}), \
                    patch.object(docs_al_dia, "subcomandos", return_value=set()):
                self.assertEqual(docs_al_dia.problemas(raiz), [])

    # --- eb3: el wheel instalado responde fuera del checkout --------------------------------------------------------------
    def test_eb3_wheel_instalado_responde(self):
        registro = self.registro()
        obs = registro["observaciones"]
        self.assertTrue(registro["ok"], registro["problemas"])
        self.assertEqual(obs["importacion"]["version"], VERSION)
        self.assertFalse(obs["importacion"]["desde_el_checkout"])
        self.assertTrue(obs["importacion"]["en_el_entorno"])
        self.assertEqual(obs["cli_version"], {"rc": 0, "salida": f"oracle-factory {VERSION}"})
        self.assertEqual(obs["proyecto"], {"rc": 0, "esquema": "oracle-factory.proyecto/1", "version": VERSION})

    def test_eb3_sin_red_construye_e_instala_desde_la_cache(self):
        # La revisión de codex corre sin red: uv build no podía bajar setuptools y la entrega daba error. Un paso de uv que
        # falla se reintenta sin red (`uv --offline`), con lo que ya está en la caché.
        from types import SimpleNamespace
        herramienta = probador()
        llamadas = []

        def correr(argv, **kwargs):
            llamadas.append(list(argv))
            return SimpleNamespace(returncode=0 if "--offline" in argv else 2, stdout="", stderr="dns error: failed to lookup")
        with patch.object(herramienta.base, "correr", side_effect=correr):
            r = herramienta.base.uv(["uv", "build", "--wheel"], cwd=ROOT)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(llamadas, [["uv", "build", "--wheel"], ["uv", "--offline", "build", "--wheel"]])

    def test_eb3_construye_desde_un_checkout_de_solo_lectura(self):
        # La revisión de codex ve el checkout de sólo lectura: construir no escribe en las fuentes (egg-info, build/).
        import os
        import shutil
        herramienta = probador()
        with tempfile.TemporaryDirectory() as tmp:
            fuente = Path(tmp) / "fuente"  # sin Git: la mutación corre en una copia que no lo tiene
            shutil.copytree(ROOT, fuente, ignore=shutil.ignore_patterns(".git", ".venv", "node_modules", "dist", "build", "*.egg-info",
                                                                         "__pycache__", ".factory"))
            for carpeta, _, archivos in os.walk(fuente):
                for nombre in archivos:
                    os.chmod(Path(carpeta) / nombre, 0o444)
                os.chmod(carpeta, 0o555)
            try:
                artefactos = herramienta.base.construir(Path(tmp) / "dist", raiz=fuente, version=VERSION)
                self.assertTrue(artefactos["wheel"].is_file())
            finally:
                for carpeta, _, _ in os.walk(fuente):
                    os.chmod(carpeta, 0o755)

    def test_eb3_un_proyecto_que_no_responde_se_rechaza(self):
        herramienta = probador()
        obs = dict(self.registro()["observaciones"])
        for proyecto in ({"rc": 2, "esquema": None, "version": None}, {"rc": 0, "esquema": "oracle-factory.proyecto/1", "version": "0.1.0a20"}):
            with self.subTest(proyecto=proyecto):
                obs["proyecto"] = proyecto
                self.assertTrue(any("proyecto --json" in p for p in herramienta.validar(obs)))

    # --- eb4: el registro identifica los bytes probados y no afirma la subida ---------------------------------------------
    def test_eb4_registro_con_hashes_limites_y_sin_sobrescribir(self):
        herramienta = probador()
        salida = self.entrega()
        registro = self.registro()
        self.assertEqual(registro["version"], VERSION)
        self.assertIs(registro["publicada"], False)
        self.assertEqual(herramienta.problemas_del_registro(registro), [])
        for tipo in ("wheel", "sdist"):
            self.assertEqual(registro["hashes"][tipo], herramienta.sha256(salida / "dist" / registro["archivos"][tipo]))
        self.assertTrue(registro["limites"])
        with self.assertRaises(FileExistsError):
            herramienta.main(["--salida", str(salida)])

    def test_eb4_registro_incompleto_se_rechaza(self):
        herramienta = probador()
        registro = {"hashes": {"wheel": "a" * 64}, "versiones": {"python": "3.13", "uv": "uv"},
                    "observaciones": {"x": 1}, "limites": [], "publicada": False}
        problemas = herramienta.problemas_del_registro(registro)
        self.assertTrue(any("sdist" in p for p in problemas))
        self.assertTrue(any("límites" in p for p in problemas))
        self.assertTrue(any("descripción" in p for p in problemas))


    # --- eb5: la VSIX 0.6.0 viaja con la entrega -----------------------------------------------------------------------
    def test_eb5_la_vsix_de_la_entrega(self):
        registro = self.registro()
        vsix = registro["vsix"]
        self.assertEqual((vsix["archivo"], vsix["version"]), ("oracle-factory-0.6.0.vsix", "0.6.0"))
        self.assertTrue(vsix["restringido"])
        self.assertTrue(vsix["proyecto"])
        self.assertEqual(vsix["sha256"], probador().sha256(self.entrega() / "dist" / vsix["archivo"]))
        self.assertEqual(probador().problemas_de_las_guias(vsix["sha256"]), [])

    def test_eb5_la_vsix_es_reproducible(self):
        import subprocess
        import sys
        import os
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp) / "vscode"  # sobre una copia: la prueba no toca el checkout
            shutil.copytree(ROOT / "editores/vscode", copia, ignore=shutil.ignore_patterns("*.vsix"))
            hashes = set()
            for i in (1, 2):
                destino = Path(tmp) / f"{i}.vsix"
                subprocess.run([sys.executable, str(copia / "empaquetar.py"), "--salida", str(destino)], check=True, capture_output=True)
                hashes.add(probador().sha256(destino))
                os.utime(copia / "extension.js", (1, 1))  # otra fecha de modificación no cambia los bytes
            hashes.add(probador().armar_vsix(Path(tmp))["sha256"])  # la del checkout es la misma
        self.assertEqual(len(hashes), 1)

    def test_eb5_una_guia_con_otra_vsix_se_nombra(self):
        herramienta = probador()
        sha = "a" * 64
        textos = {"docs/instalacion.md": "Descargá oracle-factory-0.5.0.vsix", "docs/tablero.md": f"oracle-factory-0.6.0.vsix {'b' * 64}"}
        problemas = herramienta.problemas_de_las_guias(sha, textos)
        self.assertTrue(any("docs/instalacion.md" in p and "0.5.0" in p for p in problemas), problemas)
        self.assertTrue(any("docs/tablero.md" in p and sha[:12] in p for p in problemas), problemas)

    def test_eb5_una_vsix_sin_el_aviso_se_rechaza(self):
        herramienta = probador()
        obs = dict(self.registro()["observaciones"])
        obs["vsix"] = dict(self.registro()["vsix"], restringido=False)
        self.assertTrue(any("VSIX" in p and "restringido" in p for p in herramienta.validar(obs)))

if __name__ == "__main__":
    unittest.main()
