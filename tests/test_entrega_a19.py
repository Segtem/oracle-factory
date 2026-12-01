"""La entrega 0.1.0a19: escenarios ea1–ea3, con el repositorio, el wheel construido e instalado de verdad y datos armados para el juicio."""
from copy import deepcopy
from pathlib import Path
import re
import shutil
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import oracle_factory  # noqa: E402
from tools import docs_al_dia, probar_entrega_a19 as pr  # noqa: E402

VERSION = "0.1.0a19"
BUENA = {
    "archivos_del_wheel": ["oracle_factory/__init__.py", pr.SKILL_EN_EL_WHEEL],
    "importacion": {"rc": 0, "archivo": "/entorno/lib/oracle_factory/__init__.py", "version": VERSION, "desde_el_checkout": False, "en_el_entorno": True},
    "cli_version": {"rc": 0, "salida": f"oracle-factory {VERSION}"},
    "ayuda_skill": {"rc": 0, "usage": "usage: oracle-factory skill [-h]"},
    "ayuda_puerta": {"rc": 0, "usage": "usage: oracle-factory puerta [-h]"},
    "ayuda_hooks": {"rc": 0, "usage": "usage: oracle-factory hooks [-h]"},
    "ayuda_verificar": {"rc": 0, "usage": "usage: oracle-factory verificar [-h]"},
    "ayuda_destinos": {"rc": 0, "usage": "usage: oracle-factory destinos [-h]"},
    "ayuda_desplegar": {"rc": 0, "usage": "usage: oracle-factory desplegar [-h]"},
    "ayuda_evidencia": {"rc": 0, "usage": "usage: oracle-factory evidencia [-h]"},
    "ayuda_aprobar-sensor": {"rc": 0, "usage": "usage: oracle-factory aprobar-sensor [-h]"},
    "ayuda_conectar": {"rc": 0, "usage": "usage: oracle-factory conectar [-h]"},
    "ayuda_sincronizar": {"rc": 0, "usage": "usage: oracle-factory sincronizar [-h]"},
    "ayuda_migrar": {"rc": 0, "usage": "usage: oracle-factory migrar [-h]"},
    "skill": {"rc": 0, "empieza_bien": True, "largo": 5000},
    "skill_instalar": {"rc": 0, "stdout": "Skill instalada", "archivo_existe": True, "igual_a_la_del_comando": True},
    "puerta": {"rc": 0, "salida": "Puerta local de salida"},
    "agentes": {"rc": 0, "nombra_la_skill": True, "nombra_el_camino_ligero": True},
    "verificar": {"rc": 0, "esquema": True},
    "destinos": {"rc": 0, "nombres": ["app"]},
    "desplegar_simulado": {"rc": 0, "muestra_el_plan": True},
}
ARTEFACTOS = {"wheel": Path("oracle_factory-0.1.0a19-py3-none-any.whl"), "sdist": Path("oracle_factory-0.1.0a19.tar.gz"),
              "wheel_sha256": "a" * 64, "sdist_sha256": "b" * 64}


