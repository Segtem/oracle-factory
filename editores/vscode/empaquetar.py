#!/usr/bin/env python3
"""Arma el `.vsix` de la extensión de VS Code desde esta carpeta.

    python editores/vscode/empaquetar.py [--salida <ruta.vsix>]

Sin `npm`, sin `vsce`, sin dependencias: un `.vsix` es un ZIP con dos archivos de
metadatos y la extensión adentro. Copiado de `editores/vscode/empaquetar.py` de Oracle.
"""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
FECHA = (2026, 1, 1, 0, 0, 0)
ARCHIVOS = ("package.json", "extension.js", "modelo.js", "tablero.js", "liveshare.js", "factory.svg")

MANIFIESTO = """<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
  <Metadata>
    <Identity Language="en-US" Id="{nombre}" Version="{version}" Publisher="{editor}"/>
    <DisplayName>{titulo}</DisplayName>
    <Description xml:space="preserve">{descripcion}</Description>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
  <Dependencies/>
  <Assets>
    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>
  </Assets>
</PackageManifest>
"""

TIPOS = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="json" ContentType="application/json"/>
  <Default Extension="js" ContentType="application/javascript"/>
  <Default Extension="vsixmanifest" ContentType="text/xml"/>
</Types>
"""


def _sin_xml(texto: str) -> str:
    """Escapa lo que rompería el manifiesto. Un `&` suelto lo deja ilegible y sin aviso."""
    return (texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                 .replace('"', "&quot;"))


def empaquetar(salida: Path | None = None) -> Path:
    datos = json.loads((AQUI / "package.json").read_text(encoding="utf-8"))
    faltan = [a for a in ARCHIVOS if not (AQUI / a).is_file()]
    if faltan:
        raise SystemExit(f"faltan archivos de la extensión: {', '.join(faltan)}")

    destino = salida or AQUI / f"{datos['name']}-{datos['version']}.vsix"
    manifiesto = MANIFIESTO.format(
        nombre=_sin_xml(datos["name"]), version=_sin_xml(datos["version"]),
        editor=_sin_xml(datos["publisher"]), titulo=_sin_xml(datos["displayName"]),
        descripcion=_sin_xml(datos["description"]))

    # Reproducible: la misma extensión da los mismos bytes (fecha, permisos y sin compresión), así la guía puede publicar su SHA-256.
    def entrada(nombre: str, datos: bytes) -> None:
        info = zipfile.ZipInfo(nombre, date_time=FECHA)
        info.compress_type, info.external_attr = zipfile.ZIP_STORED, 0o644 << 16  # sin comprimir: deflate depende del zlib
        z.writestr(info, datos)

    with zipfile.ZipFile(destino, "w") as z:
        entrada("extension.vsixmanifest", manifiesto.encode("utf-8"))
        entrada("[Content_Types].xml", TIPOS.encode("utf-8"))
        for archivo in ARCHIVOS:
            entrada(f"extension/{archivo}", (AQUI / archivo).read_bytes())
    return destino


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=None)
    ruta = empaquetar(parser.parse_args().salida)
    print(f"{ruta}  ({ruta.stat().st_size} bytes)")
    print(f"instalalo con:  code --install-extension {ruta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
