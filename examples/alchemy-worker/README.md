# Un destino con Alchemy: un Worker de Cloudflare

Un ejemplo para desplegar con Factory algo que declara su infraestructura con [Alchemy](https://alchemy.run) (Apache-2.0,
`2.0.0-beta.87`, fijada exacta en `package.json`). Factory no sabe de Cloudflare ni de Alchemy: el destino es un nombre con
comandos (`destinos.json`), y Factory los corre sólo cuando una persona autoriza el plan.

- `alchemy.run.ts` declara un Worker y le pasa el commit que despliega Factory (`FACTORY_COMMIT`) como texto plano;
  `src/worker.ts` lo devuelve en `/version`. El estado de Alchemy queda en `.alchemy/`, fuera de Git.
- `tools/desplegar.sh` corre `alchemy deploy --stage piloto --yes --no-input` (la aprobación es la de quien autoriza en Factory, no
  la de Alchemy) y guarda la URL del Worker; `tools/version.sh` y `tools/probar.sh` la consultan; `tools/volver.sh` vuelve a
  desplegar el commit que corría antes.
- Las credenciales llegan sólo por el entorno (`CI=1`): `CLOUDFLARE_API_TOKEN` y `CLOUDFLARE_ACCOUNT_ID`. Factory comprueba que
  estén y tapa su valor en lo que registra.
- La telemetría de Alchemy queda apagada (`ALCHEMY_TELEMETRY_DISABLED=1`); para prenderla, exportá `ALCHEMY_TELEMETRY_DISABLED=0`.

## Probarlo

En una carpeta nueva, con Node 24 y una cuenta de Cloudflare:

```bash
cp -r examples/alchemy-worker ~/piloto-alchemy && cd ~/piloto-alchemy
git init -q && git add -A && git commit -qm "Worker con Alchemy"
oracle-factory init
mkdir -p .factory && cp destinos.json .factory/destinos.json && git add -A && git commit -qm "destinos"
export CLOUDFLARE_API_TOKEN=…  CLOUDFLARE_ACCOUNT_ID=…
oracle-factory desplegar               # el plan, sin ejecutar nada
oracle-factory desplegar --autorizar   # una persona, desde su terminal
```

Para borrar el Worker: `ALCHEMY_TELEMETRY_DISABLED=1 CI=1 npx alchemy destroy --stage piloto --yes`.
