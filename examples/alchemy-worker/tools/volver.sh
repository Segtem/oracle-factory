#!/bin/sh
# volver: despliega otra vez el commit que corría antes de esta corrida (lo guardó `desplegar`), desde una copia de ese commit y
# con el mismo estado de Alchemy, para que actualice el mismo Worker en vez de crear otro.
set -eu
cd "$(dirname "$0")/.."
STAGE="${ALCHEMY_STAGE:-piloto}"
export CI=1  # credenciales sólo de variables de entorno (las que pasa Factory), sin perfiles
export ALCHEMY_TELEMETRY_DISABLED="${ALCHEMY_TELEMETRY_DISABLED:-1}"
if [ ! -s .alchemy-version-previa ]; then echo "no hay versión anterior guardada: nada a qué volver" >&2; exit 1; fi
previa=$(cat .alchemy-version-previa)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git archive "$previa" | tar -x -C "$tmp"
if [ -d .alchemy ]; then cp -r .alchemy "$tmp/"; fi
(cd "$tmp" && npm ci --silent && FACTORY_COMMIT="$previa" npx --no-install alchemy deploy --stage "$STAGE" --yes --no-input)
rm -rf .alchemy && cp -r "$tmp/.alchemy" .alchemy
