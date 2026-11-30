'use strict';
// Pegamento con VS Code: corre la CLI (sin shell) y le pasa el JSON a modelo.js. No decide nada: el próximo
// paso se escribe en la terminal sin Enter y la decisión se toma en el menú de siempre.
const vscode = require('vscode');
const {execFile} = require('child_process');
const fs = require('fs');
const path = require('path');
const modelo = require('./modelo');
const tablero = require('./tablero');
const crypto = require('crypto');
const {Sesion} = require('./liveshare');

function carpeta() {
    // ponytail: la primera carpeta del espacio de trabajo; multi-raíz cuando haga falta.
    const f = vscode.workspace.workspaceFolders;
    return f && f.length ? f[0].uri.fsPath : null;
}

function cli(raiz) {
    const elegido = vscode.workspace.getConfiguration('factory').get('comando');
    if (elegido) return elegido;
    const local = path.join(raiz, '.venv', 'bin', 'oracle-factory');
    return fs.existsSync(local) ? local : 'oracle-factory';
}

function correr(raiz, args) {
    return new Promise((ok, mal) => execFile(cli(raiz), args, {cwd: raiz, maxBuffer: 32 << 20}, (error, stdout, stderr) => {
        if (error) return mal(new Error((stderr || '').trim() || error.message));
        try { ok(JSON.parse(stdout)); } catch (e) { mal(new Error(`la CLI no devolvió JSON: ${e.message}`)); }
    }));
}

// Sin confianza (modo restringido) Factory no corre nada: ni la CLI ni otro proceso. Sólo mira si la carpeta tiene un indicio de
// Factory, para decir por qué no se ve y ofrecer confiar en ella.
const RESTRINGIDO = 'Este proyecto usa Factory: confiá en la carpeta para verlo (Factory corre su CLI)';
const CONFIAR = 'workbench.trust.manage';
function confiable() { return vscode.workspace.isTrusted !== false; }
// Una entrada cuenta aunque sea un enlace roto (como en proyecto --json): sigue diciendo que el proyecto usa Factory.
function existe(ruta) { try { fs.lstatSync(ruta); return true; } catch (e) { return false; } }
function indicio(raiz) { return Boolean(raiz) && ['.factory', '.oracle-factory-almacen'].some(m => existe(path.join(raiz, m))); }

// El contrato del tablero que lee tablero.js.
const TABLERO_ESQUEMA = 'oracle-factory.tablero/1';

function texto(raiz, args) {
    return new Promise(ok => execFile(cli(raiz), args, {cwd: raiz}, (error, stdout) => ok(error ? null : stdout.trim())));
}

// Dónde están los registros de la carpeta: lo dice el núcleo (`oracle-factory proyecto --json`), no se adivina buscando archivos.
// null si no es un proyecto de Factory; falla, nombrando la versión, con una CLI que no sabe decirlo o que habla otro tablero.
// Se pregunta una vez por carpeta.
const conexiones = new Map();
async function preguntarProyecto(raiz) {
    let p;
    try {
        p = await correr(raiz, ['proyecto', '--json']);
    } catch (e) {
        // En una carpeta sin indicios de Factory, una CLI que no está, es vieja o se rompe no es un problema de Factory.
        if (!indicio(raiz)) return null;
        if (!e.message.includes("'proyecto'")) throw e;
        throw new Error(`la CLI de Factory (${await texto(raiz, ['--version']) || cli(raiz)}) no sabe decir el proyecto ` +
                        '(oracle-factory proyecto --json): actualizala');
    }
    if (!p.factory) return null;
    const suyo = (p.contratos || {}).tablero;
    if (suyo !== TABLERO_ESQUEMA)
        throw new Error(`la CLI de Factory (${p.version}) habla el tablero ${suyo || 'sin esquema'} y esta extensión lee ` +
                        `${TABLERO_ESQUEMA}: actualizá la que esté atrás`);
    return p.registros;
}
function registros(raiz) {
    if (!raiz || !confiable()) return Promise.resolve(null);
    if (!conexiones.has(raiz)) conexiones.set(raiz, preguntarProyecto(raiz));
    return conexiones.get(raiz);
}

function tipo(raiz) {
    return ruta => {
        try {
            const s = fs.statSync(path.resolve(raiz, ruta));
            return s.isFile() ? 'archivo' : s.isDirectory() ? 'carpeta' : null;
        } catch (e) { return null; }
    };
}

