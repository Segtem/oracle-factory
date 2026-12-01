# Trabajar con agentes

Factory no es un agente ni lo reemplaza: Claude Code, Codex o cualquier otro hacen el trabajo, y Factory lleva el
registro de qué se acordó, quién decidió y qué evidencia lo respalda. Lo que un agente necesita es saber el flujo, poder
consultar el proyecto y que quede claro qué es suyo y qué es de una persona.

## `--agente`: quién hizo qué

Un agente corre cada comando de Factory con `--agente NOMBRE` (`claude-code`, `codex`…), y queda registrado como agente.
Según el modo de trabajo del cambio ([modos](modos.md)), en cada una de las cuatro decisiones (spec, medidas, revisión,
cierre) un agente decide, propone (cuenta cuando una persona la confirma) o no puede. Hay cosas que son de una persona en
cualquier modo: confirmar medidas, revisar paso a paso, abandonar, bajar la intervención, soltar un cambio, elegir en
`decidir-union` y marcar revisada una nota. Con `--agente` se niegan aunque el agente corra en una terminal.

Sin `"firmas": "exigir"`, Factory considera persona a un comando que corre en una terminal sin `--agente` y usa el nombre de Git.
Con firmas activadas, las decisiones humanas cubiertas se firman con una llave SSH autorizada y se verifican al leerlas
([alcance de las firmas](firmas.md)). El modo de trabajo sigue siendo un protocolo entre quienes trabajan, no un control de acceso.

## La guía de `AGENTS.md`

```bash
oracle-factory agentes
```

escribe (o actualiza) en el `AGENTS.md` del proyecto un bloque marcado con la guía para agentes, armada desde la propia
CLI: quién decide qué en cada modo, con el modo del proyecto marcado, los comandos de una persona y los de un agente, y
cómo consultar el proyecto. No toca lo que el proyecto escribió fuera del bloque, y agrega `@AGENTS.md` al `CLAUDE.md`
para que Claude Code la lea (Codex lee `AGENTS.md`). `init` la escribe al empezar. `oracle-factory agentes --verificar`
falla si quedó vieja (por ejemplo, después de cambiar el modo por defecto) o si las marcas del bloque están rotas; en ese
caso no escribe nada.

Una prueba de Factory comprueba que la guía dice lo que hace la CLI: corre cada decisión en cada modo como agente y cada
comando de persona, y compara con la tabla.

## Consultar el proyecto por MCP

```bash
claude mcp add factory -- oracle-factory --proyecto /ruta/al/proyecto mcp
codex mcp add factory -- oracle-factory --proyecto /ruta/al/proyecto mcp
```

`oracle-factory mcp` sirve el proyecto por MCP (stdio): no cambia nada versionado, pero `preguntar` escribe su caché local y puede llamar al modelo configurado. Sus herramientas son las consultas de la CLI y
devuelven lo mismo: `preguntar` (respuestas y fuentes, con sus límites), `estado`, `buscar`, `por_que`, `resumen`, `log` y
`listar`. Ninguna cambia el proyecto; un argumento mal formado o un error vuelve como error de la herramienta y el
servidor sigue atendiendo.

## Una interfaz encima de Factory

Factory es la CLI: el tablero de VS Code, Factory Code y el plugin de Orca la corren y leen su JSON. Para saber si una carpeta es de
Factory, una interfaz pregunta `oracle-factory proyecto --json` en vez de buscar `.factory/` u `.oracle-factory-almacen`: dice
`factory` (si hay registros), `producto`, `registros` (la carpeta con `.factory/`: el producto o su almacén), `almacen`, `problema`
(por qué no, si hay un indicio), `cambio` y `cambio_por` (el cambio del checkout: por el trailer `Cambio:` de la rama propia o, sin
commits todavía, por la rama `tarea/<sufijo>`; `null` en la rama principal), `version` de la CLI que contesta y `contratos` (el `esquema` de `proyecto`, `tablero` y `resumen`).
Sólo lee, también con `--agente`. Así un proyecto hecho desde una interfaz se ve igual desde otra.

## Revisores independientes

Una revisión la puede hacer otra persona u otro agente, de otra familia de modelo que el que escribió el código. Cada
proyecto declara sus revisores en `.factory/config.json` (el comando, el proveedor, el modelo y un tope de minutos) y
`oracle-factory pedir-revision ID --a codex` prepara un clon aparte del candidato y su paquete de Oracle Clue, arma el
pedido, lanza al revisor, valida su informe con Clue y lo guarda en el candidato. Se pueden lanzar varios a la vez. El
revisor no decide: lo que trae se decide en `revisar`. Ver [revisión guiada](revision-guiada.md).

