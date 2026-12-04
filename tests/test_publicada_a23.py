"""Notas y guías de la publicación de Oracle Factory 0.1.0a23."""
from hashlib import sha256
from pathlib import Path
import unittest
from unittest.mock import patch

from oracle_factory import __version__
from tools import docs_al_dia, probar_entrega_a22, sitio_paginas


ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.0a23"
ENCABEZADO = f"# Oracle Factory {VERSION}\n"
GITHUB = "https://github.com/Segtem/oracle-factory"
RELEASE = f"{GITHUB}/releases/tag/v{VERSION}"
PYPI = f"https://pypi.org/project/oracle-factory/{VERSION}/"
VSIX = f"{GITHUB}/releases/download/v{VERSION}/oracle-factory-0.7.0.vsix"
HASHES = (
    "c5d2cb7dc6da8c9fd28d3963df8c5ceb62612e55e5737f3819ee3876bbc566c7",
    "f84b6028277c2465627286395d5c807f2a0ab4c900ff218644a354046d838f65",
    "010366d92033d35b0c343afbd0848d203897f5692e8a527bafa7ca122dbed045",
)
HISTORIAL = "57d61d40162099ca8456d81ba19357554c89abd6664735fe8ab636eff7265a31"


def leer(nombre):
    return (ROOT / nombre).read_text(encoding="utf-8")


class PublicadaA23(unittest.TestCase):
    def test_pa1_las_notas_identifican_los_artefactos_publicados(self):
        notas = leer("NOTAS-DE-RELEASE.md")
        self.assertIn(ENCABEZADO, notas)
        seccion = notas.split(ENCABEZADO, 1)[1].split("\n# Oracle Factory ", 1)[0]
        for dato in (f"**Publicada.** En PyPI como `oracle-factory=={VERSION}`",
                     PYPI, RELEASE, f"`v{VERSION}`", "`93cd8f7b`"):
            with self.subTest(dato=dato):
                self.assertIn(dato, seccion)
        for nombre, sha in zip(("Wheel", "Sdist", "VSIX"), HASHES, strict=True):
            self.assertIn(f"  - {nombre} `{sha}`", seccion.splitlines())

    def test_pa1_se_conserva_el_historial(self):
        notas = (ROOT / "NOTAS-DE-RELEASE.md").read_bytes()
        anterior = b"# Oracle Factory 0.1.0a22\n"
        self.assertIn(anterior, notas)
        self.assertEqual(sha256(notas.split(anterior, 1)[1]).hexdigest(), HISTORIAL)
        if __version__ == VERSION:
            self.assertTrue(notas.startswith(b"# Sin publicar\n"))
            self.assertEqual(notas.split(b"\n# ", 2)[1].splitlines()[0],
                             ENCABEZADO[2:].strip().encode())

    @unittest.skipUnless(__version__ == VERSION, "la web sigue la versión vigente")
    def test_pa2_las_entradas_muestran_como_instalar_la_version_publicada(self):
        self.assertIn(f"Está publicada en PyPI y en [GitHub]({RELEASE})", leer("README.md"))
        portada = leer("site/index.html")
        for dato in ("Alchemy", "Cloudflare", "sdist", PYPI, RELEASE):
            self.assertIn(dato, portada)
        for nombre in ("site/index.html", "site/desde-cero.html"):
            texto = leer(nombre)
            self.assertIn(f"oracle-factory=={VERSION}", texto)
            self.assertNotIn("oracle-factory==0.1.0a22", texto)
        for nombre in ("site/colaboracion.html", "site/modos.html"):
            self.assertIn(f"Factory {VERSION}", leer(nombre))
        self.assertIn('href="./desde-cero.html#instalar-vsix"', leer("site/documentacion.html"))
        paso = leer("site/desde-cero.html").split('<p id="instalar-vsix">', 1)
        self.assertEqual(len(paso), 2, "falta el enlace directo a la instalación de VS Code")
        extension = paso[1].split("</section>", 1)[0]
        self.assertIn(f'href="{VSIX}"', extension)
        self.assertIn(f"<code>{HASHES[2]}</code>", extension)
        for nombre in ("docs/instalacion.md", "docs/tablero.md"):
            texto = leer(nombre)
            self.assertIn(VSIX, texto, nombre)
            self.assertIn(HASHES[2], texto, nombre)
        self.assertEqual(sitio_paginas.problemas_de_documentacion(ROOT), [])
        self.assertEqual(docs_al_dia.problemas(ROOT), [])

    @unittest.skipUnless(__version__ == VERSION, "la web sigue la versión vigente")
    def test_pa2_la_comprobacion_detecta_una_instalacion_obsoleta(self):
        nombre = "site/desde-cero.html"
        texto = "uv tool install oracle-factory==0.1.0a22"
        with patch.object(docs_al_dia, "textos", return_value={nombre: texto}), \
                patch.object(docs_al_dia, "subcomandos", return_value=set()):
            problemas = docs_al_dia.problemas(ROOT)
        self.assertIn(f"{nombre}: nombra la versión 0.1.0a22; se admiten {VERSION}", problemas)

        guia = "docs/instalacion.md"
        self.assertEqual(probar_entrega_a22.problemas_de_las_guias(HASHES[2], {guia: f"{VSIX} {HASHES[2]}"}), [])
        enlace_anterior = VSIX.replace(VERSION, "0.1.0a22")
        self.assertEqual(
            probar_entrega_a22.problemas_de_las_guias(HASHES[2], {guia: f"{enlace_anterior} {HASHES[2]}"}),
            [f"{guia}: no descarga la VSIX desde releases/download/v{VERSION}/oracle-factory-0.7.0.vsix"],
        )