function aviso(etiqueta, icono, tooltip) {
    return [{etiqueta, icono, tooltip}];
}

class Vista {
    constructor() {
        this._cambio = new vscode.EventEmitter();
        this.onDidChangeTreeData = this._cambio.event;
    }

    refrescar() { this._cambio.fire(); }

    async getChildren(nodo) {
        if (nodo && nodo.hijos) return nodo.hijos;
        const raiz = carpeta();
        if (!confiable())
            return indicio(raiz) ? [{etiqueta: RESTRINGIDO, icono: 'shield', confiar: true}]
                                 : aviso('Esta carpeta no es un proyecto de Factory (no tiene .factory/)', 'info');
        try {
            if (!await registros(raiz))
                return aviso('Esta carpeta no es un proyecto de Factory (no tiene .factory/)', 'info');
            if (!nodo) return modelo.raiz(await correr(raiz, ['resumen', '--json']));
            const [estado, donde] = await Promise.all([correr(raiz, ['estado', nodo.cambio, '--json']),
                                                       correr(raiz, ['donde', nodo.cambio, '--json'])]);
            return modelo.hijosCambio(estado, donde, cli(raiz), tipo(raiz));
        } catch (e) {
            // La última línea: la de un error de la CLI, o la de su traceback.
            return aviso(`Factory falló: ${e.message.trim().split('\n').pop()}`, 'error', e.message);
        }
    }

    getTreeItem(nodo) {
        const C = vscode.TreeItemCollapsibleState;
        const item = new vscode.TreeItem(nodo.etiqueta, (nodo.hijos && nodo.hijos.length) || nodo.cambio ? C.Collapsed : C.None);
        item.description = nodo.descripcion;
        item.tooltip = nodo.tooltip;
        if (nodo.icono) item.iconPath = new vscode.ThemeIcon(nodo.icono);
        if (nodo.comando) item.contextValue = 'paso';
        else if (nodo.cambio) {
            item.contextValue = 'cambio';  // «Abrir el cambio» en su menú contextual
            item.cambio = nodo.cambio;  // el menú pasa el elemento; si pasara el TreeItem, también lleva el ID
        }
        if (nodo.abrir) item.command = {command: 'vscode.open', title: 'Abrir',
                                        arguments: [vscode.Uri.file(path.resolve(carpeta(), nodo.abrir))]};
        else if (nodo.mostrar) item.command = {command: 'revealInExplorer', title: 'Mostrar en el explorador',
                                               arguments: [vscode.Uri.file(path.resolve(carpeta(), nodo.mostrar))]};
        else if (nodo.confiar) item.command = {command: CONFIAR, title: 'Administrar la confianza de la carpeta'};
        return item;
    }
}

// La terminal «Factory» recién creada todavía está arrancando su shell: si se escribe el comando enseguida, la activación
// del entorno lo pisa con un ^C. Se espera a que avise que está lista (integración de shell) o a que pase el plazo.
const ESPERA_POR_DEFECTO_MS = 3000;
let cola = Promise.resolve();  // los pedidos se escriben de a uno y en orden: el segundo ya encuentra la terminal lista

function esperarTerminal(terminal) {
    const pedido = vscode.workspace.getConfiguration('factory').get('esperaTerminalMs');
    const ms = typeof pedido === 'number' && Number.isFinite(pedido) && pedido >= 0 ? pedido : ESPERA_POR_DEFECTO_MS;
    if (ms === 0) return Promise.resolve('plazo');
    if (terminal.exitStatus !== undefined) return Promise.resolve('cerrada');  // ya cerrada: ningún evento va a avisar
    return new Promise(listo => {
        const suscripciones = [];
        const terminar = motivo => {
            clearTimeout(reloj);
            suscripciones.forEach(s => s.dispose());
            listo(motivo);
        };
        const reloj = setTimeout(() => terminar('plazo'), ms);
        if (typeof vscode.window.onDidChangeTerminalShellIntegration === 'function')
            suscripciones.push(vscode.window.onDidChangeTerminalShellIntegration(e => { if (e.terminal === terminal) terminar('lista'); }));
        if (typeof vscode.window.onDidCloseTerminal === 'function')
            suscripciones.push(vscode.window.onDidCloseTerminal(t => { if (t === terminal) terminar('cerrada'); }));
    });
}

