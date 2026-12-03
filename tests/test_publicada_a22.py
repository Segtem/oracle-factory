"""Publicación de la a22 y detección de instrucciones que quedaron desactualizadas."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from oracle_factory import __version__
from tools import docs_al_dia

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.0a22"
RELEASE = f"https://github.com/Segtem/oracle-factory/releases/tag/v{VERSION}"
VSIX = f"https://github.com/Segtem/oracle-factory/releases/download/v{VERSION}/oracle-factory-0.7.0.vsix"
HASHES = (
    "ed9060dcb11a900dee547ba72fd4db58873b12d766871cbc4f75862deadd0f4f",
    "33efefc59409c993d5d5d212692df7ed8c49f5cac3c8b5359643f7ce8a132fd1",
    "010366d92033d35b0c343afbd0848d203897f5692e8a527bafa7ca122dbed045",
)
HISTORIAL_A21_Y_ANTERIOR = "6014390880906e909b31f32e4101f2953de5926e07af2a6f882122a6478c09e0"


def leer(nombre):
    return (ROOT / nombre).read_text(encoding="utf-8")


class PublicadaA22(unittest.TestCase):
    def test_pd1_las_entradas_muestran_la_publicacion(self):
        encabezado = f"# Oracle Factory {VERSION}\n"
        notas = leer("NOTAS-DE-RELEASE.md")
        self.assertIn(encabezado, notas)
        a22 = notas.split(encabezado, 1)[1].split("\n# Oracle Factory ", 1)[0]
        for dato in (f"**Publicada.** En PyPI como `oracle-factory=={VERSION}`", RELEASE,
                     f"`v{VERSION}`", "`f31f287e`", *HASHES):
            self.assertIn(dato, a22)
        if __version__ == VERSION:
            readme = leer("README.md")
            self.assertIn(f"Está publicada en PyPI y en [GitHub]({RELEASE})", readme)
            portada = leer("site/index.html")
            guia = leer("site/desde-cero.html")
            for nombre in ("site/index.html", "site/desde-cero.html", "site/colaboracion.html", "site/modos.html"):
                self.assertIn(VERSION, leer(nombre), nombre)
            for pagina in (portada, guia):
                self.assertIn(f"oracle-factory=={VERSION}", pagina)
                self.assertNotIn("oracle-factory==0.1.0a21", pagina)
            for novedad in ("revisores --json", "proyecto --json", "0.7.0", "revisor local"):
                self.assertIn(novedad, portada)
            self.assertIn(VSIX, guia)
            self.assertIn("docs/instalacion.md", guia)
            self.assertIn(HASHES[2], leer("docs/instalacion.md"))
            self.assertEqual(docs_al_dia.problemas(ROOT), [])

    def test_pd1_se_conserva_el_historial_de_versiones(self):
        notas = (ROOT / "NOTAS-DE-RELEASE.md").read_bytes()
        a21 = b"# Oracle Factory 0.1.0a21\n"
        self.assertIn(a21, notas)
        previo = notas[notas.index(a21):]
        self.assertEqual(sha256(previo).hexdigest(), HISTORIAL_A21_Y_ANTERIOR)
        if __version__ == VERSION:
            self.assertTrue(notas.startswith(b"# Sin publicar\n"))
            self.assertEqual(notas.split(b"\n# ", 2)[1].splitlines()[0], b"Oracle Factory 0.1.0a22")

    def comprobar_texto(self, nombre, texto):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "pyproject.toml").write_text(f'[project]\nversion = "{VERSION}"\n', encoding="utf-8")
            (raiz / "NOTAS-DE-RELEASE.md").write_text(
                f"# Sin publicar\n\n# Oracle Factory {VERSION}\n\n"
                f"- **Publicada.** En PyPI como `oracle-factory=={VERSION}`.\n", encoding="utf-8")
            with patch.object(docs_al_dia, "textos", return_value={nombre: texto}), \
                    patch.object(docs_al_dia, "subcomandos", return_value=set()):
                return docs_al_dia.problemas(raiz)

    def test_pd2_un_texto_todavia_llama_candidata_a_la_a22(self):
        for nombre in ("README.md", "site/index.html"):
            with self.subTest(nombre=nombre):
                problemas = self.comprobar_texto(nombre, f"La {VERSION} está en preparación.")
                self.assertTrue(any(p.startswith(f"{nombre}:") and "candidata" in p for p in problemas), problemas)

    def test_pd2_una_pagina_todavia_instala_la_a21(self):
        nombre = "site/desde-cero.html"
        problemas = self.comprobar_texto(nombre, "uv tool install oracle-factory==0.1.0a21")
        self.assertIn(f"{nombre}: nombra la versión 0.1.0a21; se admiten {VERSION}", problemas)
