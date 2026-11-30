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
        [ejemplo] = re.findall(r'```json\n(.*?)```', texto, re.S)
        configuracion = json.loads('{' + ejemplo.strip().rstrip(',') + '}')
        self.assertEqual(revisores.validar_config(configuracion['revisores']), configuracion['revisores'])
        for cuidado in ('otra familia', 'un pedido por vez', 'permisos de quien lo lanza'):
            self.assertIn(cuidado, texto)


if __name__ == '__main__':
    unittest.main()