async function escribirEnTerminal(comando) {
    // Si la terminal se cierra mientras arranca, se abre otra una vez; si también se cierra, el pedido falla en voz alta.
    for (let intento = 0; intento < 2; intento++) {
        let terminal = vscode.window.terminals.find(t => t.name === 'Factory' && t.exitStatus === undefined);
        let motivo = 'ya existía', espera = 0;
        if (!terminal) {
            terminal = vscode.window.createTerminal({name: 'Factory', cwd: carpeta()});
            terminal.show();
            if (terminal.shellIntegration) motivo = 'integración ya informada';
            else {
                const inicio = Date.now();
                motivo = await esperarTerminal(terminal);
                espera = Date.now() - inicio;
            }
        }
        if (motivo === 'cerrada' || terminal.exitStatus !== undefined) {  // un cierre puede dejar exitStatus sin definir
            anotar(`Terminal Factory: se cerró mientras arrancaba (esperó ${espera} ms); no escribí el comando`);
            continue;
        }
        terminal.show();
        terminal.sendText(comando, false);  // sin Enter: la persona lo lee y lo ejecuta
        anotar(`Terminal Factory: comando escrito (${motivo}; esperó ${espera} ms)`);  // sin el texto del comando
        return;
    }
    throw new Error('la terminal Factory se cerró dos veces seguidas; no escribí el comando');
}

function escribirPaso(nodo) {
    if (!nodo || !nodo.comando || !confiable()) return Promise.resolve();
    const hecho = cola.then(() => escribirEnTerminal(nodo.comando));
    cola = hecho.catch(() => {});  // un pedido que falla lo ve quien lo hizo, pero no traba los siguientes
    return hecho;
}

// El tablero de comando: un panel que se arma con `oracle-factory tablero --json` y se rehace cuando cambia un registro.
// En una sesión de Live Share, un invitado lo pide a quien comparte (ver liveshare.js).
let panel = null;
let sesion = null;
let salida = null;  // Output → Oracle Factory: lo que dice Live Share, para diagnosticar

function anotar(texto) {
    if (salida) salida.appendLine(`${new Date().toISOString()} ${texto}`);
}

// «Consultar ahora»: lo que respondió la consulta de versiones, de ESTE proyecto, hasta que se escriba un registro de despliegue o se cierre el
// panel. `generacion` sube cada vez que se invalida o empieza una consulta: una que empezó antes no deja su respuesta.
let destinosConsultados = null;  // {raiz, datos}
let generacion = 0;

function olvidarConsulta() { generacion++; destinosConsultados = null; }

// Corre el comando de versión de cada destino (sólo si la persona lo pidió) y repinta con lo que respondieron. Lo hace después de guardar la
// respuesta, así la pintura que sigue es la más nueva y la ve.
async function consultarLosDestinos() {
    const raiz = carpeta();
    const desde = ++generacion;  // una consulta más nueva (o una invalidación) deja vieja a ésta: sólo la última guarda su respuesta
    const dir = await registros(raiz).catch(() => null);  // antes de esperar se toma el número: la espera no puede adelantar a una consulta vieja
    if (!dir || !fs.existsSync(path.join(dir, '.factory', 'destinos.json'))) return;
    try {
        const datos = await correr(raiz, ['destinos', '--json']);
        if (desde === generacion) destinosConsultados = {raiz, datos};
    } catch (e) {
        anotar(`Destinos: la consulta falló (${e.message.trim().split('\n').pop()})`);
        vscode.window.showErrorMessage(`Factory: no pude consultar los destinos: ${e.message.trim().split('\n').pop()}`);
    }
    await pintarTablero();
}

// Los destinos del proyecto, sin correr nada de ellos: lo registrado (o la última consulta de este proyecto).
// {destinos} o {destinos: null, destinos_error}.
async function destinosLocales(raiz) {
    const dir = await registros(raiz);
    if (!dir || !fs.existsSync(path.join(dir, '.factory', 'destinos.json'))) return {destinos: null, destinos_error: null};
    try {
        const consultados = destinosConsultados && destinosConsultados.raiz === raiz ? destinosConsultados.datos : null;
        return {destinos: consultados || await correr(raiz, ['destinos', '--json', '--sin-consultar']), destinos_error: null};
    } catch (e) {
        return {destinos: null, destinos_error: e.message.trim().split('\n').pop()};
    }
}