class Version(unittest.TestCase):
    # --- ea1: la versión es coherente y declara su estado -------------------------------------------------------------------
    @unittest.skipUnless(oracle_factory.__version__ == VERSION, "prueba de la versión corriente a19; la a20 tiene su propia prueba")
    def test_ea1_la_version_es_la_misma_en_los_metadatos_la_cli_y_el_lock(self):
        self.assertEqual(tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"], VERSION)
        self.assertEqual(oracle_factory.__version__, VERSION)
        [propio] = [p for p in tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))["package"] if p["name"] == "oracle-factory"]
        self.assertEqual(propio["version"], VERSION)

    @unittest.skipUnless(oracle_factory.__version__ == VERSION, "prueba de la versión corriente a19; la a20 tiene su propia prueba")
    def test_ea1_los_textos_y_la_web_estan_al_dia_y_la_a18_y_la_a19_figuran_publicadas(self):
        self.assertEqual(docs_al_dia.problemas(ROOT), [])
        notas = (ROOT / "NOTAS-DE-RELEASE.md").read_text(encoding="utf-8")
        # La a19 pasó de «en preparación» a publicada (publicada-a19): el estado de cada una lo fija test_publicada_a19.
        self.assertEqual(re.findall(r"(?m)^# Oracle Factory (\S+)$", notas)[0], "0.1.0a19")  # la primera versión (antes puede ir «Sin publicar»)
        self.assertIn("**Publicada.** En PyPI como `oracle-factory==0.1.0a19`", notas)
        self.assertIn("**Publicada.** En PyPI como `oracle-factory==0.1.0a18`", notas)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("Versión publicada en PyPI: `oracle-factory==0.1.0a19`", readme)
        self.assertIn("La versión publicada anterior es [0.1.0a18]", readme)
        for archivo in ("site/desde-cero.html", "site/colaboracion.html", "site/modos.html", "docs/colaboracion.md", "README.md"):
            self.assertIn(VERSION, (ROOT / archivo).read_text(encoding="utf-8"), archivo)

    def test_ea1_un_texto_que_quedo_con_la_version_vieja_se_nombra(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            for nombre in ("pyproject.toml", "README.md", "NOTAS-DE-RELEASE.md"):
                shutil.copy2(ROOT / nombre, repo / nombre)
            shutil.copytree(ROOT / "docs", repo / "docs")
            shutil.copytree(ROOT / "site", repo / "site")
            guia = repo / "site/desde-cero.html"
            # La web usa la versión publicada (la del paquete, o la anterior mientras ésta se prepara); se inyecta una obsoleta.
            web = next(iter(docs_al_dia.versiones_admitidas(ROOT, oracle_factory.__version__) - {oracle_factory.__version__}),
                       oracle_factory.__version__)
            texto = guia.read_text(encoding="utf-8")
            self.assertIn(f"Usá la {web}", texto)
            guia.write_text(texto.replace(f"Usá la {web}", "Usá la 0.1.0a15"), encoding="utf-8")
            problemas = docs_al_dia.problemas(repo)
            self.assertTrue(any(p.startswith("site/desde-cero.html:") and "0.1.0a15" in p for p in problemas), problemas)

    @unittest.skipUnless(oracle_factory.__version__ == VERSION, "prueba de la versión corriente a19; la a20 tiene su propia prueba")
    def test_ea1_no_queda_ningun_texto_actual_con_la_version_anterior(self):
        for archivo in ("pyproject.toml", "oracle_factory/__init__.py", "site/desde-cero.html", "site/colaboracion.html", "site/modos.html", "docs/colaboracion.md",
                        "site/index.html"):
            self.assertNotIn("0.1.0a18", (ROOT / archivo).read_text(encoding="utf-8"), archivo)



class Divergencia(unittest.TestCase):
    """La regla permanente de docs_al_dia, sin depender de qué versión es la actual (hallazgo A19-TESTS-DIVERGENCIA-PUBLICACION de
    codex: estos casos vivían en test_publicada_a18, atados a la a18). Una versión inventada, notas armadas y textos sueltos."""
    V = "1.2.3a4"
    CANDIDATA = ("Candidato en preparación `oracle-factory==1.2.3a4`, y su wheel.", "La 1.2.3a4 (en preparación) trae el tablero.",
                 "La 1.2.3a4 en preparación trae el tablero.", "La 1.2.3a4 está en preparación.", "La 1.2.3a4 sigue en preparación.",
                 "Los comandos de instalación se podrán usar cuando se publique esta versión.", "Versión 1.2.3a4 y estado de preparación.",
                 "PREPARACIÓN 1.2.3a4", "Esta guía describe el candidato Factory 1.2.3a4.", "Esta guía describe el candidato 1.2.3a4.",
                 "La versión 1.2.3a4 es la candidata a publicar.", "La 1.2.3a4 es una versión candidata.", "Estado: en preparación: 1.2.3a4.",
                 "Se instala cuando se publique la 1.2.3a4.", "La 1.2.3a4 se publicará pronto.", "Versión 1.2.3a4 en preparación.",
                 "Esta guía describe Factory 1.2.3a4 en preparación para entrega.")
    LEGITIMAS = ("El candidato ca6a267 de la versión 1.2.3a4 fue aprobado.", "El candidato de la revisión de la 1.2.3a4 se prepara aparte.",
                 "El estado de preparación de un cambio se consulta con oracle-factory estado.", "Un cambio en preparación para entrega no se integra.",
                 "La 1.2.3a3 estuvo en preparación y hoy está publicada, igual que la 1.2.3a4.", "Cada candidato lleva su evidencia.",
                 "La 1.2.3a4 corrige el candidato anterior de la guía.", "Preparación de la revisión de la 1.2.3a4.",
                 "La 1.2.3a4 está publicada. El estado de preparación de un cambio se consulta con estado.",
                 "Los cambios se integran cuando se publique un cambio de la rama.", "En preparación: la revisión del cambio, no una versión.",
                 "La 1.2.3a3 fue candidata a publicar antes de la 1.2.3a4.", "El candidato de la 1.2.3a3 pasó la revisión.")

    def notas(self, tmp, encabezado):
        (Path(tmp) / "NOTAS-DE-RELEASE.md").write_text(f"{encabezado}\n\n- Algo.\n", encoding="utf-8")
        return Path(tmp)

    def test_ea1_publicada_en_las_notas_y_candidata_en_un_texto_se_nombra(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = self.notas(tmp, f"# Oracle Factory {self.V}")
            for frase in self.CANDIDATA:
                with self.subTest(frase=frase):
                    [p] = docs_al_dia.preparacion_olvidada(raiz, self.V, {"README.md": f"<p>{frase}</p>"})
                    self.assertTrue(p.startswith(f"README.md: describe la versión {self.V} como candidata o en preparación"), p)
            for frase in self.LEGITIMAS:
                with self.subTest(legitima=frase):
                    self.assertEqual(docs_al_dia.preparacion_olvidada(raiz, self.V, {"README.md": f"<p>{frase}</p>"}), [])

    def test_ea1_en_preparacion_en_las_notas_ni_candidata_es_divergencia_ni_publicada_se_permite(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = self.notas(tmp, f"# Oracle Factory {self.V} (en preparación)")
            self.assertEqual(docs_al_dia.preparacion_olvidada(raiz, self.V, {"README.md": self.CANDIDATA[0]}), [])
            for frase in (f"La {self.V} ya está publicada.", f"La {self.V} está disponible en PyPI.", f"Publicada en PyPI: la {self.V}."):
                with self.subTest(frase=frase):
                    [p] = docs_al_dia.publicacion_prematura(raiz, self.V, {"site/index.html": frase})
                    self.assertIn(f"afirma que la versión {self.V} está publicada", p)
            self.assertEqual(docs_al_dia.publicacion_prematura(raiz, self.V, {"README.md": "La 1.2.3a3 ya está publicada."}), [])

    def test_ea1_sin_notas_la_regla_no_inventa_divergencias(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(docs_al_dia.preparacion_olvidada(Path(tmp), self.V, {"README.md": self.CANDIDATA[0]}), [])
            self.assertEqual(docs_al_dia.publicacion_prematura(Path(tmp), self.V, {"README.md": f"La {self.V} ya está publicada."}), [])

class Juicio(unittest.TestCase):
    # --- ea2: el wheel instalado ofrece lo nuevo (el juicio, con datos armados) -----------------------------------------------
    def test_ea2_lo_observado_correcto_no_tiene_problemas(self):
        self.assertEqual(pr.validar(BUENA), [])

    def roto(self, *camino, valor):
        obs = deepcopy(BUENA)
        destino = obs
        for clave in camino[:-1]:
            destino = destino[clave]
        destino[camino[-1]] = valor
        return pr.validar(obs)

    def test_ea2_el_wheel_sin_la_skill_se_nombra(self):
        [p] = self.roto("archivos_del_wheel", valor=["oracle_factory/__init__.py"])
        self.assertIn(pr.SKILL_EN_EL_WHEEL, p)

    def test_ea2_un_comando_instalado_que_falla_se_nombra(self):
        for camino, dicen in ((("skill_instalar", "rc"), "skill --instalar"), (("skill_instalar", "archivo_existe"), "skill --instalar"),
                              (("skill_instalar", "igual_a_la_del_comando"), "skill --instalar"), (("skill", "empieza_bien"), "oracle-factory skill"),
                              (("puerta", "rc"), "puerta"), (("agentes", "nombra_la_skill"), "agentes"), (("agentes", "nombra_el_camino_ligero"), "agentes"),
                              (("destinos", "rc"), "destinos"), (("destinos", "nombres"), "destinos"), (("desplegar_simulado", "rc"), "desplegar"), (("desplegar_simulado", "muestra_el_plan"), "desplegar"), (("verificar", "rc"), "verificar"), (("verificar", "esquema"), "verificar"), (("ayuda_destinos", "rc"), "destinos"), (("ayuda_skill", "rc"), "skill"), (("ayuda_puerta", "usage"), "puerta"), (("ayuda_hooks", "rc"), "hooks"),
                              (("ayuda_evidencia", "rc"), "evidencia"), (("ayuda_aprobar-sensor", "rc"), "aprobar-sensor"),
                              (("ayuda_conectar", "usage"), "conectar"), (("ayuda_sincronizar", "rc"), "sincronizar"),
                              (("ayuda_migrar", "rc"), "migrar")):
            with self.subTest(camino=camino):
                [p] = self.roto(*camino, valor=1 if camino[-1] == "rc" else False if camino[-1] != "usage" else "")
                self.assertIn(dicen, p)

    def test_ea2_la_version_o_el_origen_equivocados_se_nombran(self):
        self.assertTrue(any("0.1.0a18" in p for p in self.roto("importacion", "version", valor="0.1.0a18")))
        self.assertTrue(any("fuera del entorno nuevo" in p for p in self.roto("importacion", "desde_el_checkout", valor=True)))
        self.assertTrue(any("fuera del entorno nuevo" in p for p in self.roto("importacion", "archivo", valor="")))
        self.assertTrue(any("fuera del entorno nuevo" in p for p in self.roto("importacion", "en_el_entorno", valor=False)))  # ni del checkout ni del entorno: de otro lado
        self.assertTrue(any("--version" in p for p in self.roto("cli_version", "salida", valor="oracle-factory 0.1.0a18")))
        self.assertTrue(any("--version" in p for p in self.roto("cli_version", "rc", valor=2)))


@unittest.skipUnless(shutil.which("uv") and oracle_factory.__version__ == VERSION,
                     "wheel real de a19; el wheel corriente de a20 tiene su propia prueba")
class WheelReal(unittest.TestCase):
    """El wheel de verdad: construido con uv build, instalado en un venv nuevo y probado desde otra carpeta; una sola vez para toda la clase."""
    _datos = None

    @classmethod
    def datos(cls):
        if cls._datos is None:
            tmp = tempfile.TemporaryDirectory(prefix="test-entrega-a19-")
            cls.addClassCleanup(tmp.cleanup)
            cls.addClassCleanup(setattr, cls, "_datos", None)
            base = Path(tmp.name)
            artefactos = pr.construir(base / "dist")
            factory, python = pr.instalar(base / "venv", artefactos["wheel"])
            trabajo = base / "trabajo"
            trabajo.mkdir()
            cls._datos = (artefactos, pr.observar(artefactos["wheel"], factory, python, trabajo), (base, factory, python))
        return cls._datos

    def test_ea2_el_wheel_construido_e_instalado_cumple_lo_prometido(self):
        artefactos, obs, _ = self.datos()
        self.assertEqual(pr.validar(obs), [])
        self.assertIn(pr.SKILL_EN_EL_WHEEL, obs["archivos_del_wheel"])
        self.assertEqual(obs["importacion"]["version"], VERSION)
        self.assertFalse(obs["importacion"]["desde_el_checkout"])
        self.assertTrue(obs["importacion"]["en_el_entorno"])
        self.assertTrue(artefactos["wheel"].name.endswith("-py3-none-any.whl"))
        self.assertTrue(artefactos["sdist"].name.endswith(".tar.gz"))

    def test_ea2_si_el_modulo_estuviera_dentro_del_checkout_se_detecta(self):
        artefactos, _, (base, factory, python) = self.datos()
        trabajo = base / "trabajo2"
        trabajo.mkdir()
        obs = pr.observar(artefactos["wheel"], factory, python, trabajo, raiz=base / "venv")  # «el checkout» es el entorno: el módulo está adentro
        self.assertTrue(obs["importacion"]["desde_el_checkout"])
        self.assertTrue(any("fuera del entorno nuevo" in p for p in pr.validar(obs)))

    def test_ea2_si_el_modulo_viene_de_fuera_del_entorno_se_detecta(self):
        artefactos, _, (base, factory, python) = self.datos()
        trabajo = base / "trabajo3"
        trabajo.mkdir()
        otro = base / "otro" / "bin"
        otro.mkdir(parents=True)
        envoltorio = otro / "python"  # corre el python del entorno pero «vive» fuera de él
        envoltorio.write_text(f'#!/bin/sh\nexec "{python}" "$@"\n', encoding="utf-8")
        envoltorio.chmod(0o755)
        obs = pr.observar(artefactos["wheel"], factory, envoltorio, trabajo)
        self.assertEqual(obs["importacion"]["rc"], 0)
        self.assertFalse(obs["importacion"]["en_el_entorno"])
        self.assertTrue(any("fuera del entorno nuevo" in p for p in pr.validar(obs)))

    def test_ea3_main_construye_instala_juzga_y_deja_el_registro(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp) / "entrega"
            self.assertEqual(pr.main(["--salida", str(salida)]), 0)
            reg = json.loads((salida / "registro.json").read_text(encoding="utf-8"))
            self.assertEqual(pr.problemas_del_registro(reg), [])
            self.assertTrue(reg["ok"] and reg["publicada"] is False)
            self.assertEqual(reg["hashes"]["wheel"], pr.sha256(salida / "dist" / reg["archivos"]["wheel"]))
            self.assertEqual(reg["hashes"]["sdist"], pr.sha256(salida / "dist" / reg["archivos"]["sdist"]))
            with self.assertRaises(FileExistsError):
                pr.main(["--salida", str(salida)])  # no pisa una entrega anterior

    def test_ea2_la_construccion_exige_una_carpeta_nueva(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileExistsError):
                pr.construir(Path(tmp))


class ConFalsos(unittest.TestCase):
    """El probador con herramientas falsas: casos que el wheel real no produce."""

    def test_ea2_una_construccion_con_el_wheel_pero_sin_el_sdist_falla(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            def uv_build(argv, **kw):
                out = Path(argv[argv.index("--out-dir") + 1])
                (out / f"oracle_factory-{VERSION}-py3-none-any.whl").write_bytes(b"x")  # sin sdist
                return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()
            with patch.object(pr, "correr", side_effect=uv_build):
                with self.assertRaises(FileNotFoundError):
                    pr.construir(Path(tmp) / "dist")

    def test_ea2_lo_instalado_que_no_coincide_con_lo_que_muestra_el_comando_se_detecta(self):
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            falso = base / "oracle-factory"
            falso.write_text('#!/bin/sh\ncase "$*" in\n"skill --instalar") mkdir -p .claude/skills/oracle-factory; echo B > .claude/skills/oracle-factory/SKILL.md; echo ok;;\n'
                             '"skill") printf -- \'---\\nname: oracle-factory\\n---\\nA\\n\';;\n*) echo "usage: oracle-factory $1";;\nesac\n', encoding="utf-8")
            falso.chmod(0o755)
            wheel = base / "w.whl"
            with zipfile.ZipFile(wheel, "w") as z:
                z.writestr(pr.SKILL_EN_EL_WHEEL, "x")
            trabajo = base / "trabajo"
            trabajo.mkdir()
            obs = pr.observar(wheel, falso, Path(sys.executable), trabajo, raiz=base / "otro")
            self.assertTrue(obs["skill_instalar"]["archivo_existe"])
            self.assertFalse(obs["skill_instalar"]["igual_a_la_del_comando"])
            self.assertTrue(any("skill --instalar" in p for p in pr.validar(obs)))

    def test_ea3_main_sale_con_1_si_el_juicio_o_el_registro_tienen_problemas(self):
        from unittest.mock import patch
        import json
        for parche, dice in ((("validar", ["algo mal"]), "juicio"), (("problemas_del_registro", ["falta algo"]), "registro")):
            with self.subTest(dice=dice), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(pr, "construir", return_value=dict(ARTEFACTOS, wheel=Path(tmp) / "w.whl", sdist=Path(tmp) / "s.tar.gz")), \
                    patch.object(pr, "instalar", return_value=(Path("f"), Path("p"))), patch.object(pr, "observar", return_value=BUENA), \
                    patch.object(pr, parche[0], return_value=parche[1]):
                (Path(tmp) / "s").mkdir()  # lo que haría `construir`, que acá es falso
                self.assertEqual(pr.main(["--salida", str(Path(tmp) / "s")]), 1)
                self.assertTrue((Path(tmp) / "s" / "registro.json").is_file())
                guardado = json.loads((Path(tmp) / "s" / "registro.json").read_text())
                self.assertEqual(guardado["publicada"], False)
                self.assertFalse(guardado["ok"])  # el registro no se contradice: con problemas, ok es falso
                self.assertTrue(guardado["problemas"])


class Registro(unittest.TestCase):
    # --- ea3: el registro de la entrega -------------------------------------------------------------------------------------------
    def test_ea3_un_registro_completo_tiene_hashes_versiones_observaciones_y_limites_y_no_dice_publicada(self):
        reg = pr.registro(ARTEFACTOS, BUENA, [])
        self.assertEqual(pr.problemas_del_registro(reg), [])
        self.assertEqual((reg["hashes"], reg["publicada"], reg["ok"]), ({"wheel": "a" * 64, "sdist": "b" * 64}, False, True))
        self.assertTrue(reg["limites"] and reg["observaciones"] and reg["versiones"]["python"] and reg["versiones"]["uv"])
        self.assertTrue(any("No publica nada" in l for l in reg["limites"]))
        self.assertTrue(any("no es reproducible" in l for l in reg["limites"]))
        self.assertNotIn("archivos_del_wheel", reg["observaciones"])  # sólo la cuenta, no la lista entera

    def test_ea3_a_un_registro_incompleto_la_validacion_le_dice_que_falta(self):
        reg = pr.registro(ARTEFACTOS, BUENA, [])
        for quitar, dice in (("limites", "límites"), ("observaciones", "observaciones")):
            roto = deepcopy(reg)
            roto[quitar] = []
            self.assertTrue(any(dice in p for p in pr.problemas_del_registro(roto)), quitar)
        roto = deepcopy(reg)
        roto["hashes"]["wheel"] = "corto"
        self.assertTrue(any("hash sha256 del wheel" in p for p in pr.problemas_del_registro(roto)))
        roto = deepcopy(reg)
        roto["hashes"]["sdist"] = None
        self.assertTrue(any("hash sha256 del sdist" in p for p in pr.problemas_del_registro(roto)))
        roto = deepcopy(reg)
        roto["versiones"]["uv"] = ""
        self.assertTrue(any("versiones" in p for p in pr.problemas_del_registro(roto)))
        roto = deepcopy(reg)
        roto["publicada"] = True
        self.assertTrue(any("publicada" in p for p in pr.problemas_del_registro(roto)))

    def test_ea3_un_juicio_con_problemas_deja_el_registro_en_rojo_y_con_el_detalle(self):
        obs = deepcopy(BUENA)
        obs["archivos_del_wheel"] = []
        problemas = pr.validar(obs)
        reg = pr.registro(ARTEFACTOS, obs, problemas)
        self.assertFalse(reg["ok"])
        self.assertEqual(reg["problemas"], problemas)
        self.assertEqual(pr.problemas_del_registro(reg), [])  # un registro en rojo es un registro válido: dice la verdad


if __name__ == "__main__":
    unittest.main()
