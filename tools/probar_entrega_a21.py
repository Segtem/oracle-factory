"""Construye e instala la candidata 0.1.0a21; comprueba que la descripción del wheel (la que muestra PyPI) instala su propia
versión —A4-04 de la cuarta auditoría— y que `proyecto --json` responde desde la instalación; conserva los hashes."""
from __future__ import annotations

import argparse
import email
import json
from pathlib import Path
import sys
import re
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import probar_entrega_a19 as base  # noqa: E402
from tools import probar_entrega_a20 as anterior  # noqa: E402
from tools import docs_al_dia  # noqa: E402

VERSION = "0.1.0a21"
OBLIGATORIOS = anterior.OBLIGATORIOS
ESQUEMA_PROYECTO = "oracle-factory.proyecto/1"
sha256 = base.sha256
VSIX_VERSION = "0.6.0"
VSIX = f"oracle-factory-{VSIX_VERSION}.vsix"
VSIX_URL = f"releases/download/v{VERSION}/{VSIX}"
GUIAS_VSIX = ("docs/instalacion.md", "docs/tablero.md")


def armar_vsix(destino: Path) -> dict:
    """La VSIX de la entrega, con editores/vscode/empaquetar.py: su versión, su SHA-256 y si trae el aviso de modo restringido y
    la consulta `proyecto --json`."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("empaquetar", ROOT / "editores/vscode/empaquetar.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    ruta = modulo.empaquetar(destino / VSIX)
    with zipfile.ZipFile(ruta) as z:
        paquete = json.loads(z.read("extension/package.json"))
        codigo = z.read("extension/extension.js").decode("utf-8")
    confianza = (paquete.get("capabilities") or {}).get("untrustedWorkspaces") or {}
    return {"archivo": ruta.name, "version": paquete.get("version"), "sha256": sha256(ruta),
            "restringido": confianza.get("supported") == "limited" and "workbench.trust.manage" in codigo,
            "proyecto": "'proyecto', '--json'" in codigo}


def problemas_de_las_guias(sha: str, textos: dict | None = None) -> list[str]:
    """Las guías que instalan la extensión nombran la VSIX de la entrega, su descarga desde la release y su SHA-256."""
    if textos is None:
        textos = {n: (ROOT / n).read_text(encoding="utf-8") for n in GUIAS_VSIX}
    salida = []
    for nombre, texto in textos.items():
        for vieja in sorted(set(re.findall(r"oracle-factory-(\d+\.\d+\.\d+)\.vsix", texto)) - {VSIX_VERSION}):
            salida.append(f"{nombre}: nombra la VSIX {vieja}; la de la entrega es {VSIX_VERSION}")
        if VSIX_URL not in texto:
            salida.append(f"{nombre}: no descarga la VSIX desde {VSIX_URL}")
        if sha not in texto:
            salida.append(f"{nombre}: no dice el SHA-256 de la VSIX ({sha[:12]}…)")
    return salida


def descripcion_del_wheel(wheel: Path) -> str:
    """El cuerpo de METADATA del wheel: la descripción larga que PyPI muestra para esa versión."""
    with zipfile.ZipFile(wheel) as z:
        [nombre] = [n for n in z.namelist() if n.endswith(".dist-info/METADATA")]
        return email.message_from_bytes(z.read(nombre)).get_payload() or ""


def versiones_pedidas(texto: str) -> list[str]:
    """Las versiones de Factory que piden instalar los comandos de la descripción (el historial de versiones no cuenta), con
    el mismo criterio que docs_al_dia aplica al README."""
    return sorted({m[1] for m in docs_al_dia.INSTALA_FACTORY.finditer(docs_al_dia.sin_notas_de_version(texto, "README.md"))})


def observar(wheel: Path, factory: Path, python: Path, trabajo: Path) -> dict:
    obs = anterior.observar(wheel, factory, python, trabajo)
    obs["descripcion_pide"] = versiones_pedidas(descripcion_del_wheel(wheel))
    r = base.correr([str(factory), "proyecto", "--json"], cwd=trabajo, env=base.entorno_limpio())
    try:
        datos = json.loads(r.stdout)
    except ValueError:
        datos = {}
    obs["proyecto"] = {"rc": r.returncode, "esquema": datos.get("esquema"), "version": datos.get("version")}
    return obs


def validar(obs: dict) -> list[str]:
    problemas = base.validar(obs, VERSION)
    for archivo in OBLIGATORIOS:
        if archivo not in obs.get("archivos_del_wheel", []):
            problemas.append(f"el wheel no trae {archivo}")
    firma = obs.get("firma_importada") or {}
    if firma.get("rc") != 0 or not firma.get("en_el_entorno"):
        problemas.append("oracle_factory.firmas no se importa desde el entorno nuevo")
    for otra in [v for v in obs.get("descripcion_pide", []) if v != VERSION]:
        problemas.append(f"la descripción del wheel pide instalar oracle-factory=={otra}, y el wheel es {VERSION}")
    if not obs.get("descripcion_pide"):
        problemas.append("la descripción del wheel no dice qué versión instalar")
    vsix = obs.get("vsix") or {}
    if vsix.get("version") != VSIX_VERSION or not vsix.get("restringido") or not vsix.get("proyecto"):
        problemas.append(f"la VSIX no es la {VSIX_VERSION} con el aviso de modo restringido y proyecto --json: {vsix}")
    elif vsix.get("sha256"):
        problemas += problemas_de_las_guias(vsix["sha256"])
    proyecto = obs.get("proyecto") or {}
    if proyecto.get("rc") != 0 or proyecto.get("esquema") != ESQUEMA_PROYECTO or proyecto.get("version") != VERSION:
        problemas.append(f"proyecto --json no responde desde la instalación con {ESQUEMA_PROYECTO} y {VERSION}: {proyecto}")
    return list(dict.fromkeys(problemas))


def problemas_del_registro(reg: dict) -> list[str]:
    p = base.problemas_del_registro(reg)
    if not reg.get("descripcion_pide"):
        p.append("el registro no dice qué versión pide la descripción del wheel")
    return p


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=ROOT / ".factory/local/entrega-a21")
    args = parser.parse_args(argv)
    salida = args.salida.expanduser().resolve()
    registro_path = salida / "registro.json"
    if registro_path.exists() or registro_path.is_symlink():
        raise FileExistsError(f"no se sobrescribe el registro existente: {registro_path}")
    artefactos = base.construir(salida / "dist", raiz=ROOT, version=VERSION)
    with tempfile.TemporaryDirectory(prefix="entrega-a21-") as tmp:
        factory, python = base.instalar(Path(tmp) / "venv", artefactos["wheel"])
        trabajo = Path(tmp) / "trabajo"
        trabajo.mkdir()
        obs = observar(artefactos["wheel"], factory, python, trabajo)
    obs["vsix"] = armar_vsix(salida / "dist")
    problemas = validar(obs)
    registro = base.registro(artefactos, obs, problemas, version=VERSION)
    registro["archivos_obligatorios"] = [p for p in OBLIGATORIOS if p in obs["archivos_del_wheel"]]
    registro["descripcion_pide"] = obs["descripcion_pide"]
    registro["vsix"] = obs["vsix"]
    problemas += problemas_del_registro(registro)
    registro["problemas"] = problemas
    registro["ok"] = not problemas
    with registro_path.open("x", encoding="utf-8") as archivo:
        archivo.write(json.dumps(registro, ensure_ascii=False, indent=2) + "\n")
    print(f"Entrega {VERSION}: {'ok' if not problemas else 'CON PROBLEMAS'}; wheel {registro['hashes']['wheel'][:12]}, "
          f"sdist {registro['hashes']['sdist'][:12]}; registro en {registro_path}")
    for problema in problemas:
        print(f"  - {problema}")
    return 0 if not problemas else 1


if __name__ == "__main__":
    raise SystemExit(main())
