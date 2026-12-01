"""pd1–pd2: los textos presentan a21 publicada (pd1) y la comprobación de documentación detecta lo que la siga llamando
candidata (pd2)."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import oracle_factory
from tools import docs_al_dia

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.0a21"
WHEEL_SHA256 = "809d038be49f5ce6c395119cfdf17b2411f55c131d18614e14c4ef7a64b035d3"
SDIST_SHA256 = "005527763daba85629562d9ff7b54ddc30b68419bacdaf1f594d94c9218e2c09"
VSIX_SHA256 = "0e40bab58d4ebde7c72d5769f17f120f2a4a0154db804e0c32d3184fc2d3d37a"
ENTRADAS = ("README.md", "docs/colaboracion.md", "site/index.html", "site/desde-cero.html", "site/colaboracion.html",
            "site/modos.html")


def leer(nombre):
    return (ROOT / nombre).read_text(encoding="utf-8")


class PublicadaA21(unittest.TestCase):
    # --- pd1: la publicación aparece en los textos y el historial sigue completo ------------------------------------------
    def test_pd1_notas_nombran_publicacion_y_artefactos(self):
        notas = leer("NOTAS-DE-RELEASE.md")
        # Mientras se prepara la versión siguiente, sus notas «en preparación» van arriba (como en entrega-a21).
        self.assertTrue(notas.startswith(("# Sin publicar\n", f"# Oracle Factory {oracle_factory.__version__} (en preparación)\n")))
        self.assertIn(f"\n# Oracle Factory {VERSION}\n", notas)
        self.assertNotIn(f"{VERSION} (en preparación)", notas)
        a21 = notas.split(f"\n# Oracle Factory {VERSION}\n", 1)[1].split("\n# Oracle Factory ", 1)[0]
        for dato in (f"**Publicada.** En PyPI como `oracle-factory=={VERSION}`", f"`v{VERSION}`",
                     f"https://github.com/Segtem/oracle-factory/releases/tag/v{VERSION}", WHEEL_SHA256, SDIST_SHA256, VSIX_SHA256):
            self.assertIn(dato, a21)

    def test_pd1_historial_anterior_se_conserva_en_orden(self):
        notas = leer("NOTAS-DE-RELEASE.md")
        versiones = (VERSION, "0.1.0a20", "0.1.0a19", "0.1.0a18")
        posiciones = [notas.index(f"# Oracle Factory {version}\n") for version in versiones]
        self.assertEqual(posiciones, sorted(posiciones))
        for version in versiones[1:]:
            self.assertIn(f"**Publicada.** En PyPI como `oracle-factory=={version}`", notas)

    @unittest.skipUnless(oracle_factory.__version__ == VERSION, "el README de a21 publicada; en a22 el README describe la a22")
    def test_pd1_readme_y_web_instalan_a21_sin_llamarla_candidata(self):
        readme = leer("README.md")
        self.assertTrue(readme.startswith(f"# Oracle Factory — {VERSION} (alpha)\n"))
        self.assertIn(f"Está publicada en PyPI y en [GitHub](https://github.com/Segtem/oracle-factory/releases/tag/v{VERSION})", readme)
        guia = leer("site/desde-cero.html")
        self.assertIn(f"Esta guía describe Factory {VERSION}, publicada en PyPI y en GitHub.", guia)
        self.assertIn(f"oracle-factory=={VERSION}", guia)
        self.assertIn(f"oracle-factory=={VERSION}", leer("site/index.html"))
        for nombre in ENTRADAS:
            texto = leer(nombre)
            self.assertIsNone(docs_al_dia.patron_preparacion(VERSION).search(texto), nombre)
            if nombre == "README.md":
                texto = texto.split("## Historial de versiones", 1)[0]
            self.assertNotIn("oracle-factory==0.1.0a20", texto, nombre)
        self.assertEqual(docs_al_dia.problemas(ROOT), [])

    # --- pd2: lo que siga llamando candidata a la a21 se nombra -----------------------------------------------------------
    def test_pd2_un_texto_que_la_llama_candidata(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "pyproject.toml").write_text(f'[project]\nversion = "{VERSION}"\n')
            (raiz / "NOTAS-DE-RELEASE.md").write_text(
                f"# Sin publicar\n\n# Oracle Factory {VERSION}\n\n- **Publicada.** En PyPI como `oracle-factory=={VERSION}`.\n")
            for nombre in ("README.md", "site/index.html"):
                with self.subTest(nombre=nombre), \
                        patch.object(docs_al_dia, "textos", return_value={nombre: f"La {VERSION} está en preparación."}), \
                        patch.object(docs_al_dia, "subcomandos", return_value=set()):
                    problemas = docs_al_dia.problemas(raiz)
                self.assertTrue(any(p.startswith(f"{nombre}:") and "candidata" in p for p in problemas), problemas)


if __name__ == "__main__":
    unittest.main()
