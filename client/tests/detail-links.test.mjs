import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { once } from "node:events";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";

const clientDir = fileURLToPath(new URL("..", import.meta.url));
const oficial = "https://oficial.example/tramite";
const formato = "https://oficial.example/formato.pdf";
const casos = {
  1: [oficial, formato],
  2: [oficial, ""],
  3: ["", formato],
  4: ["", ""],
  5: [oficial, formato],
  6: [oficial, formato],
  7: [oficial, formato],
};
let apiServer;
let nextServer;
let base;
let catalogQueries = [];

const catalogo = [
  { id: 11, nombre: "Trámite alfa", tipo: "tramite", homoclave: "A", descripcion: "",
    direccion: { id: 1, nombre: "Centro", dependencia: { id: 1, nombre: "Dependencia norte" } },
    categorias: [{ id: 1, nombre: "Categoría uno" }, { id: 2, nombre: "Categoría dos" }] },
  { id: 12, nombre: "Trámite beta", tipo: "servicio", homoclave: "B", descripcion: "",
    direccion: { id: 2, nombre: "Centro", dependencia: { id: 2, nombre: "Dependencia sur" } },
    categorias: [{ id: 1, nombre: "Categoría uno" }] },
  { id: 13, nombre: "Trámite sin categoría", tipo: "tramite", homoclave: "C", descripcion: "",
    direccion: { id: 1, nombre: "Centro", dependencia: { id: 1, nombre: "Dependencia norte" } },
    categorias: [] },
];
const catalogoPaginado = Array.from({ length: 501 }, (_, indice) => ({
  ...catalogo[0], id: indice + 101, nombre: `Trámite página ${indice + 1}`,
}));

before(async () => {
  apiServer = createServer((request, response) => {
    const url = new URL(request.url, "http://localhost");
    if (url.pathname === "/api/tramites/") {
      catalogQueries.push(url.searchParams.toString());
      const todos = url.searchParams.get("q") === "sin-resultados"
        ? []
        : url.searchParams.get("q") === "paginacion" ? catalogoPaginado : catalogo;
      const pagina = Number(url.searchParams.get("page") || 1);
      const tamanoPagina = Math.min(Number(url.searchParams.get("page_size") || 12), 500);
      const results = todos.slice((pagina - 1) * tamanoPagina, pagina * tamanoPagina);
      response.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify({
        count: todos.length,
        next: pagina * tamanoPagina < todos.length ? `http://localhost/api/tramites/?page=${pagina + 1}` : null,
        previous: pagina > 1 ? `http://localhost/api/tramites/?page=${pagina - 1}` : null,
        results,
      }));
      return;
    }
    if (["/api/dependencias/", "/api/direcciones/", "/api/categorias/"].includes(url.pathname)) {
      response.writeHead(200, { "Content-Type": "application/json" }).end("[]");
      return;
    }
    const id = request.url.match(/^\/api\/tramites\/(\d+)\/$/)?.[1];
    if (!casos[id]) {
      response.writeHead(404).end();
      return;
    }
    const [vinculo_oficial, vinculo_formato] = casos[id];
    response.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify({
      id, nombre: "Trámite de prueba", descripcion: "", homoclave: "PRUEBA",
      importe_pago: id === "1" ? "0.00" : null, moneda_pago: id === "1" ? "MXN" : null,
      fundamento_pago: id === "1" ? "Fundamento de prueba" : "",
      criterios: id === "1" ? "Solo para residentes de prueba" : "",
      restricciones: id === "1" ? "No aplica a inmuebles ficticios" : "",
      pasos: id === "1" ? "1. Preparar documentos\n2. Enviar solicitud" : "",
      servicios_relacionados: id === "1" ? [{ nombre: "Servicio relacionado de prueba", vinculo: "https://oficial.example/relacionado" }] : [],
      referencias_normativas: id === "1" ? [{ nombre: "Reglamento de prueba", vinculo: "https://oficial.example/norma" }] : [],
      latitud: id === "7" ? "90.000000" : ["1", "5"].includes(id) ? "0.000000" : null,
      longitud: id === "7" ? "180.000000" : ["1", "5"].includes(id) ? "-180.000000" : null,
      direccion: { nombre: "Dirección", dependencia: { nombre: "Dependencia" },
        latitud: ["1", "6"].includes(id) ? "16.750000" : null, longitud: ["1", "6"].includes(id) ? "-93.100000" : null,
        horarios: id === "1" ? "Lunes a viernes, 9:00 a 15:00" : "",
        telefono: id === "1" ? "9610000000" : "",
        correo: id === "1" ? "prueba@ejemplo.test" : "",
        mapa_vinculo: id === "1" ? "https://oficial.example/mapa" : "" },
      categorias: id === "1" ? [{ id: 1, nombre: "Categoría uno" }, { id: 2, nombre: "Categoría dos" }] : [],
      requisitos: [{ id: 1, nombre: "Documento de prueba", descripcion: "Copia" }], vinculo_oficial, vinculo_formato,
    }));
  });
  apiServer.listen(0, "127.0.0.1");
  await once(apiServer, "listening");

  const reserva = createServer();
  reserva.listen(0, "127.0.0.1");
  await once(reserva, "listening");
  const port = reserva.address().port;
  await new Promise((resolve, reject) => reserva.close((error) => error ? reject(error) : resolve()));

  nextServer = spawn(process.execPath, ["node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", String(port)], {
    cwd: clientDir,
    env: {
      ...process.env,
      API_URL: `http://127.0.0.1:${apiServer.address().port}/api`,
      APP_RELEASE_COMMIT: "a".repeat(40),
      NEXT_TELEMETRY_DISABLED: "1",
      INSTITUCIONAL_TRANSPARENCIA_URL: "https://institucional.example/transparencia",
      INSTITUCIONAL_PRIVACIDAD_URL: "/institucional/privacidad",
      SERVICIO_VENTANILLA_URL: "https://institucional.example/ventanilla",
      SERVICIO_CITAS_URL: "/servicios/citas",
    },
    stdio: ["ignore", "ignore", "pipe"],
  });
  let errors = "";
  nextServer.stderr.on("data", (chunk) => { errors += chunk; });
  base = `http://127.0.0.1:${port}`;
  for (let attempt = 0; attempt < 60; attempt++) {
    if (nextServer.exitCode !== null) throw new Error(`Next terminó al iniciar: ${errors}`);
    try {
      const response = await fetch(`${base}/tramites/1`);
      if (response.ok) return;
    } catch (error) {
      if (error.cause?.code !== "ECONNREFUSED") throw error;
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`Next no inició a tiempo: ${errors}`);
});

