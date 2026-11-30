"""rl1–rl2: un revisor declara su esfuerzo, que llega a su comando como {esfuerzo} (rl1), y `revisores --json` los lista para
otra interfaz sin su comando (rl2). Lo pidió Factory Code para su vista de revisores."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_revisores as _revisores  # noqa: E402
from oracle_factory import revisores  # noqa: E402

f = _revisores.f


def revisor(**extra):
    return {'comando': ['ask', '{pedido}'], 'proveedor': 'codex', 'modelo': 'gpt-6-luna', 'tope_minutos': 90, **extra}


class Base(_revisores.Revisores):
    def config(self, revisores_):
        ruta = self.root / '.factory/config.json'
        datos = json.loads(ruta.read_text())
        if revisores_ is None:
            datos.pop('revisores', None)
        else:
            datos['revisores'] = revisores_
        ruta.write_text(json.dumps(datos))

    def correr(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            codigo = f.main(['--proyecto', str(self.root), *args])
        return codigo, out.getvalue()


for _nombre in [n for n in dir(_revisores.Revisores) if n.startswith('test_')]:
    setattr(Base, _nombre, None)
del _nombre


class EsfuerzoRl1(Base):
    def test_rl1_el_esfuerzo_llega_al_comando(self):
        self.preparar('ok')
        ruta = self.root / '.factory/config.json'
        datos = json.loads(ruta.read_text())
        datos['revisores']['prueba']['comando'].insert(0, 'CODEX_EFFORT={esfuerzo}')
        datos['revisores']['prueba']['comando'].insert(0, 'env')
        datos['revisores']['prueba']['esfuerzo'] = 'medium'
        ruta.write_text(json.dumps(datos))
        lanzados = []
        with patch.object(revisores, 'ejecutar_revisor', side_effect=lambda argv, *a, **k: lanzados.append(argv) or 'no_inicia'):
            with contextlib.suppress(f.FactoryError):
                self.pedir()
        self.assertEqual(lanzados[0][:2], ['env', 'CODEX_EFFORT=medium'])

    def test_rl1_sin_esfuerzo_como_hoy(self):
        self.assertEqual(revisores.validar_config({'codex': revisor()}), {'codex': revisor()})
        self.assertEqual(revisores.argumentos(['ask', '{pedido}'], {'pedido': 'P'}), ['ask', 'P'])
        self.preparar('ok')
        lanzados = []
        with patch.object(revisores, 'ejecutar_revisor', side_effect=lambda argv, *a, **k: lanzados.append(argv) or 'no_inicia'):
            with contextlib.suppress(f.FactoryError):
                self.pedir()
        self.assertEqual(lanzados[0][0], sys.executable)
        self.assertNotIn('{esfuerzo}', ' '.join(lanzados[0]))

    def test_rl1_un_esfuerzo_invalido(self):
        for nombre, r in (('alto', revisor(esfuerzo='Alto!')), ('numero', revisor(esfuerzo=3)), ('vacio', revisor(esfuerzo='')),
                          ('sin-declarar', revisor(comando=['ask', 'CODEX_EFFORT={esfuerzo}']))):
            with self.subTest(nombre=nombre):
                with self.assertRaises(revisores.RevisorInvalido) as e:
                    revisores.validar_config({nombre: r})
                self.assertIn(nombre, str(e.exception))


class LecturaRl2(Base):
    def test_rl2_la_lista_de_revisores(self):
        self.config({'codex': revisor(esfuerzo='medium', comando=['env', 'TOKEN=secreto', 'ask-codex', '{pedido}']),
                     'agy': revisor(proveedor='agy', modelo='gemini', tope_minutos=60)})
        for agente in ((), ('--agente', 'robot')):
            with self.subTest(agente=agente):
                antes = (self.root / '.factory/config.json').read_bytes()
                codigo, salida = self.correr(*agente, 'revisores', '--json')
                self.assertEqual(codigo, 0)
                datos = json.loads(salida)
                self.assertEqual(datos['esquema'], 'oracle-factory.revisores/1')
                self.assertEqual(datos['revisores'], [
                    {'nombre': 'agy', 'proveedor': 'agy', 'modelo': 'gemini', 'esfuerzo': None, 'tope_minutos': 60, 'rol': 'revisa'},
                    {'nombre': 'codex', 'proveedor': 'codex', 'modelo': 'gpt-6-luna', 'esfuerzo': 'medium', 'tope_minutos': 90,
                     'rol': 'revisa'}])
                self.assertNotIn('secreto', salida)
                self.assertNotIn('ask-codex', salida)
                self.assertEqual((self.root / '.factory/config.json').read_bytes(), antes)

    def test_rl2_sin_revisores(self):
        self.config(None)
        codigo, salida = self.correr('revisores', '--json')
        self.assertEqual(codigo, 0)
        self.assertEqual(json.loads(salida)['revisores'], [])

    def test_rl2_el_contrato(self):
        codigo, salida = self.correr('revisores', '--json')
        _, proyecto = self.correr('proyecto', '--json')
        self.assertEqual(json.loads(proyecto)['contratos']['revisores'], json.loads(salida)['esquema'])


if __name__ == '__main__':
    unittest.main()