Un revisor puede declarar además su `esfuerzo` (una palabra en minúsculas, por ejemplo `low`, `medium`, `high` o `xhigh`),
que le llega por el marcador `{esfuerzo}` de su comando, por ejemplo `"comando": ["env", "CODEX_EFFORT={esfuerzo}",
"ask-codex", "{pedido}", "{carpeta}"]`. `oracle-factory revisores --json` lista los revisores con su proveedor, modelo,
esfuerzo, tope y rol, sin el comando, para otra interfaz (esquema `oracle-factory.revisores/1`, declarado en los
`contratos` de `proyecto --json`).

## Con un modelo local

Factory no necesita un agente comercial: cualquier agente que corra comandos puede trabajar con Factory siguiendo la guía
de `AGENTS.md`. Los embeddings de `preguntar` ya corren en la máquina con Ollama ([conocimiento](conocimiento.md)).

Un modelo local también puede ser un revisor independiente. Hace falta un wrapper con la interfaz de `ask-codex` (la tarea,
la carpeta de trabajo y un archivo de salida) que lance al agente con el modelo, y declararlo como cualquier revisor; por
ejemplo, Bonsai 2.5 27B (familia Qwen) servido por llama.cpp en la misma máquina:

```json
"revisores": {
  "bonsai": {"comando": ["ask-bonsai", "{pedido}", "{carpeta}", "{carpeta}/bonsai.md"],
             "proveedor": "prismml", "modelo": "bonsai-2.5-27b", "tope_minutos": 90}
}
```

Tres cuidados. Que sea de otra familia de modelo que la del agente que escribió el código, como cualquier revisor. Que se
pida un pedido por vez al mismo servidor local: si dos pedidos comparten el servidor y el wrapper lo apaga al terminar, el
primero que termina corta al otro. Lo que importa es el servidor, no la familia del modelo: un revisor que corre en otro
servidor (codex, agy) se puede lanzar a la vez. La memoria de la GPU también es una sola: el contexto que se le da al modelo
tiene que entrar en ella junto con el modelo. Y que un agente local sin sandbox corre con los permisos de quien lo lanza: Factory le da un
checkout aparte del candidato, pero eso no lo encierra.

## El camino ligero

No todo cambio necesita el mismo recorrido de revisión. `oracle-factory estado ID` dice, en la línea «Camino de revisión» y en la clave `camino` de su JSON, si el candidato califica para el **camino ligero**: agrega 150 líneas de producto o menos (sin contar las pruebas) y no toca las reglas de decisión (`cli.py`, `modos.py`, `flujo_revision.py`, `flujo_medidas.py`, `revision.py`, `preparacion.py`, `puerta.py`, `unir.py`, `alarmas.py`, `acciones.py` y `ganchos.py`, dentro de `oracle_factory/`; `alarmas.py` porque ahí vive el propio clasificador, y los dos últimos porque llevan decisiones que salieron de `cli.py`). Si no califica, dice por qué. Con el camino ligero alcanza **un revisor y una ronda**: si no trae hallazgos medios ni altos, se pasa a preparar la revisión; si trae, el cambio sigue el camino completo.

Es una orientación, no un gate: no cambia los pasos pendientes, el próximo paso ni quién decide. La aprobación de la spec, la confirmación de las medidas, la revisión humana y el cierre siguen siendo los de siempre, y un candidato que no califica puede cerrarse igual. Si Git no puede decirlo, o no hay candidato, `camino` queda en `null` y no se afirma nada. Los umbrales salen de 20 cambios cerrados y son una referencia, no una ley.

**Límites conocidos.** Las líneas son las agregadas en archivos de producto: un archivo binario no suma líneas, lo que se borra no se resta, y un renombre puro (por ejemplo de un archivo de pruebas a un módulo de producto) o una copia sin modificar su origen aportan pocas o ninguna línea. Un cambio de ese tipo puede salir «ligero» aunque convenga una revisión más completa: la orientación no reemplaza el criterio de quien revisa, y ante la duda se pide la ronda completa.

## La skill del flujo

`AGENTS.md` dice quién decide qué y qué comandos hay; la **skill** cuenta cómo se trabaja un cambio de punta a punta y cuándo parar. `oracle-factory skill` la muestra, y `oracle-factory skill --instalar` la escribe en `.claude/skills/oracle-factory/SKILL.md` **del proyecto** (el mismo texto sirve a Claude Code, Codex y agy, que lo leen como texto). No pisa un archivo distinto salvo con `--forzar`, no sigue enlaces simbólicos y nunca escribe en la carpeta personal ni en la configuración de ninguna herramienta.

Es texto escrito a mano, no generado, y una prueba lo contrasta con el código: cada comando que nombra existe, los umbrales que cita (4 rondas, 450 y 150 líneas) son los de `alarmas.py` y los documentos que enlaza existen. Si cambiás un umbral o renombrás un comando, esa prueba te dice qué línea de la skill actualizar.