after(async () => {
  if (nextServer && nextServer.exitCode === null) {
    nextServer.kill("SIGTERM");
    await once(nextServer, "exit");
  }
  if (apiServer?.listening) await new Promise((resolve) => apiServer.close(resolve));
});

for (const [id, [linkOficial, linkFormato]] of Object.entries(casos)) {
  test(`ficha ${id}: cada acción refleja su vínculo`, async () => {
    const response = await fetch(`${base}/tramites/${id}`);
    assert.equal(response.status, 200);
    const html = await response.text();
    for (const [clase, texto, link] of [
      ["primary", "Iniciar trámite en línea", linkOficial],
      ["secondary", "Descargar formato de solicitud", linkFormato],
    ]) {
      if (link) {
        assert.ok(html.includes(`<a class="button-link ${clase}" href="${link}" target="_blank" rel="noopener noreferrer">${texto}`));
      } else {
        assert.ok(html.includes(`<button class="button-link ${clase}" type="button" disabled="">${texto}</button>`));
      }
    }
    assert.equal(html.includes("Las opciones deshabilitadas aún no tienen un vínculo registrado."), !linkOficial || !linkFormato);
  });
}

test("muestra coordenadas de trámite y dirección solo cuando existen", async () => {
  const conCoordenadas = await (await fetch(`${base}/tramites/1`)).text();
  assert.ok(conCoordenadas.includes("Ubicación del trámite"));
  assert.ok(conCoordenadas.includes("0.000000"));
  assert.ok(conCoordenadas.includes("-180.000000"));
  assert.ok(conCoordenadas.includes("Ubicación de la dirección responsable"));
  assert.ok(conCoordenadas.includes("16.750000"));
  assert.ok(conCoordenadas.includes("-93.100000"));
  assert.equal((conCoordenadas.match(/class="coordinate-map"/g) || []).length, 2);
  assert.ok(conCoordenadas.includes("export/embed.html?bbox="));
  assert.ok(conCoordenadas.includes("marker=0%2C-180"));
  const soloTramite = await (await fetch(`${base}/tramites/5`)).text();
  assert.equal((soloTramite.match(/class="coordinate-map"/g) || []).length, 1);
  assert.ok(soloTramite.includes("Mapa: Ubicación del trámite"));
  assert.ok(!soloTramite.includes("Mapa: Ubicación de la dirección responsable"));
  const soloDireccion = await (await fetch(`${base}/tramites/6`)).text();
  assert.equal((soloDireccion.match(/class="coordinate-map"/g) || []).length, 1);
  assert.ok(soloDireccion.includes("Mapa: Ubicación de la dirección responsable"));
  const fueraDeProyeccion = await (await fetch(`${base}/tramites/7`)).text();
  assert.ok(fueraDeProyeccion.includes("Ubicación del trámite"));
  assert.ok(fueraDeProyeccion.includes("Esta latitud no se puede representar en el mapa integrado."));
  assert.ok(!fueraDeProyeccion.includes("coordinate-map"));
  const sinCoordenadas = await (await fetch(`${base}/tramites/2`)).text();
  assert.ok(!sinCoordenadas.includes("Ubicación del trámite"));
  assert.ok(!sinCoordenadas.includes("Ubicación de la dirección responsable"));
  assert.ok(!sinCoordenadas.includes("coordinate-map"));
});

