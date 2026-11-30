"""Pedir una revisión independiente: configuración de revisores, pedido y validación de lo que devuelven.

Puro salvo `ejecutar_revisor`: la CLI prepara el checkout y el paquete, y registra el evento.
"""
from __future__ import annotations

from importlib import resources
import contextlib
import os
import re
from pathlib import Path
import signal
from string import Template
import subprocess

EJEMPLO = ('"revisores": {"codex": {"comando": ["ask-codex", "{pedido}", "{carpeta}", "{registro}"], '
           '"proveedor": "codex", "modelo": "gpt-6-luna", "tope_minutos": 90}}')
SEGUNDOS_POR_MINUTO = 60  # las pruebas lo achican para no esperar minutos
MARCADORES = ('{pedido}', '{pedido_archivo}', '{carpeta}', '{informe}', '{registro}', '{paquete}', '{checkout}', '{esfuerzo}')
REQUERIDOS = {'comando', 'proveedor', 'modelo', 'tope_minutos'}
ESQUEMA = 'oracle-factory.revisores/1'


class RevisorInvalido(ValueError):
    pass


def validar_config(revisores) -> dict:
    """La sección `revisores` de la configuración, comprobada; RevisorInvalido con el problema si no sirve."""
    if not isinstance(revisores, dict):
        raise RevisorInvalido('revisores debe ser un objeto nombre → revisor')
    for nombre, r in revisores.items():
        if not re.fullmatch(r'[a-z][a-z0-9-]{0,39}', nombre):  # va en nombres de archivo y de carpeta
            raise RevisorInvalido(f'revisor {nombre!r}: el nombre es minúsculas, dígitos y guiones, de hasta 40 caracteres')
        if not isinstance(r, dict) or not REQUERIDOS <= set(r) <= REQUERIDOS | {'esfuerzo'}:
            raise RevisorInvalido(f'revisor {nombre}: se requieren comando, proveedor, modelo y tope_minutos, y se admite esfuerzo')
        if not (isinstance(r['comando'], list) and r['comando'] and all(isinstance(a, str) and a for a in r['comando'])):
            raise RevisorInvalido(f'revisor {nombre}: comando debe ser una lista no vacía de argumentos')
        # Una llave que queda después de sacar los marcadores conocidos es un error de tipeo (las llaves literales no se admiten).
        desconocidos = sorted(a for a in r['comando'] if re.search('[{}]', re.sub('|'.join(map(re.escape, MARCADORES)), '', a)))
        if desconocidos:
            raise RevisorInvalido(f'revisor {nombre}: llaves fuera de un marcador en {", ".join(desconocidos)}; '
                                  f'se pueden usar {", ".join(MARCADORES)}')
        if not all(isinstance(r[k], str) and r[k] for k in ('proveedor', 'modelo')):
            raise RevisorInvalido(f'revisor {nombre}: proveedor y modelo son textos')
        if type(r['tope_minutos']) is not int or not 0 < r['tope_minutos'] <= 24 * 60:
            raise RevisorInvalido(f'revisor {nombre}: tope_minutos es un entero entre 1 y 1440')
        if 'esfuerzo' in r and not (isinstance(r['esfuerzo'], str) and re.fullmatch('[a-z]+', r['esfuerzo'])):
            raise RevisorInvalido(f'revisor {nombre}: esfuerzo es una palabra en minúsculas (por ejemplo low, medium, high o xhigh)')
        if 'esfuerzo' not in r and any('{esfuerzo}' in a for a in r['comando']):
            raise RevisorInvalido(f'revisor {nombre}: el comando usa {{esfuerzo}} y el revisor no declara esfuerzo')
    return revisores


def lista(revisores: dict) -> dict:
    """`revisores --json`: cada revisor (ya validado) sin su comando, que puede llevar variables de entorno o secretos."""
    return {'esquema': ESQUEMA, 'revisores': [
        {'nombre': nombre, 'proveedor': r['proveedor'], 'modelo': r['modelo'], 'esfuerzo': r.get('esfuerzo'),
         'tope_minutos': r['tope_minutos'], 'rol': 'revisa'} for nombre, r in sorted(revisores.items())]}


def plantilla(raiz: Path) -> str:
    propia = raiz / '.factory' / 'pedido-revision.md'
    if propia.is_file() and not propia.is_symlink():
        return propia.read_text(encoding='utf-8')
    return resources.files('oracle_factory').joinpath('data/pedido_revision.md').read_text(encoding='utf-8')


def pedido(texto_plantilla: str, valores: dict, extra: str | None) -> str:
    texto = Template(texto_plantilla).safe_substitute(valores)
    return texto + (f'\nIndicaciones de quien pide la revisión:\n{extra}\n' if extra else '')


def argumentos(comando: list[str], valores: dict) -> list[str]:
    """El comando con los marcadores reemplazados; sin shell, cada argumento es uno solo.

    Una sola pasada: un valor que contiene un marcador (el pedido puede citar `{informe}`) se pasa tal cual.
    """
    patron = re.compile('|'.join(map(re.escape, MARCADORES)))
    return [patron.sub(lambda m: str(valores[m.group()[1:-1]]), arg) for arg in comando]


def ejecutar_revisor(argv: list[str], cwd: Path, registro: Path, tope_minutos: int) -> str:
    """'ok', 'tope' o 'no_inicia'. La salida del revisor va a `registro`; al vencer el tope se detiene todo su grupo de procesos."""
    with open(registro, 'wb') as salida:
        try:
            proceso = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=salida, stderr=subprocess.STDOUT,
                                       start_new_session=True)
        except OSError as e:
            salida.write(f'no se pudo iniciar {argv[0]}: {e}\n'.encode())
            return 'no_inicia'
        try:
            proceso.wait(timeout=tope_minutos * SEGUNDOS_POR_MINUTO)
            return 'ok'
        except subprocess.TimeoutExpired:
            os.killpg(proceso.pid, signal.SIGTERM)
            try:
                proceso.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            with contextlib.suppress(ProcessLookupError):  # el líder puede haber salido dejando hijos que ignoran SIGTERM
                os.killpg(proceso.pid, signal.SIGKILL)
            proceso.wait()
            return 'tope'
