// Un Worker mínimo de Cloudflare declarado con Alchemy, para desplegarlo como un destino de Oracle Factory.
import * as Alchemy from "alchemy";
import * as Cloudflare from "@alchemy.run/cloudflare";
import * as Effect from "effect/Effect";

// El commit que despliega Factory (FACTORY_COMMIT) viaja al Worker como texto plano: /version lo devuelve, y así el comando
// `version` del destino puede decir qué commit corre.
export const Worker = Cloudflare.Worker("Worker", {
  main: "./src/worker.ts",
  env: { COMMIT: process.env.FACTORY_COMMIT ?? "sin-commit" },
});

export type WorkerEnv = Cloudflare.InferEnv<typeof Worker>;

// Estado local (en .alchemy/, fuera de Git): alcanza para el piloto de una persona. Para un equipo, un estado compartido.
export default Alchemy.Stack(
  "FactoryPiloto",
  { providers: Cloudflare.providers(), state: Alchemy.localState() },
  Effect.gen(function* () {
    const worker = yield* Worker;
    return { url: worker.url };
  }),
);
