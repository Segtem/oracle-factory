#!/bin/sh
# version: el commit que corre el Worker desplegado (lo que responde /version en la URL que guardó `desplegar`).
set -eu
cd "$(dirname "$0")/.."
if [ ! -s .alchemy-url ]; then echo "no hay URL guardada: el Worker todavía no se desplegó con tools/desplegar.sh" >&2; exit 1; fi
curl -fsS "$(cat .alchemy-url)/version"
