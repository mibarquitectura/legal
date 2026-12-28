#!/usr/bin/env node
/*
 * Consulta prèvia d'obres — Ajuntament de Barcelona (tràmit 20140001178, formulari T136).
 *
 * Reproduce el formulario público (sin certificado) a partir de un fichero de orden JSON.
 * Funciona por "repetición hasta lo desconocido": aplica los pasos que ya constan en la
 * orden y, al llegar a una pantalla para la que no hay respuesta, la vuelca (preguntas,
 * opciones y botones) y se detiene. Se añade el paso a la orden y se vuelve a lanzar.
 *
 * Uso:
 *   node scripts/consulta_previa/consulta_previa.cjs --orden <orden.json> --salida <dir> [--emitir]
 *
 * --capturas guarda una imagen numerada de cada pantalla ya rellenada en <salida>/capturas/;
 * --video graba la sesión completa en <salida>/video/ (.webm).
 * Sin --emitir nunca pulsa un botón marcado en el paso como "emite": true.
 * En la pantalla de resultado ("Tipus tramitació") descarga el PDF "Resum informatiu de la consulta"
 * y escribe resultado.json.
 * Códigos de salida: 0 = pantalla pendiente de respuesta o consulta descargada;
 *                    2 = error del formulario o respuesta que no encaja; 1 = error técnico.
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const INICIO = 'https://seuelectronica.ajuntament.barcelona.cat/APPS/portaltramits/formulari/ptbeobcons/T136/init/ca/PTCIU.html?';
// Recursos de terceros que el formulario no necesita (analítica, logos, teselas del plano).
const PRESCINDIBLE = /www\.bcn\.cat|plausible\.io|instana\.io|google-analytics|googletagmanager|geo\.bcn\.cat/;

function args() {
  const a = process.argv.slice(2); const o = { emitir: false };
  for (let i = 0; i < a.length; i++) {
    if (a[i] === '--orden') o.orden = a[++i];
    else if (a[i] === '--salida') o.salida = a[++i];
    else if (a[i] === '--emitir') o.emitir = true;
    else if (a[i] === '--visible') o.visible = true;
    else if (a[i] === '--capturas') o.capturas = true;
    else if (a[i] === '--video') o.video = true;
  }
  if (!o.orden || !o.salida) { console.error('Uso: consulta_previa.cjs --orden <orden.json> --salida <dir> [--emitir]'); process.exit(1); }
  return o;
}

const norm = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toLowerCase();

class ErrorFormulario extends Error {}

/** Vuelca la pantalla actual: texto, errores, controles con su etiqueta y botones. */
async function volcar(page) {
  return page.evaluate(() => {
    const raiz = document.querySelector('#tramite') || document.querySelector('#contingut') || document.body;
    const visible = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
    const limpio = s => (s || '').replace(/\s+/g, ' ').trim();
    const etiqueta = e => {
      const enFila = (e.type === 'radio' || e.type === 'checkbox') && e.closest('tr');
      if (enFila && limpio(enFila.innerText)) return limpio(enFila.innerText);
      if (e.id && document.querySelectorAll('[id="' + CSS.escape(e.id) + '"]').length === 1) { const l = raiz.querySelector('label[for="' + CSS.escape(e.id) + '"]'); if (l && limpio(l.innerText)) return limpio(l.innerText); }
      const lab = e.closest('label'); if (lab && limpio(lab.innerText)) return limpio(lab.innerText);
      const tr = e.closest('tr'); if (tr && limpio(tr.innerText)) return limpio(tr.innerText);
      const li = e.closest('li, p, div'); return li ? limpio(li.innerText).slice(0, 300) : '';
    };
    const grupo = e => { const f = e.closest('fieldset'); const l = f && f.querySelector('legend'); return l ? limpio(l.innerText) : ''; };
    const controles = []; const botones = [];
    raiz.querySelectorAll('input, select, textarea, button, a').forEach((e, i) => {
      if (!visible(e) || e.closest('#map') || e.id === 'buto_mapa') return;
      const tipo = e.tagName === 'INPUT' ? e.type : e.tagName.toLowerCase();
      if (tipo === 'hidden') return;
      e.setAttribute('data-cp', String(i));
      if (tipo === 'submit' || tipo === 'button' || tipo === 'image' || (e.tagName === 'A' && e.closest('.botonera'))) {
        botones.push({ cp: i, texto: limpio(e.value || e.innerText || e.alt), id: e.id || '', nombre: e.name || '' });
      } else if (e.tagName !== 'A') {
        const c = { cp: i, tipo, id: e.id || '', nombre: e.name || '', etiqueta: etiqueta(e), grupo: grupo(e), valor: e.value || '' };
        if (tipo === 'radio' || tipo === 'checkbox') c.marcado = e.checked;
        if (tipo === 'select') c.opciones = [...e.options].map(o => ({ valor: o.value, texto: limpio(o.text) }));
        if (e.disabled || e.readOnly) c.bloqueado = true;
        controles.push(c);
      }
    });
    const errores = [...raiz.querySelectorAll('.error, .errores, .errors, [class*="error"]')].filter(visible).map(e => limpio(e.innerText)).filter(Boolean);
    const m = limpio(raiz.innerText).match(/S'ha produ[iï]t un error.*?(?=Tots els camps|$)/);
    if (m && !errores.length) errores.push(m[0]);
    const enlaces = [...raiz.querySelectorAll('a[href]')].filter(visible).map(a => ({ texto: limpio(a.innerText) + (a.closest('.descargapdf, .pdf') ? ' (pdf)' : ''), href: a.href })).filter(a => /pdf|descarr|comprovant|justific/i.test(a.href) || /pdf/i.test(a.texto));
    return { url: location.href, paso: limpio((raiz.querySelector('#pasos') || {}).innerText), texto: raiz.innerText.replace(/\n\s*\n+/g, '\n').trim(), errores, controles, botones, enlaces };
  });
}

/** Localiza un control o botón por id, nombre+valor, valor o texto de etiqueta. Exige coincidencia única. */
function buscar(lista, clave, campos) {
  const k = norm(clave);
  for (const prueba of [x => campos.some(c => norm(x[c]) === k), x => campos.some(c => norm(x[c]).includes(k))]) {
    const r = lista.filter(prueba);
    if (r.length === 1) return r[0];
    if (r.length > 1) {
      const exactos = r.filter(x => !x.bloqueado);
      if (exactos.length === 1) return exactos[0];
      // El catálogo repite algún código (p. ej. O-2a) en dos epígrafes: es la misma actuación.
      if (r[0].id && r.every(x => x.id === r[0].id && x.tipo === 'checkbox')) return r[0];
      throw new ErrorFormulario(`"${clave}" es ambiguo; coincide con: ${r.map(x => '«' + (x.etiqueta || x.texto) + '» [' + (x.id || x.valor || x.nombre) + ']').join(' / ')}`);
    }
  }
  throw new ErrorFormulario(`"${clave}" no existe en esta pantalla`);
}

async function esperarPantalla(page) {
  await page.waitForLoadState('domcontentloaded').catch(() => {});
  await page.waitForFunction(() => document.readyState !== 'loading' && !!document.querySelector('#tramite, #contingut, form'), null, { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(1500);
}

/** El primer envío de una pantalla recién cargada a veces no avanza: se reintenta mientras la pantalla no cambie. */
async function pulsar(page, selector, haCambiado) {
  for (let i = 0; i < 3; i++) {
    await page.waitForTimeout(1500);
    await page.click(selector);
    await esperarPantalla(page);
    if (!haCambiado || await haCambiado()) return;
  }
  throw new Error('El formulario no avanza tras pulsar ' + selector);   // error técnico: se reintenta con sesión nueva
}

async function elegirAutocompletado(page, selector, texto, exacto) {
  await page.click(selector);
  await page.fill(selector, '');
  await page.locator(selector).pressSequentially(texto, { delay: 120 });
  const lista = page.locator('ul.ui-autocomplete:visible li');
  await lista.first().waitFor({ timeout: 20000 }).catch(() => { throw new ErrorFormulario(`El callejero municipal no devuelve resultados para "${texto}"`); });
  const opciones = (await lista.allInnerTexts()).map(s => s.trim());
  const objetivo = norm(exacto || texto);
  let idx = opciones.findIndex(o => norm(o) === objetivo);
  if (idx < 0) {   // portal municipal en rango ("7 - 13"): vale si contiene el número pedido y es de la misma paridad
    const n = parseInt(String(objetivo).replace(/\D/g, ''), 10);
    const enRango = opciones.map((op, i) => ({ i, c: (op.match(/\d+/g) || []).map(Number) }))
      .filter(x => /^\d+\s*\D*-\s*\d+/.test(opciones[x.i]) && x.c.length === 2 && x.c[0] <= n && n <= x.c[1] && (n - x.c[0]) % 2 === 0);
    if (/^\d+[a-z]?$/.test(objetivo) && enRango.length === 1) idx = enRango[0].i;
  }
  if (idx < 0 && opciones.length === 1 && !/^\d/.test(objetivo)) idx = 0;
  if (idx < 0) throw new ErrorFormulario(`"${exacto || texto}" no coincide exactamente con el callejero. Opciones: ${opciones.join(' | ')}`);
  await lista.nth(idx).click();
  await page.waitForTimeout(1200);
  return opciones[idx];
}

async function aplicarPaso(page, paso, pantalla, permitirEmitir, antesDePulsar) {
  for (const clave of paso.marcar || []) {
    const c = buscar(pantalla.controles.filter(x => x.tipo === 'radio' || x.tipo === 'checkbox'), clave, ['id', 'valor', 'etiqueta']);
    await page.check(`[data-cp="${c.cp}"]`);
  }
  for (const clave of paso.desmarcar || []) {
    const c = buscar(pantalla.controles.filter(x => x.tipo === 'checkbox'), clave, ['id', 'valor', 'etiqueta']);
    await page.uncheck(`[data-cp="${c.cp}"]`);
  }
  for (const [clave, valor] of Object.entries(paso.rellenar || {})) {
    const c = buscar(pantalla.controles.filter(x => ['text', 'textarea', 'number', 'email', 'tel'].includes(x.tipo)), clave, ['id', 'nombre', 'etiqueta']);
    await page.fill(`[data-cp="${c.cp}"]`, String(valor));
  }
  for (const [clave, valor] of Object.entries(paso.seleccionar || {})) {
    const c = buscar(pantalla.controles.filter(x => x.tipo === 'select'), clave, ['id', 'nombre', 'etiqueta']);
    const o = buscar(c.opciones, valor, ['valor', 'texto']);
    await page.selectOption(`[data-cp="${c.cp}"]`, o.valor);
  }
  if (paso.esperar_ms) await page.waitForTimeout(Number(paso.esperar_ms));   // p. ej. desplegables que se recargan
  if (paso.boton && paso.emite && !permitirEmitir) { if (antesDePulsar) await antesDePulsar(); buscar(pantalla.botones, paso.boton, ['id', 'texto']); return 'RETENIDO'; }
  if (antesDePulsar) await antesDePulsar();
  if (!paso.boton) return;
  const b = buscar(pantalla.botones, paso.boton, ['id', 'texto']);
  if (paso.emite && !permitirEmitir) return 'RETENIDO';
  await page.waitForTimeout(800);
  await page.click(`[data-cp="${b.cp}"]`);
  await esperarPantalla(page);
}

(async () => {
  const o = args();
  const orden = JSON.parse(fs.readFileSync(o.orden, 'utf8'));
  fs.mkdirSync(o.salida, { recursive: true });
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const navegador = await chromium.launch({ headless: !o.visible, ...(proxy ? { proxy: { server: proxy } } : {}) });
  const descargas = [];
  let ctx, page, nCaptura = 0;
  const capturar = async nombre => {
    if (!o.capturas) return;
    nCaptura++;
    await page.screenshot({ path: path.join(o.salida, 'capturas', String(nCaptura).padStart(2, '0') + '_' + nombre + '.png'), fullPage: true }).catch(() => {});
  };
  const abrir = async () => {
    if (ctx) await ctx.close().catch(() => {});
    nCaptura = 0;
    if (o.capturas) { fs.rmSync(path.join(o.salida, 'capturas'), { recursive: true, force: true }); fs.mkdirSync(path.join(o.salida, 'capturas'), { recursive: true }); }
    if (o.video) fs.rmSync(path.join(o.salida, 'video'), { recursive: true, force: true });
    ctx = await navegador.newContext({ locale: 'ca-ES', viewport: { width: 1300, height: o.video ? 900 : 1500 }, acceptDownloads: true,
      ...(o.video ? { recordVideo: { dir: path.join(o.salida, 'video'), size: { width: 1300, height: 900 } } } : {}) });
    page = await ctx.newPage();
    page.on('dialog', d => d.accept());
    await ctx.route(PRESCINDIBLE, r => r.abort());
  };
  await abrir();

  const fin = async (estado, extra, codigo) => {
    const pantalla = await volcar(page).catch(() => null);
    const n = (orden.pasos || []).length;
    let resultado;
    if (pantalla) {
      // Pantalla de resultado: régimen de intervención y documentos PDF de la consulta.
      const lineas = pantalla.texto.split('\n').map(l => l.trim()).filter(Boolean);
      const k = lineas.findIndex(l => /^Tipus tramitaci/i.test(l));
      if (k >= 0) {
        const j = lineas.findIndex(l => /^Imprimiu o deseu/i.test(l));
        const a = lineas.findIndex(l => /^Obres autoritzables/i.test(l));
        resultado = {
          regimen: (lineas[k + 1] || '').replace(/\.$/, ''),
          domicilio: (lineas[lineas.findIndex(l => /^Domicili de les obres/i.test(l)) + 1] || ''),
          actuaciones_y_observaciones: a >= 0 ? lineas.slice(a + 1, k) : [],
          informes_previos: lineas.slice(k + 2, j >= 0 ? j : undefined),
        };
      }
      {
        for (const e of pantalla.enlaces) {
          try {
            let cuerpo, fallo;
            for (let k = 0; k < 3 && !cuerpo; k++) {       // el servidor devuelve a veces HTTP 500 al generar el PDF
              if (k) await page.waitForTimeout(4000);
              const r = await ctx.request.get(e.href, { timeout: 90000 });
              const b = await r.body().catch(() => Buffer.alloc(0));
              if (r.ok() && b.slice(0, 4).toString() === '%PDF') cuerpo = b; else fallo = 'HTTP ' + r.status() + ', no es un PDF';
            }
            if (!cuerpo) throw new Error(fallo);
            let nombre = (new URL(e.href).searchParams.get('NOMBRE_OBJ') || 'consulta_previa').replace(/[^\w.-]/g, '_');
            if (descargas.some(d => path.basename(d) === nombre + '.pdf')) nombre += '_' + (descargas.length + 1);
            nombre += '.pdf';
            fs.writeFileSync(path.join(o.salida, nombre), cuerpo); descargas.push(path.join(o.salida, nombre));
          } catch (err) { extra.aviso_descarga = `No se pudo descargar «${e.texto}»: ${err.message}`; }
        }
        if (estado === 'PENDIENTE_RESPUESTA' && (resultado || descargas.length)) estado = descargas.length ? 'RESULTADO_DESCARGADO' : 'RESULTADO_SIN_PDF';
        if (resultado || descargas.length) fs.writeFileSync(path.join(o.salida, 'resultado.json'), JSON.stringify({ fecha: new Date().toISOString(), orden, resultado, descargas: descargas.map(d => path.basename(d)) }, null, 2));
      }
      fs.writeFileSync(path.join(o.salida, 'pantalla_actual.json'), JSON.stringify(pantalla, null, 2));
      fs.writeFileSync(path.join(o.salida, 'pantalla_actual.html'), await page.content().catch(() => ''));
      await page.screenshot({ path: path.join(o.salida, 'pantalla_actual.png'), fullPage: true }).catch(() => {});
    }
    console.log(JSON.stringify({ estado, pasos_aplicados: extra.aplicados ?? n, descargas, resultado, ...extra, pantalla }, null, 2));
    await ctx.close().catch(() => {});   // cierra el vídeo
    await navegador.close();
    process.exit(codigo);
  };

  const INTENTOS = 3;
  let enviado = false;
  for (let intento = 1; intento <= INTENTOS; intento++) {
  try {
    // Pantalla 1: descripción de la obra y tipología.
    await page.goto(INICIO, { waitUntil: 'domcontentloaded', timeout: 90000 });
    await esperarPantalla(page);
    // El formulario se reinicia sin avisar si estos textos llevan apóstrofos o comillas: se sustituyen por un espacio.
    const sinComillas = t => String(t || '').replace(/['’‘`´"“”«»]/g, ' ').replace(/\s+/g, ' ').trim();
    await page.fill('#T136_OBR_titolObra', sinComillas(orden.titulo));
    await page.fill('#T136_OBR_descObra', sinComillas(orden.descripcion));
    await page.check(/radio|antena/i.test(orden.tipologia || '') ? '#T136_ambitControlT' : '#T136_ambitControlO');
    await capturar('descripcion');
    await pulsar(page, '#continuar', async () => !!(await page.$('#T136_OBR_refCadastral')));

    // Pantalla 2: emplazamiento (callejero municipal geoBCN) y referencia catastral.
    const e = orden.emplazamiento;
    await page.waitForFunction(() => window.geoBCN && document.querySelector('#T136_TMP_domTipoVia'), null, { timeout: 60000 })
      .catch(() => { throw new ErrorFormulario('No carga el callejero municipal (geoBCN). Revisar acceso de red a www.barcelona.cat y geoportal.barcelona.cat'); });
    await page.waitForTimeout(3000);
    const via = {
      tipo: await elegirAutocompletado(page, '#T136_TMP_domTipoVia', e.tipo_via),
      nombre: await elegirAutocompletado(page, '#T136_TMP_domNombre', e.nombre_busqueda || e.nombre, e.nombre),
      numero: await elegirAutocompletado(page, '#T136_TMP_domNumero', String(e.numero)),
    };
    if (!(await page.inputValue('#T136_OBR_domCodiCarrer'))) throw new ErrorFormulario('La dirección no ha quedado geocodificada');
    const geo = await page.evaluate(() => Object.fromEntries([...document.querySelectorAll('input[type=hidden][name^="T136_OBR_dom"]')].map(i => [i.name.replace('T136_OBR_dom', ''), i.value])));
    await page.fill('#T136_OBR_refCadastral', orden.referencia_catastral);
    await capturar('emplazamiento_y_referencia');
    await pulsar(page, '#confirmar', async () => (await page.$$('input[name="T136_AdrecaSeleccionada"]')).length > 0 || /S'ha produ/.test(await page.innerText('body')));

    // Pantallas siguientes: se aplican los pasos de la orden, uno por pantalla.
    const pasos = orden.pasos || [];
    for (let i = 0; i < pasos.length; i++) {
      const pantalla = await volcar(page);
      if (await page.$('#T136_OBR_titolObra')) throw new Error('El servidor municipal ha reiniciado la sesión del formulario');
      if (pantalla.errores.length) return fin('ERROR_FORMULARIO', { aplicados: i, via, geo, mensaje: pantalla.errores.join(' · ') }, 2);
      if (pasos[i].emite && o.emitir) enviado = true;   // a partir de aquí no se reintenta: evitaría un doble registro
      const r = await aplicarPaso(page, pasos[i], pantalla, o.emitir, () => capturar('paso_' + (i + 1)));
      if (r === 'RETENIDO') return fin('LISTA_PARA_EMITIR', { aplicados: i, via, geo, mensaje: 'Falta la confirmación: relanzar con --emitir' }, 0);
    }
    await page.waitForTimeout(2500);
    await capturar('pantalla_final');
    const ultima = await volcar(page);
    if (ultima.errores.length) return fin('ERROR_FORMULARIO', { via, geo, mensaje: ultima.errores.join(' · ') }, 2);
    return fin(descargas.length ? 'DESCARGADA' : 'PENDIENTE_RESPUESTA', { via, geo }, 0);
  } catch (err) {
    if (err instanceof ErrorFormulario) return fin('ERROR_FORMULARIO', { mensaje: err.message }, 2);
    if (intento === INTENTOS || enviado) return fin('ERROR_TECNICO', { mensaje: String(err.message || err).split('\n')[0], intentos: intento }, 1);
    console.error(`Intento ${intento} fallido (${String(err.message || err).split('\n')[0]}); se reinicia el formulario.`);
    await abrir();
  }
  }
})();
