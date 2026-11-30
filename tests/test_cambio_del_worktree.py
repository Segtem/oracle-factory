"""cw1: `proyecto --json` dice el cambio al que pertenece el checkout: por el trailer `Cambio:` de la rama propia o, sin commits
todavía, por la rama `tarea/<sufijo>`. Lo pidió Factory Code para su barra de estado."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_proyecto_para_clientes as _pc  # noqa: E402


class Base(_pc.Base):
    def setUp(self):
        super().setUp()
        self.conectado()
        self.vs = self.nuevo('vs')
        self.otro = self.nuevo('otro')

    def nuevo(self, sufijo):
        self.bien('nuevo', f'Cambio {sufijo}', '--capacidad', 'notas', '--sufijo', sufijo)
        [ident] = [p.name for p in (self.almacen / 'openspec/changes').iterdir() if p.name.endswith(f'-{sufijo}')]
        return ident

    def commit(self, mensaje):
        (self.producto / 'archivo.txt').write_text(mensaje + '\n', encoding='utf-8')
        self.git_en(self.producto, 'add', '-A')
        self.git_en(self.producto, 'commit', '-q', '-m', mensaje)

    def cambio(self, carpeta=None):
        datos = self.proyecto(carpeta or self.producto)
        return datos['cambio'], datos['cambio_por']


for _nombre in [n for n in dir(_pc.Base) if n.startswith('test_')]:
    setattr(Base, _nombre, None)
del _nombre


class CambioCw1(Base):
    def test_cw1_un_worktree_con_commits_del_cambio(self):
        self.git_en(self.producto, 'checkout', '-q', '-b', 'tarea/otra-cosa')
        self.commit(f'Un arreglo\n\nCambio: {self.vs}')
        self.assertEqual(self.cambio(), (self.vs, 'trailer'))

    def test_cw1_un_worktree_recien_creado(self):
        self.git_en(self.producto, 'checkout', '-q', '-b', 'tarea/vs')
        self.assertEqual(self.cambio(), (self.vs, 'rama'))

    def test_cw1_lo_que_viene_de_otra_rama_no_cuenta(self):
        self.git_en(self.producto, 'checkout', '-q', '-b', 'tarea/otro')
        self.commit(f'Lo del otro\n\nCambio: {self.otro}')
        self.git_en(self.producto, 'checkout', '-q', 'main')
        self.git_en(self.producto, 'checkout', '-q', '-b', 'tarea/vs')
        self.git_en(self.producto, 'merge', '-q', '--no-ff', '--no-edit', 'tarea/otro')
        self.assertEqual(self.cambio(), (self.vs, 'rama'))
        self.commit(f'Lo propio\n\nCambio: {self.vs}')
        self.assertEqual(self.cambio(), (self.vs, 'trailer'))

    def test_cw1_sin_cambio(self):
        self.commit(f'En main\n\nCambio: {self.vs}')
        self.assertEqual(self.cambio(), (None, None))  # la rama principal no es de un cambio
        self.git_en(self.producto, 'checkout', '-q', '-b', 'tarea/nada')
        self.assertEqual(self.cambio(), (None, None))
        self.commit('Sin trailer\n\nCambio: 20990101-000000-zzz-no-existe')
        self.assertEqual(self.cambio(), (None, None))  # un trailer que no nombra un cambio que existe
        suelta = self.base / 'suelta'
        suelta.mkdir()
        self.assertEqual(self.cambio(suelta), (None, None))

    def test_cw1_sin_cambio_en_otros_repos(self):
        # Una rama principal que se llama master, un repo sin commits y uno sin Factory: ninguno es de un cambio, y nada se rompe.
        self.git_en(self.producto, 'branch', '-m', 'main', 'master')
        self.commit(f'En master\n\nCambio: {self.vs}')
        self.assertEqual(self.cambio(), (None, None))
        nuevo = self.base / 'nuevo'
        nuevo.mkdir()
        self.git_en(nuevo, 'init', '-q', '-b', 'main')
        (nuevo / '.factory').mkdir()
        self.assertEqual(self.cambio(nuevo), (None, None))
        (nuevo / '.factory').rmdir()
        self.assertEqual(self.cambio(nuevo), (None, None))
        propio = self.base / 'propio'
        (propio / '.factory').mkdir(parents=True)  # registros sin Git
        self.assertEqual(self.cambio(propio), (None, None))
        # CW1-001 de codex: una rama principal con otro nombre (trunk) y sin origin/HEAD no se puede distinguir de la propia: no
        # se usan los trailers, sólo la rama tarea/<sufijo>.
        self.git_en(self.producto, 'branch', '-m', 'master', 'trunk')
        self.assertEqual(self.cambio(), (None, None))
        self.git_en(self.producto, 'checkout', '-q', '-b', 'tarea/vs')
        self.assertEqual(self.cambio(), (self.vs, 'rama'))
        # Segunda vuelta de codex: en una rama tarea/… los commits que no alcanza ninguna otra rama son propios, y su trailer vale.
        self.git_en(self.producto, 'checkout', '-q', '-b', 'tarea/otra-cosa', 'trunk')
        self.commit(f'Lo del otro\n\nCambio: {self.otro}')
        self.assertEqual(self.cambio(), (self.otro, 'trailer'))


if __name__ == '__main__':
    unittest.main()
