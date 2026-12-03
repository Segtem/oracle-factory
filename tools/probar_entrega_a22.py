"""Construye e instala la candidata 0.1.0a22 (sin red si hace falta y sin escribir en las fuentes); comprueba que la descripción
del wheel instala su propia versión, que `proyecto --json` y `revisores --json` responden desde la instalación y que la VSIX
0.7.0 trae su contenedor y factory.cambio.abrir; conserva los hashes de los tres artefactos."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import re
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from oracle_factory import __version__  # noqa: E402
from tools.docs_al_dia import versiones_admitidas  # noqa: E402
from tools import probar_entrega_a19 as base  # noqa: E402
from tools import probar_entrega_a20 as a20  # noqa: E402
from tools import probar_entrega_a21 as a21  # noqa: E402

VERSION = "0.1.0a22"
OBLIGATORIOS = a20.OBLIGATORIOS
ESQUEMA_PROYECTO = "oracle-factory.proyecto/1"
ESQUEMA_REVISORES = "oracle-factory.revisores/1"
VSIX_VERSION = "0.7.0"
VSIX = f"oracle-factory-{VSIX_VERSION}.vsix"
GUIAS_VSIX = ("docs/instalacion.md", "docs/tablero.md")
sha256 = base.sha256
descripcion_del_wheel = a21.descripcion_del_wheel
versiones_pedidas = a21.versiones_pedidas


def armar_vsix(destino: Path) -> dict:
    """La VSIX de la entrega con editores/vscode/empaquetar.py: su versión, su SHA-256 y si trae el aviso de modo restringido,
    `proyecto --json`, su contenedor en la barra de actividad (con el ícono adentro) y factory.cambio.abrir."""
    spec = importlib.util.spec_from_file_location("empaquetar", ROOT / "editores/vscode/empaquetar.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    ruta = modulo.empaquetar(destino / VSIX)
    with zipfile.ZipFile(ruta) as z:
        nombres = set(z.namelist())
        paquete = json.loads(z.read("extension/package.json"))
        codigo = z.read("extension/extension.js").decode("utf-8")
    return {"archivo": ruta.name, "version": paquete.get("version"), "sha256": sha256(ruta), **rasgos(paquete, codigo, nombres)}


def rasgos(paquete: dict, codigo: str, nombres: set) -> dict:
    """Lo que la entrega exige de la extensión: el aviso de modo restringido, `proyecto --json`, su contenedor con el ícono
    adentro y factory.cambio.abrir declarado y registrado."""
    contribuye = paquete.get("contributes") or {}
    confianza = (paquete.get("capabilities") or {}).get("untrustedWorkspaces") or {}
    contenedores = (contribuye.get("viewsContainers") or {}).get("activitybar") or []
    contenedor = next((c for c in contenedores if c.get("id") == "factory"), None)
    return {"restringido": confianza.get("supported") == "limited" and "workbench.trust.manage" in codigo,
            "proyecto": "'proyecto', '--json'" in codigo,
            "contenedor": bool(contenedor) and f"extension/{contenedor.get('icon')}" in nombres
                          and "factory.cambios" in [v.get("id") for v in (contribuye.get("views") or {}).get("factory", [])],
            "abrir_cambio": "'factory.cambio.abrir'" in codigo
                            and any(c.get("command") == "factory.cambio.abrir" for c in contribuye.get("commands", []))}


def problemas_de_las_guias(sha: str, textos: dict | None = None) -> list[str]:
    """Las guías que instalan la extensión nombran la VSIX de la entrega, su descarga desde la release y su SHA-256."""
    if textos is None:
        textos = {n: (ROOT / n).read_text(encoding="utf-8") for n in GUIAS_VSIX}
    publicada = next(iter(versiones_admitidas(ROOT, __version__) - {__version__}), __version__)
    url = f"releases/download/v{publicada}/{VSIX}"
    salida = []
    for nombre, texto in textos.items():
        for vieja in sorted(set(re.findall(r"oracle-factory-(\d+\.\d+\.\d+)\.vsix", texto)) - {VSIX_VERSION}):
            salida.append(f"{nombre}: nombra la VSIX {vieja}; la de la entrega es {VSIX_VERSION}")
        if url not in texto:
            salida.append(f"{nombre}: no descarga la VSIX desde {url}")
        if sha not in texto:
            salida.append(f"{nombre}: no dice el SHA-256 de la VSIX ({sha[:12]}…)")
    return salida


def _json(factory: Path, trabajo: Path, *args: str) -> tuple[int, dict]:
    r = base.correr([str(factory), *args], cwd=trabajo, env=base.entorno_limpio())
    try:
        return r.returncode, json.loads(r.stdout)
    except ValueError:
        return r.returncode, {}


def observar(wheel: Path, factory: Path, python: Path, trabajo: Path) -> dict:
    obs = a20.observar(wheel, factory, python, trabajo)
    obs["descripcion_pide"] = versiones_pedidas(descripcion_del_wheel(wheel))
    rc, proyecto = _json(factory, trabajo, "proyecto", "--json")
    obs["proyecto"] = {"rc": rc, "esquema": proyecto.get("esquema"), "version": proyecto.get("version")}
    rc, revisores = _json(factory, trabajo, "revisores", "--json")
    obs["revisores"] = {"rc": rc, "esquema": revisores.get("esquema"),
                        "en_contratos": (proyecto.get("contratos") or {}).get("revisores") == ESQUEMA_REVISORES}
    return obs


def validar(obs: dict, version: str = VERSION) -> list[str]:
    problemas = base.validar(obs, version)
    for archivo in OBLIGATORIOS:
        if archivo not in obs.get("archivos_del_wheel", []):
            problemas.append(f"el wheel no trae {archivo}")
    for otra in [v for v in obs.get("descripcion_pide", []) if v != version]:
        problemas.append(f"la descripción del wheel pide instalar oracle-factory=={otra}, y el wheel es {version}")
    if not obs.get("descripcion_pide"):
        problemas.append("la descripción del wheel no dice qué versión instalar")
    proyecto = obs.get("proyecto") or {}
    if proyecto.get("rc") != 0 or proyecto.get("esquema") != ESQUEMA_PROYECTO or proyecto.get("version") != version:
        problemas.append(f"proyecto --json no responde desde la instalación con {ESQUEMA_PROYECTO} y {version}: {proyecto}")
    revisores = obs.get("revisores") or {}
    if revisores.get("rc") != 0 or revisores.get("esquema") != ESQUEMA_REVISORES or not revisores.get("en_contratos"):
        problemas.append(f"revisores --json no responde con {ESQUEMA_REVISORES} declarado en contratos: {revisores}")
    vsix = obs.get("vsix") or {}
    if vsix.get("version") != VSIX_VERSION or not all(vsix.get(k) for k in ("restringido", "proyecto", "contenedor", "abrir_cambio")):
        problemas.append(f"la VSIX no es la {VSIX_VERSION} con su contenedor, factory.cambio.abrir y el aviso de modo restringido: {vsix}")
    elif vsix.get("sha256"):
        problemas += problemas_de_las_guias(vsix["sha256"])
    return list(dict.fromkeys(problemas))


def problemas_del_registro(reg: dict) -> list[str]:
    p = base.problemas_del_registro(reg)
    if not reg.get("descripcion_pide"):
        p.append("el registro no dice qué versión pide la descripción del wheel")
    if not (reg.get("vsix") or {}).get("sha256"):
        p.append("el registro no guarda el SHA-256 de la VSIX")
    return p


def main(argv=None, *, version: str = VERSION) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=Path.home() / "Dev/oracle-tmp/entrega-a22")
    args = parser.parse_args(argv)
    salida = args.salida.expanduser().resolve()
    registro_path = salida / "registro.json"
    if registro_path.exists() or registro_path.is_symlink():
        raise FileExistsError(f"no se sobrescribe el registro existente: {registro_path}")
    artefactos = base.construir(salida / "dist", raiz=ROOT, version=version)
    with tempfile.TemporaryDirectory(prefix="entrega-a22-") as tmp:
        factory, python = base.instalar(Path(tmp) / "venv", artefactos["wheel"])
        trabajo = Path(tmp) / "trabajo"
        trabajo.mkdir()
        obs = observar(artefactos["wheel"], factory, python, trabajo)
    obs["vsix"] = armar_vsix(salida / "dist")
    problemas = validar(obs, version=version)
    registro = base.registro(artefactos, obs, problemas, version=version)
    registro["archivos_obligatorios"] = [p for p in OBLIGATORIOS if p in obs["archivos_del_wheel"]]
    registro["descripcion_pide"] = obs["descripcion_pide"]
    registro["vsix"] = obs["vsix"]
    problemas += problemas_del_registro(registro)
    registro["problemas"] = problemas
    registro["ok"] = not problemas
    with registro_path.open("x", encoding="utf-8") as archivo:
        archivo.write(json.dumps(registro, ensure_ascii=False, indent=2) + "\n")
    print(f"Entrega {version}: {'ok' if not problemas else 'CON PROBLEMAS'}; wheel {registro['hashes']['wheel'][:12]}, "
          f"sdist {registro['hashes']['sdist'][:12]}, VSIX {obs['vsix']['sha256'][:12]}; registro en {registro_path}")
    for problema in problemas:
        print(f"  - {problema}")
    return 0 if not problemas else 1


if __name__ == "__main__":
    raise SystemExit(main())
