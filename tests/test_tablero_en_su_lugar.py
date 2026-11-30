"""ts1–ts2: la vista de Factory tiene su contenedor en la barra de actividad (ts1) y un cambio se abre solo en su propio editor
con factory.cambio.abrir (ts2). Lo pidió Factory Code, que integra la extensión tal cual."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_confianza_del_tablero as _ct  # noqa: E402

EXTENSION = _ct.EXTENSION
PAQUETE = json.loads((EXTENSION / 'package.json').read_text(encoding='utf-8'))


class Base(_ct.Base):
    def dos_cambios(self):
        self.proyecto_real()
        self.bien('nuevo', 'Otro cambio', '--capacidad', 'notas', '--sufijo', 'otro')
        ids = sorted(p.name for p in (self.almacen / 'openspec/changes').iterdir() if p.is_dir() and p.name[0].isdigit())
        [vs] = [i for i in ids if i.endswith('-vs')]
        [otro] = [i for i in ids if i.endswith('-otro')]
        return vs, otro

    def editores(self, *ids, **entorno):
        datos = self.tablero(self.producto, CAMBIOS=json.dumps(list(ids)), **entorno)
        return datos, [p for p in datos['paneles'] if p['tipo'] == 'factory.cambio']


for _nombre in [n for n in dir(_ct.Base) if n.startswith('test_')]:
    setattr(Base, _nombre, None)
del _nombre


class LugarTs1(unittest.TestCase):
    def test_ts1_el_contenedor_y_la_vista(self):
        contribuye = PAQUETE['contributes']
        [contenedor] = [c for c in contribuye['viewsContainers']['activitybar'] if c['id'] == 'factory']
        self.assertEqual(contenedor['title'], 'Factory')
        self.assertEqual([v['id'] for v in contribuye['views']['factory']], ['factory.cambios'])
        self.assertNotIn('explorer', contribuye['views'])
        titulo = {m['command'] for m in contribuye['menus']['view/title'] if m['when'] == 'view == factory.cambios'}
        self.assertEqual(titulo, {'factory.tablero', 'factory.preguntar', 'factory.refrescar'})
        with tempfile.TemporaryDirectory() as tmp:
            vsix = Path(tmp) / 'x.vsix'
            subprocess.run([sys.executable, str(EXTENSION / 'empaquetar.py'), '--salida', str(vsix)], check=True, capture_output=True)
            with zipfile.ZipFile(vsix) as z:
                self.assertIn(f"extension/{contenedor['icon']}", z.namelist())


@unittest.skipUnless(_ct.NODE, 'hace falta node')
class EditorTs2(Base):
    def test_ts2_un_cambio_en_su_editor(self):
        vs, otro = self.dos_cambios()
        _, editores = self.editores(vs, vs)
        self.assertEqual(len(editores), 1)  # abrirlo otra vez muestra el mismo editor
        html = editores[0]['html']
        self.assertIn(f'data-cambio="{vs}"', html)
        self.assertNotIn(otro, html)
        self.assertIn('Notas compartidas', editores[0]['titulo'])

    def test_ts2_un_cambio_que_no_existe(self):
        self.dos_cambios()
        for ident in ('20990101-000000-zzz-no-existe', ''):
            with self.subTest(ident=ident):
                _, [editor] = self.editores(ident)
                self.assertIn('No encuentro el cambio', editor['html'])

    def test_ts2_sin_confianza(self):
        vs, _ = self.dos_cambios()
        datos, [editor] = self.editores(vs, SIN_CONFIANZA='1')
        self.assertIn(_ct.RESTRINGIDO, editor['html'])
        self.assertEqual(datos['procesos'], [])

    def test_ts2_el_menu_de_cada_cambio(self):
        contexto = PAQUETE['contributes']['menus']['view/item/context']
        self.assertIn({'command': 'factory.cambio.abrir', 'when': 'view == factory.cambios && viewItem == cambio'},
                      [{k: m[k] for k in ('command', 'when')} for m in contexto])
        vs, otro = self.dos_cambios()
        [cambio] = [c for c in self.vista(self.producto)['arbol'] if c['etiqueta'] == 'Notas compartidas']
        self.assertEqual(cambio.get('contexto'), 'cambio')
        # KC6-001 de codex: el menú pasa el elemento de la vista (o su TreeItem), no un texto; los dos llevan el ID.
        self.assertEqual(cambio.get('cambio'), vs)
        _, [editor] = self.editores({'cambio': vs})
        self.assertIn(f'data-cambio="{vs}"', editor['html'])
        self.assertNotIn(otro, editor['html'])


if __name__ == '__main__':
    unittest.main()
