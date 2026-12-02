#!/bin/sh
# desplegar: guarda la versión que corría (para `volver`), despliega con Alchemy sin su propia aprobación (la aprobación es la de
# quien autoriza en Factory) y guarda la URL del Worker para `version` y `probar`.
set -eu
cd "$(dirname "$0")/.."
STAGE="${ALCHEMY_STAGE:-piloto}"
export CI=1  # credenciales sólo de variables de entorno (las que pasa Factory), sin perfiles
export ALCHEMY_TELEMETRY_DISABLED="${ALCHEMY_TELEMETRY_DISABLED:-1}"  # telemetría apagada salvo que se pida
previa=$(sh tools/version.sh 2>/dev/null || true)
if [ -n "$previa" ]; then printf '%s\n' "$previa" > .alchemy-version-previa; fi
npx --no-install alchemy deploy --stage "$STAGE" --yes --no-input | tee .alchemy-deploy.log
url=$(grep -Eo 'https://[A-Za-z0-9.-]+\.workers\.dev' .alchemy-deploy.log | tail -1 || true)
if [ -z "$url" ]; then echo "no encontré la URL del Worker en la salida de alchemy deploy" >&2; exit 1; fi
printf '%s\n' "$url" > .alchemy-url