async function datosLocales() {
    const raiz = carpeta();
    if (!await registros(raiz))
        throw new Error('Esta carpeta no es un proyecto de Factory (no tiene .factory/).');
    return {...await correr(raiz, ['tablero', '--json']), ...await destinosLocales(raiz)};
}

let pintura = 0;  // cada pedido de repintar tiene su número: si llega uno más nuevo, el viejo no escribe

async function pintarTablero() {
    if (!panel) return;
    const esta = ++pintura;
    const nonce = crypto.randomBytes(16).toString('base64');
    const invitado = Boolean(sesion && sesion.invitadoConServicio());
    let html;
    if (sesion && sesion.esInvitado() && !invitado) {
        // Mientras llega el tablero de quien comparte: la sesión, con «Salir de la sesión».
        html = tablero.html({esperando: true, cambios: [], sesion: {...sesion.estado(), invitado: false}},
                            {nonce, cspSource: panel.webview.cspSource});
    } else if (!invitado && !confiable()) {
        html = indicio(carpeta()) ? tablero.restringido(RESTRINGIDO, {nonce})
                                  : tablero.error('Esta carpeta no es un proyecto de Factory (no tiene .factory/).', {nonce});
    } else {
        try {
            const datos = invitado ? await sesion.pedir('tablero', []) : await datosLocales();
            // La sesión se lee después de los datos: lo que cambió mientras corría la CLI también se ve.
            const presencia = sesion ? sesion.estado() : {estado: 'sin-live-share'};
            if (sesion) anotar(sesion.diagnostico());
            html = tablero.html({...datos, sesion: {...presencia, invitado}}, {nonce, cspSource: panel.webview.cspSource});
        } catch (e) {
            html = tablero.error(`Factory falló: ${e.message.trim().split('\n').pop()}`, {nonce});
        }
    }
    if (panel && esta === pintura) panel.webview.html = html;
}

function diffLocal(sha) {
    const raiz = carpeta();
    if (!raiz || typeof sha !== 'string' || !/^[0-9a-f]{7,40}$/.test(sha)) return Promise.resolve(null);
    return new Promise(ok => execFile('git', ['show', '--stat', '--patch', '--no-color', sha, '--'],
        {cwd: raiz, maxBuffer: 32 << 20}, (error, stdout) => ok(error ? null : stdout)));
}

// Un comando que viene del panel (propio o de un invitado): sólo `oracle-factory …` de una línea, escrito sin Enter.
// El de un invitado, además, sin operadores de shell: sólo letras, números, espacios y . _ / : = -, como los pasos de
// Factory (un `; rm …` no llega a la terminal de quien comparte).
function escribirComando(texto, deUnInvitado = false) {
    if (deUnInvitado && (typeof texto !== 'string' || !/^[\p{L}\p{N} ._/:=-]+$/u.test(texto))) return false;
    const raiz = carpeta();
    const comando = raiz && modelo.comandoDe(texto, cli(raiz));
    // Lo que ve quien lo pide (un invitado de Live Share, el tablero): verdadero si ya se escribió, falso si no se pudo.
    return comando ? escribirPaso({comando}).then(() => true, e => { anotar(`Terminal Factory: no pude escribir el comando (${e.message})`); return false; })
        : false;
}

// Un mensaje del chat: lo guarda la CLI de quien tiene el proyecto, con el nombre que da Live Share (la CLI valida el
// texto y el nombre; acá sólo el tipo, porque llega de otra máquina).
function guardarMensaje(cambio, texto, de) {
    const raiz = carpeta();
    if (!raiz || typeof cambio !== 'string' || !/^\d{8}-\d{6}-[a-z0-9_-]+$/.test(cambio) || typeof texto !== 'string'
        || typeof de !== 'string')
        return Promise.resolve(false);
    return new Promise(ok => execFile(cli(raiz), ['mensaje', cambio, texto, '--de', de], {cwd: raiz},
        error => ok(!error)));
}