test("muestra importe cero y fundamento de pago solo cuando están registrados", async () => {
  const conPago = await (await fetch(`${base}/tramites/1`)).text();
  assert.ok(conPago.includes("Importe registrado</h3><p>0.00 MXN"));
  assert.ok(conPago.includes("Fundamento del pago</h3><p>Fundamento de prueba"));
  const sinPago = await (await fetch(`${base}/tramites/2`)).text();
  assert.ok(!sinPago.includes("Importe registrado"));
  assert.ok(!sinPago.includes("Fundamento del pago"));
});

test("muestra los vínculos normativos solo cuando existen", async () => {
  const conReferencia = await (await fetch(`${base}/tramites/1`)).text();
  assert.ok(conReferencia.includes('<h3>Referencias normativas</h3>'));
  assert.ok(conReferencia.includes('<a href="https://oficial.example/norma" target="_blank" rel="noopener noreferrer">Reglamento de prueba'));
  const sinReferencia = await (await fetch(`${base}/tramites/2`)).text();
  assert.ok(!sinReferencia.includes('<h3>Referencias normativas</h3>'));
});

test("muestra campos enriquecidos y servicios relacionados solo cuando existen", async () => {
  const conDatos = await (await fetch(`${base}/tramites/1`)).text();
  assert.ok(conDatos.includes("Criterios</h3><p>Solo para residentes de prueba"));
  assert.ok(conDatos.includes("Restricciones</h3><p>No aplica a inmuebles ficticios"));
  assert.ok(conDatos.includes("Pasos</h3><p>1. Preparar documentos"));
  assert.ok(conDatos.includes("Servicios relacionados"));
  assert.ok(conDatos.includes("Servicio relacionado de prueba"));
  const sinDatos = await (await fetch(`${base}/tramites/2`)).text();
  assert.ok(!sinDatos.includes("Criterios</h3>"));
  assert.ok(!sinDatos.includes("Servicios relacionados"));
});

test("muestra atención presencial configurada solo cuando existe", async () => {
  const conAtencion = await (await fetch(`${base}/tramites/1`)).text();
  assert.ok(conAtencion.includes("Horarios</h3><p>Lunes a viernes, 9:00 a 15:00"));
  assert.ok(conAtencion.includes("Teléfono</h3><p>9610000000"));
  assert.ok(conAtencion.includes("Correo</h3><p>prueba@ejemplo.test"));
  assert.ok(conAtencion.includes('href="https://oficial.example/mapa"'));
  const sinAtencion = await (await fetch(`${base}/tramites/2`)).text();
  assert.ok(!sinAtencion.includes("Horarios</h3>"));
  assert.ok(!sinAtencion.includes("Ubicación en mapa"));
});

test("muestra todas las categorías registradas y oculta la sección si no hay", async () => {
  const conCategorias = await (await fetch(`${base}/tramites/1`)).text();
  assert.ok(conCategorias.includes("<h3>Categorías</h3>"));
  assert.ok(conCategorias.includes("<li>Categoría uno</li>"));
  assert.ok(conCategorias.includes("<li>Categoría dos</li>"));
  const sinCategorias = await (await fetch(`${base}/tramites/2`)).text();
  assert.ok(!sinCategorias.includes("<h3>Categorías</h3>"));
});

test("el catálogo agrupa por dependencia por defecto y ofrece vista por temática", async () => {
  const html = await (await fetch(`${base}/`)).text();
  for (const heading of ["Dependencia norte", "Dependencia sur"]) {
    assert.ok(html.includes(`<summary><span class="catalogo-grupo-titulo">${heading}</span>`));
  }
  assert.ok(html.includes('class="catalogo-grupos"'));
  assert.equal((html.match(/<details class="catalogo-grupo">/g) || []).length, 2);
  assert.ok(html.includes('aria-current="page">Dependencia</a>'));
  assert.ok(html.includes('href="/?agrupar=categoria">Temática</a>'));
  assert.ok(html.includes('name="agrupar" value="dependencia"'));
});

