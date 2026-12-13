import { api } from "../lib/api";

export const dynamic = "force-dynamic";

function OptionList({ options, selected }) {
  return options.map((option) => (
    <option value={option.id} key={option.id}>{option.nombre}</option>
  ));
}

async function obtenerCatalogoCompleto(query) {
  const parametrosIniciales = new URLSearchParams(query);
  parametrosIniciales.set("page_size", "500");
  const primeraPagina = await api("/tramites/", `?${parametrosIniciales}`);
  const tamanoPagina = primeraPagina.results.length;
  const paginas = tamanoPagina ? Math.ceil(primeraPagina.count / tamanoPagina) : 1;
  if (paginas < 2) return primeraPagina;

  const restantes = await Promise.all(
    Array.from({ length: paginas - 1 }, (_, indice) => {
      const parametros = new URLSearchParams(parametrosIniciales);
      parametros.set("page", String(indice + 2));
      return api("/tramites/", `?${parametros}`);
    }),
  );
  return {
    ...primeraPagina,
    results: [...primeraPagina.results, ...restantes.flatMap((pagina) => pagina.results)],
    next: null,
    previous: null,
  };
}

function agruparResultados(items, criterio) {
  const grupos = new Map();
  for (const item of items) {
    let entradas;
    if (criterio === "dependencia") {
      const dependencia = item.direccion.dependencia;
      entradas = [{ id: dependencia.id, nombre: dependencia.nombre }];
    } else {
      entradas = item.categorias.length
        ? item.categorias
        : [{ id: "sin-categoria", nombre: "Sin temática asignada" }];
    }
    for (const grupo of entradas) {
      if (!grupos.has(grupo.id)) grupos.set(grupo.id, { nombre: grupo.nombre, items: [] });
      grupos.get(grupo.id).items.push(item);
    }
  }
  return [...grupos.entries()].sort(([, a], [, b]) => a.nombre.localeCompare(b.nombre, "es"));
}

export default async function Catalogo({ searchParams }) {
  const params = await searchParams;
  const agrupacion = params.agrupar === "categoria" ? "categoria" : "dependencia";
  const query = new URLSearchParams();
  for (const key of ["q", "dependencia", "direccion", "categoria"]) {
    if (typeof params[key] === "string" && params[key]) query.set(key, params[key]);
  }
  let data;
  try {
    data = await Promise.all([
      obtenerCatalogoCompleto(query),
      api("/dependencias/"),
      api("/direcciones/"),
      api("/categorias/"),
    ]);
  } catch (error) {
    console.error("Error al consultar el catálogo:", error);
    return <section className="container section"><h1>Catálogo de trámites y servicios</h1><p role="alert">No fue posible consultar el catálogo. Inténtalo más tarde.</p></section>;
  }
  const [tramites, dependencias, direcciones, categorias] = data;
  const vistaLink = (vista) => {
    const next = new URLSearchParams(query);
    next.set("agrupar", vista);
    return `/?${next}`;
  };
  return (
    <>
      <section className="hero"><div className="container">
        <span className="eyebrow">GOBIERNO MUNICIPAL</span>
        <h1>Trámites y servicios</h1>
        <p>Encuentra la información que necesitas para realizar tus trámites municipales.</p>
        <form action="/" className="search-bar">
          <label className="sr-only" htmlFor="q">Buscar trámite o servicio</label>
          <input id="q" name="q" defaultValue={params.q || ""} placeholder="¿Qué trámite o servicio buscas?" />
          {agrupacion && <input type="hidden" name="agrupar" value={agrupacion} />}
          <button type="submit">Buscar</button>
        </form>
      </div></section>
      <section className="container section">
        <div className="section-heading"><div><span className="eyebrow">CATÁLOGO MUNICIPAL</span><h2>Explora los trámites y servicios</h2></div><p>{tramites.count} resultados</p></div>
        <form action="/" className="filters">
          <input type="hidden" name="q" value={params.q || ""} />
          <input type="hidden" name="agrupar" value={agrupacion} />
          <label>Dependencia<select name="dependencia" defaultValue={params.dependencia || ""}><option value="">Todas</option><OptionList options={dependencias} /></select></label>
          <label>Dirección<select name="direccion" defaultValue={params.direccion || ""}><option value="">Todas</option><OptionList options={direcciones} /></select></label>
          <label>Temática<select name="categoria" defaultValue={params.categoria || ""}><option value="">Todas</option><OptionList options={categorias} /></select></label>
          <button type="submit">Filtrar</button><a className="clear" href="/">Limpiar filtros</a>
        </form>
        <nav className="catalogo-vistas" aria-label="Organizar el catálogo">
          <span>Mostrar por:</span>
          <a href={vistaLink("dependencia")} aria-current={agrupacion === "dependencia" ? "page" : undefined}>Dependencia</a>
          <a href={vistaLink("categoria")} aria-current={agrupacion === "categoria" ? "page" : undefined}>Temática</a>
        </nav>
        {tramites.results.length ? <>
          <p className="catalogo-resumen">{tramites.count} trámites y servicios, agrupados por {agrupacion === "categoria" ? "temática" : "dependencia"}{agrupacion === "categoria" ? ". Una ficha puede aparecer en más de una temática." : "."}</p>
          <div className="catalogo-grupos">
            {agruparResultados(tramites.results, agrupacion).map(([id, grupo]) => <details className="catalogo-grupo" key={id}>
              <summary>
                <span className="catalogo-grupo-titulo">{grupo.nombre}</span>
                <span className="catalogo-grupo-cantidad">{grupo.items.length}</span>
              </summary>
              <ul className="catalogo-lista">
                {grupo.items.map((item) => <li key={item.id}>
                  <a href={`/tramites/${item.id}`}>
                    <span>{item.nombre}</span>
                    <small>{item.tipo === "servicio" ? "Servicio" : "Trámite"}</small>
                  </a>
                </li>)}
              </ul>
            </details>)}
          </div>
        </> : <div className="empty"><h3>No encontramos resultados</h3><p>Prueba con otros términos o filtros.</p></div>}
      </section>
    </>
  );
}