// Lo que pide el panel: abrir un archivo del proyecto (nunca uno de afuera), ver un commit, escribir un comando sin
// ejecutarlo o mandar un mensaje. Un invitado lo hace a través de quien comparte.
async function mensajeDelTablero(m) {
    if (!m) return;
    if (m.tipo === 'confiar') return vscode.commands.executeCommand(CONFIAR);
    if (!confiable()) return;  // sin confianza, el panel sólo ofrece confiar: no corre ni escribe nada
    if (m.tipo === 'sesion' && sesion) {  // los botones de la sesión de Live Share (también para un invitado que espera)
        if (m.accion === 'instalar') await sesion.instalar();
        else if (m.accion === 'compartir') await sesion.compartir();
        else if (m.accion === 'terminar') await sesion.terminar();
        else if (m.accion === 'copiar') {
            const enlace = sesion.enlaceDeLaSesion();
            if (!enlace) {
                if (await sesion.copiarConLiveShare()) return;  // Live Share lo copia y avisa
                return vscode.window.showErrorMessage('Factory: no tengo el enlace de esta sesión; lo copió Live Share al compartirla.');
            }
            await vscode.env.clipboard.writeText(enlace);
            vscode.window.showInformationMessage(`Enlace de la sesión copiado: ${enlace}`);
            pintarTablero();
        }
        else if (m.accion === 'unirse') {
            const enlace = await vscode.window.showInputBox({prompt: 'El enlace de la sesión de Live Share que te pasaron',
                                                             placeHolder: 'https://prod.liveshare.vsengsaas.visualstudio.com/join?…'});
            if (enlace && !(await sesion.unirse(enlace)))
                vscode.window.showErrorMessage('Factory: ese no es un enlace de una sesión de Live Share.');
        }
        return;
    }
    if (m.tipo === 'consultar-destinos') {  // sólo quien tiene el proyecto: un invitado no corre comandos de despliegue
        if (!(sesion && sesion.esInvitado())) await consultarLosDestinos();
        return;
    }
    if (m.tipo === 'preguntar') {  // sólo en el propio proyecto: un invitado de Live Share no pregunta (fuera de alcance)
        if (!(sesion && sesion.esInvitado())) await preguntar();
        return;
    }
    const invitado = Boolean(sesion && sesion.invitadoConServicio());
    if (sesion && sesion.esInvitado() && !invitado) return;  // sin el servicio de quien comparte, nada que hacer
    if (m.tipo === 'abrir' && typeof m.archivo === 'string') {
        const linea = Number.isInteger(m.linea) && m.linea > 0 ? m.linea - 1 : 0;
        let uri;
        if (invitado) {
            // El espacio compartido no es un disco local: sólo rutas relativas que no suben.
            // Ni barras invertidas ni unidades (una ruta de Windows), ni absolutas, ni que suban.
            const normal = path.posix.normalize(m.archivo);
            const carpetas = vscode.workspace.workspaceFolders;
            if (/[\\:]/.test(m.archivo) || path.posix.isAbsolute(normal) || normal === '..' || normal.startsWith('../')
                || !carpetas || !carpetas.length) return;
            uri = vscode.Uri.joinPath(carpetas[0].uri, normal);
        } else {
            const raiz = carpeta();
            if (!raiz) return;
            // Con los enlaces resueltos: un symlink del proyecto que apunta afuera tampoco se abre, ni una carpeta.
            try {
                const real = fs.realpathSync(raiz);
                const destino = fs.realpathSync(path.resolve(raiz, m.archivo));
                if (!destino.startsWith(real + path.sep) || !fs.statSync(destino).isFile()) return;
                uri = vscode.Uri.file(destino);
            } catch (e) { return; }
        }
        const doc = await vscode.workspace.openTextDocument(uri);
        await vscode.window.showTextDocument(doc, {selection: new vscode.Range(linea, 0, linea, 0), preview: false});
    } else if (m.tipo === 'commit' && typeof m.sha === 'string' && /^[0-9a-f]{7,40}$/.test(m.sha)) {
        // El diff del commit en un documento sin guardar: se lee, no cambia nada.
        const diff = invitado ? await sesion.pedir('diff', [m.sha]) : await diffLocal(m.sha);
        if (typeof diff !== 'string') return vscode.window.showErrorMessage(`Factory: git no encontró el commit ${m.sha}.`);
        const doc = await vscode.workspace.openTextDocument({content: diff, language: 'diff'});
        await vscode.window.showTextDocument(doc, {preview: true});
    } else if (m.tipo === 'terminal' && typeof m.comando === 'string') {
        if (invitado) await sesion.pedir('terminal', [m.comando]);
        else await escribirComando(m.comando);
    } else if (m.tipo === 'mensaje' && typeof m.cambio === 'string' && typeof m.texto === 'string' && sesion && sesion.yo()) {
        const ok = invitado ? await sesion.pedir('mensaje', [m.cambio, m.texto, sesion.yo()])
            : await guardarMensaje(m.cambio, m.texto, sesion.yo());
        if (!ok) vscode.window.showErrorMessage('Factory: no se pudo guardar el mensaje.');
    }
}

