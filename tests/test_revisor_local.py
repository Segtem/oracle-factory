"""rv1: la guía explica cómo sumar un revisor local, con un ejemplo que Factory valida y sus cuidados."""
import json
from pathlib import Path
import re
import unittest

from oracle_factory import revisores

ROOT = Path(__file__).resolve().parents[1]


def seccion():
    texto = (ROOT / 'docs/agentes.md').read_text(encoding='utf-8')
    return texto.split('## Con un modelo local\n', 1)[1].split('\n## ', 1)[0]


class RevisorLocalRv1(unittest.TestCase):
    def test_rv1_la_guia_y_su_ejemplo(self):
        texto = seccion()
        bloques = re.findall(r'```json\n(.*?)```', texto, re.S)
        self.assertEqual(len(bloques), 1, 'la sección «Con un modelo local» debe traer un solo bloque json de ejemplo')  # h1 de Bonsai
        [ejemplo] = bloques
        configuracion = json.loads('{' + ejemplo.strip().rstrip(',') + '}')
        self.assertEqual(revisores.validar_config(configuracion['revisores']), configuracion['revisores'])
        prosa = ' '.join(texto.split())  # el párrafo corta líneas en cualquier palabra
        for cuidado in ('otra familia', 'un pedido por vez', 'permisos de quien lo lanza'):
            self.assertIn(cuidado, prosa)
        # h2 de Bonsai: lo que impide lanzar a la vez es compartir el servidor, no la familia del modelo.
        self.assertNotIn('de otra familia, en cambio, se pueden lanzar a la vez', prosa)
        self.assertIn('otro servidor', prosa)


if __name__ == '__main__':
    unittest.main()
