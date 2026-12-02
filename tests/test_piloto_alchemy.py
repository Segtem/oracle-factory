"""pa1–pa2: el ejemplo de Alchemy (examples/alchemy-worker) es un destino válido para Factory, con Alchemy fijado y sin pedir
aprobación propia (pa1), y su Worker dice qué commit corre (pa2). Sin red ni Cloudflare: la prueba real la corre una persona con
su cuenta (`oracle-factory desplegar --autorizar`)."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from oracle_factory import despliegue

ROOT = Path(__file__).resolve().parents[1]
EJEMPLO = ROOT / 'examples/alchemy-worker'
NODE = shutil.which('node')


class DestinoPa1(unittest.TestCase):
    def test_pa1_el_destino_se_carga(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / '.factory').mkdir()
            shutil.copy(EJEMPLO / 'destinos.json', Path(tmp) / '.factory/destinos.json')
            decl = despliegue.cargar(Path(tmp))
        [(nombre, destino)] = decl['destinos'].items()
        for campo in ('construir', 'desplegar', 'version', 'probar', 'volver'):
            self.assertIn(campo, destino, campo)
            comando = destino[campo].split()
            if comando[0] == 'sh':  # los scripts del ejemplo existen
                self.assertTrue((EJEMPLO / comando[1]).is_file(), comando[1])
        self.assertIn('CLOUDFLARE_API_TOKEN', destino['secretos'])
        self.assertTrue(decl['conjunto']['probar'])
        desplegar = (EJEMPLO / destino['desplegar'].split()[1]).read_text(encoding='utf-8')
        for opcion in ('alchemy deploy', '--yes', '--no-input', '--stage'):
            self.assertIn(opcion, desplegar)

    def test_pa1_versiones_fijadas(self):
        paquete = json.loads((EJEMPLO / 'package.json').read_text(encoding='utf-8'))
        dependencias = {**paquete.get('dependencies', {}), **paquete.get('devDependencies', {})}
        self.assertIn('alchemy', dependencias)
        self.assertIn('@alchemy.run/cloudflare', dependencias)
        for nombre, version in dependencias.items():
            with self.subTest(nombre=nombre):
                self.assertRegex(version, r'^\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?$')
        lock = json.loads((EJEMPLO / 'package-lock.json').read_text(encoding='utf-8'))
        for grupo in ('dependencies', 'devDependencies'):
            self.assertEqual(lock['packages'][''].get(grupo, {}), paquete.get(grupo, {}))
        for nombre, version in dependencias.items():
            self.assertEqual(lock['packages'][f'node_modules/{nombre}']['version'], version)


@unittest.skipUnless(NODE, 'hace falta node')
class VersionPa2(unittest.TestCase):
    def test_pa2_el_worker_responde_su_commit(self):
        programa = ("import('./src/worker.ts').then(async m => {"
                    " const r = await m.default.fetch(new Request('https://x.example/version'), {COMMIT: 'abc1234'});"
                    " process.stdout.write(await r.text()); })")
        r = subprocess.run([NODE, '-e', programa], cwd=EJEMPLO, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), 'abc1234')

    def test_pa2_version_sin_despliegue_previo(self):
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp) / 'p'
            shutil.copytree(EJEMPLO, copia, ignore=shutil.ignore_patterns('node_modules', '.alchemy*'))
            r = subprocess.run(['sh', 'tools/version.sh'], cwd=copia, capture_output=True, text=True, timeout=30)
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue(re.search('URL', r.stderr), r.stderr)


if __name__ == '__main__':
    unittest.main()