// Un cambio solo en su propio editor (factory.cambio.abrir): Factory Code lo puede mover a otra ventana. Un editor por cambio.
const editoresDeCambio = new Map();
function abrirCambio(arg) {
    const id = typeof arg === 'string' ? arg : (arg && arg.cambio) || '';  // desde la paleta o el código, o desde la vista
    let editor = editoresDeCambio.get(id);
    if (editor) editor.reveal();
    else {
        editor = vscode.window.createWebviewPanel('factory.cambio', `Factory: ${id || 'cambio'}`, vscode.ViewColumn.One,
                                                  {enableScripts: true, retainContextWhenHidden: true});
        editor.webview.onDidReceiveMessage(mensajeDelTablero);
        editor.onDidDispose(() => editoresDeCambio.delete(id));
        editoresDeCambio.set(id, editor);
    }
    return pintarCambio(id, editor);
}

async function pintarCambio(id, editor) {
    const nonce = crypto.randomBytes(16).toString('base64');
    let html;
    if (!confiable()) {
        html = indicio(carpeta()) ? tablero.restringido(RESTRINGIDO, {nonce})
                                  : tablero.error('Esta carpeta no es un proyecto de Factory (no tiene .factory/).', {nonce});
    } else {
        try {
            const datos = await datosLocales();
            const c = (datos.cambios || []).find(x => x.id === id);
            if (c) editor.title = `Factory: ${c.titulo}`;
            html = c ? tablero.html({...datos, cambios: [c]}, {nonce, cspSource: editor.webview.cspSource, solo: true})
                     : tablero.error(`No encuentro el cambio ${id || '(sin ID)'} entre los cambios abiertos.`, {nonce});
        } catch (e) {
            html = tablero.error(`Factory falló: ${e.message.trim().split('\n').pop()}`, {nonce});
        }
    }
    editor.webview.html = html;
}

function abrirTablero() {
    if (panel) { panel.reveal(); return pintarTablero(); }
    panel = vscode.window.createWebviewPanel('factory.tablero', 'Tablero de Factory', vscode.ViewColumn.One,
                                            {enableScripts: true, retainContextWhenHidden: true});
    panel.webview.onDidReceiveMessage(mensajeDelTablero);
    panel.onDidDispose(() => { panel = null; olvidarConsulta(); });
    return pintarTablero();
}

// ¿Por qué existe esta línea? La respuesta de `oracle-factory por-que` en un documento sin guardar: se lee, no cambia nada.
async function porQue() {
    const raiz = carpeta();
    if (!confiable()) return vscode.window.showInformationMessage(`Factory: ${RESTRINGIDO}.`);
    const editor = vscode.window.activeTextEditor;
    if (!raiz || !editor) return vscode.window.showErrorMessage('Factory: abrí un archivo del proyecto y poné el cursor en la línea.');
    const relativo = path.relative(raiz, editor.document.uri.fsPath);
    if (!relativo || relativo.startsWith('..') || path.isAbsolute(relativo))
        return vscode.window.showErrorMessage('Factory: ese archivo no es del proyecto.');
    const linea = editor.selection.active.line + 1;
    const texto = await new Promise(ok => execFile(cli(raiz), ['por-que', `${relativo.split(path.sep).join('/')}:${linea}`],
        {cwd: raiz, maxBuffer: 8 << 20}, (error, stdout, stderr) => ok(error ? `Factory: ${(stderr || error.message).trim()}` : stdout)));
    const doc = await vscode.workspace.openTextDocument({content: texto, language: 'markdown'});
    await vscode.window.showTextDocument(doc, {preview: true});
}

