#!/bin/sh
# probar: el Worker responde y corre el commit del plan (FACTORY_COMMIT).
set -eu
cd "$(dirname "$0")/.."
url=$(cat .alchemy-url)
curl -fsS "$url/" >/dev/null
corre=$(curl -fsS "$url/version")
if [ "$corre" != "${FACTORY_COMMIT:-}" ]; then echo "el Worker corre $corre y el plan es ${FACTORY_COMMIT:-?}" >&2; exit 1; fi
