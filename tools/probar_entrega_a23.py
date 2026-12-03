"""Construye y verifica la a23, el ejemplo de Alchemy del sdist y la VSIX publicada con la a22."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import probar_entrega_a22 as anterior  # noqa: E402

base = anterior.base
VERSION = "0.1.0a23"
VSIX_SHA256 = "010366d92033d35b0c343afbd0848d203897f5692e8a527bafa7ca122dbed045"
ALCHEMY = "examples/alchemy-worker/"
OBLIGATORIOS = tuple(ALCHEMY + nombre for nombre in (
    ".gitignore", "README.md", "alchemy.run.ts", "destinos.json", "package-lock.json", "package.json",
    "src/worker.ts", "tools/desplegar.sh", "tools/probar.sh", "tools/version.sh", "tools/volver.sh",
))


def archivos_alchemy(sdist: Path, raiz: Path = ROOT) -> dict[str, bool]:
    """Comprueba el contenido del ejemplo en el sdist sin extraer archivos al disco."""
    esperados = set(OBLIGATORIOS)
    for carpeta, directorios, archivos in os.walk(raiz / ALCHEMY):
        directorios[:] = [d for d in directorios if d not in {".alchemy", "node_modules"}]
        esperados.update((Path(carpeta) / nombre).relative_to(raiz).as_posix()
                         for nombre in archivos if not nombre.startswith(".alchemy-"))
    iguales = dict.fromkeys(sorted(esperados), False)
    with tarfile.open(sdist, "r:gz") as tar:
        for miembro in tar:
            nombre = "/".join(PurePosixPath(miembro.name).parts[1:])
            if nombre in iguales and miembro.isfile():
                with tar.extractfile(miembro) as datos:
                    iguales[nombre] = datos.read() == (raiz / nombre).read_bytes()
    return iguales


def validar(obs: dict) -> list[str]:
    problemas = anterior.validar(obs, version=VERSION)
    esperados = dict.fromkeys(OBLIGATORIOS, False) | obs["archivos_alchemy"]
    for nombre, coincide in esperados.items():
        if not coincide:
            problemas.append(f"el sdist no trae {nombre} con el contenido del candidato")
    if obs["vsix"]["sha256"] != VSIX_SHA256:
        problemas.append("el SHA-256 de la VSIX no coincide con la publicada en a22")
    return problemas


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=Path.home() / "Dev/oracle-tmp/entrega-a23")
    args = parser.parse_args(argv)
    salida = args.salida.expanduser().resolve()
    registro_path = salida / "registro.json"
    if registro_path.exists() or registro_path.is_symlink():
        raise FileExistsError(f"no se sobrescribe el registro existente: {registro_path}")
    artefactos = base.construir(salida / "dist", raiz=ROOT, version=VERSION)
    with tempfile.TemporaryDirectory(prefix="entrega-a23-") as tmp:
        factory, python = base.instalar(Path(tmp) / "venv", artefactos["wheel"])
        trabajo = Path(tmp) / "trabajo"
        trabajo.mkdir()
        obs = anterior.observar(artefactos["wheel"], factory, python, trabajo)
    vsix = anterior.armar_vsix(salida / "dist")
    obs.update(vsix=vsix, archivos_alchemy=archivos_alchemy(artefactos["sdist"]))
    problemas = validar(obs)
    registro = base.registro(artefactos, obs, problemas, version=VERSION)
    registro.update(descripcion_pide=obs["descripcion_pide"], vsix=vsix)
    registro["hashes"]["vsix"] = vsix["sha256"]
    registro["archivos"]["vsix"] = vsix["archivo"]
    problemas += anterior.problemas_del_registro(registro)
    registro["ok"] = not problemas
    with registro_path.open("x", encoding="utf-8") as archivo:
        archivo.write(json.dumps(registro, ensure_ascii=False, indent=2) + "\n")
    print(f"Entrega {VERSION}: {'ok' if not problemas else 'CON PROBLEMAS'}. Registro en {registro_path}")
    for problema in problemas:
        print(f"  - {problema}")
    return 0 if not problemas else 1


if __name__ == "__main__":
    raise SystemExit(main())