test("el catálogo agrupa por temática y conserva trámites sin temática", async () => {
  const html = await (await fetch(`${base}/?agrupar=categoria&q=predial&dependencia=1`)).text();
  for (const heading of ["Categoría uno", "Categoría dos", "Sin temática asignada"]) {
    assert.ok(html.includes(`<summary><span class="catalogo-grupo-titulo">${heading}</span>`));
  }
  assert.equal((html.match(/<li><a href="\/tramites\/11"/g) || []).length, 2);
  assert.ok(html.includes("Una ficha puede aparecer en más de una temática"));
  assert.ok(html.includes('name="agrupar" value="categoria"'));
  assert.ok(catalogQueries.includes("q=predial&dependencia=1&page_size=500"));
});

test("la vista agrupada incluye los resultados de todas las páginas", async () => {
  const html = await (await fetch(`${base}/?q=paginacion`)).text();
  assert.ok(html.includes("Trámite página 501"));
  assert.ok(catalogQueries.includes("q=paginacion&page_size=500&page=2"));
});

test("el estado vacío conserva la agrupación temática seleccionada", async () => {
  const empty = await (await fetch(`${base}/?q=sin-resultados&agrupar=categoria`)).text();
  assert.ok(empty.includes("No encontramos resultados"));
  assert.ok(!empty.includes("Sin temática asignada</span>"));
});

test("ofrece salto al contenido y enlaces de tarjetas identificables", async () => {
  const html = await (await fetch(`${base}/`)).text();
  assert.ok(html.includes('href="#contenido">Saltar al contenido principal</a>'));
  assert.ok(html.includes('<main id="contenido" tabindex="-1">'));
  assert.ok(html.includes('href="/tramites/11">'));
  assert.ok(html.includes('href="/tramites/12">'));
});

test("muestra el logotipo institucional y conserva el nombre accesible de la marca", async () => {
  const html = await (await fetch(`${base}/`)).text();
  assert.ok(html.includes('aria-label="Tuxtla Gutiérrez: trámites y servicios municipales"'));
  assert.ok(html.includes('src="https://www.tuxtla.gob.mx/admin/archivos/tuxtla/multimedia/4d3c0b1a_03102024_2203.png"'));
  assert.ok(html.includes('alt="H. Ayuntamiento de Tuxtla Gutiérrez, 2024–2027"'));
});

test("expone en el HTML la revisión exacta de la aplicación desplegada", async () => {
  const html = await (await fetch(`${base}/`)).text();
  const revision = "a".repeat(40);
  assert.ok(html.includes(`data-release-commit="${revision}"`));
});

test("muestra solo enlaces institucionales configurados con destinos seguros", async () => {
  const html = await (await fetch(`${base}/`)).text();
  assert.ok(html.includes('aria-label="Información institucional"'));
  assert.ok(html.includes('href="https://institucional.example/transparencia"'));
  assert.ok(html.includes('target="_blank"'));
  assert.ok(html.includes('href="/institucional/privacidad"'));
  assert.ok(!html.includes(">Quejas<"));
  assert.ok(!html.includes(">Pagos<"));
});

test("incluye controles visibles de contraste y tamaño de texto", async () => {
  const html = await (await fetch(`${base}/`)).text();
  assert.ok(html.includes('aria-label="Preferencias de accesibilidad"'));
  assert.ok(html.includes("Contraste alto"));
  assert.ok(html.includes("Texto grande"));
});

test("muestra servicios digitales solo cuando están configurados", async () => {
  const html = await (await fetch(`${base}/`)).text();
  assert.ok(html.includes('aria-label="Servicios digitales"'));
  assert.ok(html.includes("Ventanilla digital"));
  assert.ok(html.includes("Citas"));
  assert.ok(!html.includes(">Seguimiento<"));
});

test("la ficha presenta los requisitos como lista de preparación y permite imprimir", async () => {
  const html = await (await fetch(`${base}/tramites/1`)).text();
  assert.ok(html.includes("Lista de preparación personal:"));
  assert.ok(html.includes("No se guarda ni envía una solicitud."));
  assert.ok(html.includes("Documento de prueba"));
  assert.ok(html.includes("Marcar todos"));
  assert.ok(html.includes("Imprimir ficha informativa"));
  assert.ok(html.includes('href="/api/tramites/1/ficha-pdf/">Descargar ficha informativa PDF</a>'));
});
