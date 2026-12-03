"""Casos de contrato de la candidata a23 y de sus artefactos."""
from contextlib import redirect_stdout
import importlib
import io
import json
from pathlib import Path
import re
import shutil
import tarfile
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from oracle_factory import __version__
from tools import docs_al_dia, sitio_paginas

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.0a23"
HASH_VSIX = "010366d92033d35b0c343afbd0848d203897f5692e8a527bafa7ca122dbed045"
EJEMPLO = "examples/alchemy-worker/"
ARCHIVOS = (
    ".gitignore", "README.md", "alchemy.run.ts", "destinos.json", "package-lock.json", "package.json",
    "src/worker.ts", "tools/desplegar.sh", "tools/probar.sh", "tools/version.sh", "tools/volver.sh",
)


def probador():
    return importlib.import_module("tools.probar_entrega_a23")


class EntregaA23(unittest.TestCase):
    @classmethod
    def entrega(cls):
        if not hasattr(cls, "salida"):
            temporal = tempfile.TemporaryDirectory(prefix="test-entrega-a23-")
            cls.addClassCleanup(temporal.cleanup)
            salida = Path(temporal.name) / "entrega"
            if probador().main(["--salida", str(salida)]) != 0:
                raise AssertionError("el probador de la a23 falló")
            cls.salida = salida
            cls.addClassCleanup(delattr, cls, "salida")
        return cls.salida

    def registro(self):
        return json.loads((self.entrega() / "registro.json").read_text(encoding="utf-8"))

    def test_ec1_version_coherente(self):
        self.assertEqual(__version__, VERSION)
        metadatos = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
        self.assertEqual(metadatos["version"], VERSION)
        [paquete] = [p for p in tomllib.loads((ROOT / "uv.lock").read_text())["package"] if p["name"] == "oracle-factory"]
        self.assertEqual(paquete["version"], VERSION)
        notas = (ROOT / "NOTAS-DE-RELEASE.md").read_text()
        publicada = f"# Oracle Factory {VERSION}\n"
        encabezado = publicada if publicada in notas else f"# Oracle Factory {VERSION} (en preparación)\n"
        self.assertIn(encabezado, notas)
        a23 = notas.split(encabezado, 1)[1].split("\n# Oracle Factory ", 1)[0]
        for palabra in ("Alchemy", "Cloudflare", "reversión"):
            self.assertIn(palabra, a23)
        for nombre in ("README.md", "docs/instalacion.md"):
            self.assertIn(f"oracle-factory=={VERSION}", (ROOT / nombre).read_text())
        self.assertIn("La versión publicada anterior es [0.1.0a22]", (ROOT / "README.md").read_text())
        web = next(iter(docs_al_dia.versiones_admitidas(ROOT, VERSION) - {VERSION}), VERSION)
        otra = "0.1.0a22" if web == VERSION else VERSION
        for nombre in ("site/index.html", "site/desde-cero.html"):
            pagina = (ROOT / nombre).read_text()
            self.assertIn(f"oracle-factory=={web}", pagina)
            self.assertNotIn(f"oracle-factory=={otra}", pagina)
        urls = []
        for pagina in (ROOT / "site").glob("*.html"):
            urls.extend(re.findall(r'github\.com/Segtem/oracle-factory/blob/([^/]+)/docs/'
                                   r'(instalacion|tutorial-buscaminas|ejemplos-cortos|colaboracion)\.md',
                                   pagina.read_text()))
        self.assertEqual({guia for _, guia in urls}, {"instalacion", "tutorial-buscaminas", "ejemplos-cortos", "colaboracion"})
        self.assertEqual({ref for ref, _ in urls}, {f"v{web}"})
        self.assertEqual(sitio_paginas.problemas_de_documentacion(ROOT), [])
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            shutil.copytree(ROOT / "site", raiz / "site")
            shutil.copytree(ROOT / "docs", raiz / "docs")
            indice = raiz / "site/documentacion.html"
            indice.write_text(indice.read_text().replace(f"/blob/v{web}/docs/instalacion.md",
                                                        "/blob/main/docs/instalacion.md", 1))
            problemas = sitio_paginas.problemas_de_documentacion(raiz)
            self.assertTrue(any("instalacion.md debe ser" in p and f"/blob/v{web}/" in p for p in problemas), problemas)
        self.assertEqual(docs_al_dia.problemas(ROOT), [])

    def test_ec2_wheel_instalado_en_un_entorno_aislado(self):
        registro = self.registro()
        obs = registro["observaciones"]
        self.assertEqual(obs["cli_version"], {"rc": 0, "salida": f"oracle-factory {VERSION}"})
        self.assertFalse(obs["importacion"]["desde_el_checkout"])
        self.assertEqual(obs["proyecto"], {"rc": 0, "esquema": "oracle-factory.proyecto/1", "version": VERSION})
        self.assertEqual(obs["revisores"], {"rc": 0, "esquema": "oracle-factory.revisores/1", "en_contratos": True})
        self.assertEqual(registro["descripcion_pide"], [VERSION])
        herramienta = probador()
        completo = dict(obs, archivos_del_wheel=list(herramienta.anterior.OBLIGATORIOS))
        self.assertEqual(herramienta.validar(completo), [])
        for campo, dato, error in (
            ("descripcion_pide", ["0.1.0a22"], "la descripción del wheel pide instalar"),
            ("proyecto", dict(obs["proyecto"], version="0.1.0a22"), "proyecto --json"),
            ("proyecto", dict(obs["proyecto"], rc=1), "proyecto --json"),
            ("proyecto", dict(obs["proyecto"], esquema="otro"), "proyecto --json"),
            ("revisores", dict(obs["revisores"], en_contratos=False), "revisores --json"),
        ):
            with self.subTest(campo=campo, dato=dato):
                problemas = herramienta.validar(dict(completo, **{campo: dato}))
                self.assertTrue(any(error in texto for texto in problemas), problemas)

    def test_ec3_ejemplo_completo_en_el_archivo_fuente(self):
        registro = self.registro()
        ruta = self.entrega() / "dist" / registro["archivos"]["sdist"]
        esperados = {EJEMPLO + nombre: True for nombre in ARCHIVOS}
        self.assertEqual(registro["observaciones"]["archivos_alchemy"], esperados)
        self.assertEqual(probador().archivos_alchemy(ruta), esperados)
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp)
            ejemplo = copia / EJEMPLO
            shutil.copytree(ROOT / EJEMPLO, ejemplo)
            (ejemplo / "tsconfig.json").write_text("{}")
            (ejemplo / ".alchemy-url").write_text("salida local")
            (ejemplo / "node_modules").mkdir()
            (ejemplo / "node_modules/dependencia.js").write_text("archivo instalado")
            self.assertEqual(probador().archivos_alchemy(ruta, raiz=copia),
                             dict(esperados, **{EJEMPLO + "tsconfig.json": False}))
        with tempfile.TemporaryDirectory() as tmp:
            incompleto = Path(tmp) / "incompleto.tar.gz"
            with tarfile.open(incompleto, "w:gz") as tar:
                datos = b"{}"
                miembro = tarfile.TarInfo("oracle_factory-0.1.0a23/" + EJEMPLO + "package-lock.json")
                miembro.size = len(datos)
                tar.addfile(miembro, io.BytesIO(datos))
            faltan = probador().archivos_alchemy(incompleto)
        self.assertEqual(faltan, dict.fromkeys(esperados, False))
        herramienta = probador()
        obs = dict(registro["observaciones"], archivos_del_wheel=list(herramienta.anterior.OBLIGATORIOS))
        for nombre in ("package-lock.json", "tsconfig.json"):
            obs["archivos_alchemy"] = dict(esperados, **{EJEMPLO + nombre: False})
            self.assertIn(f"el sdist no trae {EJEMPLO}{nombre} con el contenido del candidato", herramienta.validar(obs))

    def test_ec4_registro_completo_y_vsix_identica(self):
        registro = self.registro()
        self.assertEqual(registro["version"], VERSION)
        self.assertIs(registro["publicada"], False)
        self.assertTrue(registro["ok"], registro["problemas"])
        self.assertTrue(registro["observaciones"])
        self.assertEqual(registro["descripcion_pide"], [VERSION])
        self.assertEqual(set(registro["hashes"]), {"wheel", "sdist", "vsix"})
        for tipo, digest in registro["hashes"].items():
            ruta = self.entrega() / "dist" / registro["archivos"][tipo]
            self.assertEqual(probador().base.sha256(ruta), digest)
        self.assertEqual(registro["hashes"]["vsix"], HASH_VSIX)
        herramienta = probador()
        obs = dict(registro["observaciones"], archivos_del_wheel=list(herramienta.anterior.OBLIGATORIOS))
        obs["vsix"] = dict(obs["vsix"], sha256="a" * 64)
        error = "el SHA-256 de la VSIX no coincide con la publicada en a22"
        self.assertIn(error, herramienta.validar(obs))
        dist = self.entrega() / "dist"
        artefactos = {tipo: dist / registro["archivos"][tipo] for tipo in ("wheel", "sdist")}
        artefactos.update({f"{tipo}_sha256": registro["hashes"][tipo] for tipo in artefactos})
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as stdout, \
                patch.object(herramienta.base, "construir", return_value=artefactos), \
                patch.object(herramienta.base, "instalar", return_value=(None, None)), \
                patch.object(herramienta.anterior, "observar", return_value=obs), \
                patch.object(herramienta.anterior, "armar_vsix", return_value=obs["vsix"]):
            self.assertEqual(herramienta.main(["--salida", tmp]), 1)
            fallido = json.loads((Path(tmp) / "registro.json").read_text())
            self.assertFalse(fallido["ok"])
            self.assertIn(error, fallido["problemas"])
            self.assertIn("CON PROBLEMAS", stdout.getvalue())

    def test_ec4_el_registro_existente_se_conserva(self):
        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp)
            ruta = salida / "registro.json"
            ruta.write_bytes(b"registro anterior")
            with self.assertRaises(FileExistsError):
                probador().main(["--salida", str(salida)])
            self.assertEqual(ruta.read_bytes(), b"registro anterior")
            self.assertFalse((salida / "dist").exists())
            ruta.unlink()
            ruta.symlink_to(salida / "ausente")
            with self.assertRaises(FileExistsError):
                probador().main(["--salida", str(salida)])
            self.assertTrue(ruta.is_symlink())
            self.assertFalse((salida / "dist").exists())