// Preguntar al proyecto: la respuesta de `oracle-factory preguntar` con sus fuentes y límites, sin duplicar la lógica.
async function preguntar() {
    const raiz = carpeta();
    if (!confiable()) return vscode.window.showInformationMessage(`Factory: ${RESTRINGIDO}.`);
    if (!raiz) return vscode.window.showErrorMessage('Factory: abrí la carpeta de un proyecto de Factory.');
    const pregunta = await vscode.window.showInputBox({prompt: 'Preguntale al proyecto: conocimiento, decisiones o estado',
                                                      placeHolder: '¿Por qué los IDs de los cambios llevan letras al azar?'});
    if (!pregunta || !pregunta.trim()) return;
    const texto = await new Promise(ok => execFile(cli(raiz), ['preguntar', '--', pregunta.trim()],
        {cwd: raiz, maxBuffer: 8 << 20}, (error, stdout, stderr) => ok(error ? `Factory: ${(stderr || error.message).trim()}` : stdout)));
    const doc = await vscode.workspace.openTextDocument({content: `# ${pregunta.trim()}\n\n${texto}`, language: 'markdown'});
    await vscode.window.showTextDocument(doc, {preview: true});
}

function activate(context) {
    const vista = new Vista();
    salida = vscode.window.createOutputChannel ? vscode.window.createOutputChannel('Oracle Factory') : null;
    sesion = new Sesion(vscode, {
        tablero: datosLocales, terminal: comando => escribirComando(comando, true), mensaje: guardarMensaje, diff: diffLocal,
        cambio: () => pintarTablero(),
    });
    sesion.iniciar(context.extension ? context.extension.id : 'cs50-taller.oracle-factory');
    const vigia = vscode.workspace.createFileSystemWatcher('**/.factory/cambios/**/factory.json');
    const vigiaDespliegues = vscode.workspace.createFileSystemWatcher('**/.factory/despliegues/**/registro.json');
    const despliegue = () => { olvidarConsulta(); refrescar(); };  // un despliegue nuevo vuelve viejas las versiones consultadas
    context.subscriptions.push(
        vscode.window.registerTreeDataProvider('factory.cambios', vista),
        vscode.commands.registerCommand('factory.refrescar', () => { conexiones.clear(); vista.refrescar(); }),
        vscode.commands.registerCommand('factory.escribirPaso', escribirPaso),
        vscode.commands.registerCommand('factory.tablero', abrirTablero),
        vscode.commands.registerCommand('factory.cambio.abrir', abrirCambio),
        vscode.commands.registerCommand('factory.porQue', porQue),
        vscode.commands.registerCommand('factory.preguntar', preguntar),
        vigiaDespliegues, vigiaDespliegues.onDidChange(despliegue), vigiaDespliegues.onDidCreate(despliegue),
        vigia, vigia.onDidChange(() => refrescar()), vigia.onDidCreate(() => refrescar()),
        vigia.onDidDelete(() => refrescar()));
    // Con los registros en un almacén aparte, se vigilan también allá (fuera del espacio de trabajo).
    const raiz = carpeta();
    const vigilarAlmacen = () => registros(raiz).then(dir => {
        if (!dir || dir === raiz) return;
        const cambios = vscode.workspace.createFileSystemWatcher(new vscode.RelativePattern(dir, '.factory/cambios/**/factory.json'));
        const despliegues = vscode.workspace.createFileSystemWatcher(new vscode.RelativePattern(dir, '.factory/despliegues/**/registro.json'));
        context.subscriptions.push(cambios, cambios.onDidChange(() => refrescar()), cambios.onDidCreate(() => refrescar()),
            cambios.onDidDelete(() => refrescar()), despliegues, despliegues.onDidChange(despliegue), despliegues.onDidCreate(despliegue));
    }).catch(e => anotar(`No pude vigilar los registros del almacén: ${e.message}`));  // vigilar es una comodidad: la vista sigue
    listos = vigilarAlmacen();
    // Al confiar en la carpeta, Factory se carga sin reabrir la ventana.
    if (vscode.workspace.onDidGrantWorkspaceTrust)
        context.subscriptions.push(vscode.workspace.onDidGrantWorkspaceTrust(() => {
            conexiones.clear();
            listos = vigilarAlmacen();
            refrescar();
            return listos;
        }));

    function refrescar() {
        vista.refrescar();
        pintarTablero();
        for (const [id, editor] of editoresDeCambio) pintarCambio(id, editor);
        sesion.avisarCambio();  // los invitados piden el tablero otra vez
    }
}

let listos = Promise.resolve();
module.exports = {activate, deactivate() {}, escribirComando, vigilando: () => listos};  // escribirComando, para probar lo que ve quien lo pide
