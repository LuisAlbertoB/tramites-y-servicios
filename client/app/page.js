import { api } from "../lib/api";

export const dynamic = "force-dynamic";

function OptionList({ options, selected }) {
  return options.map((option) => (
    <option value={option.id} key={option.id}>{option.nombre}</option>
  ));
}

export default async function Catalogo({ searchParams }) {
  const params = await searchParams;
  const query = new URLSearchParams();
  for (const key of ["q", "dependencia", "direccion", "categoria", "page"]) {
    if (typeof params[key] === "string" && params[key]) query.set(key, params[key]);
  }
  let data;
  try {
    data = await Promise.all([
      api("/tramites/", `?${query}`),
      api("/dependencias/"),
      api("/direcciones/"),
      api("/categorias/"),
    ]);
  } catch (error) {
    console.error("Error al consultar el catálogo:", error);
    return <section className="container section"><h1>Catálogo de trámites y servicios</h1><p role="alert">No fue posible consultar el catálogo. Inténtalo más tarde.</p></section>;
  }
  const [tramites, dependencias, direcciones, categorias] = data;
  const page = Number(params.page) || 1;
  const pageLink = (number) => {
    const next = new URLSearchParams(query);
    next.set("page", String(number));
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
          <button type="submit">Buscar</button>
        </form>
      </div></section>
      <section className="container section">
        <div className="section-heading"><div><span className="eyebrow">CATÁLOGO MUNICIPAL</span><h2>Explora los trámites y servicios</h2></div><p>{tramites.count} resultados</p></div>
        <form action="/" className="filters">
          <input type="hidden" name="q" value={params.q || ""} />
          <label>Dependencia<select name="dependencia" defaultValue={params.dependencia || ""}><option value="">Todas</option><OptionList options={dependencias} /></select></label>
          <label>Dirección<select name="direccion" defaultValue={params.direccion || ""}><option value="">Todas</option><OptionList options={direcciones} /></select></label>
          <label>Categoría<select name="categoria" defaultValue={params.categoria || ""}><option value="">Todas</option><OptionList options={categorias} /></select></label>
          <button type="submit">Filtrar</button><a className="clear" href="/">Limpiar filtros</a>
        </form>
        {tramites.results.length ? <div className="cards">{tramites.results.map((item) => (
          <article className="card" key={item.id}>
            <div className="card-top"><span className="badge">{item.tipo === "servicio" ? "Servicio" : "Trámite"}</span><span className="code">{item.homoclave}</span></div>
            <h3><a href={`/tramites/${item.id}`}>{item.nombre}</a></h3>
            <p>{item.descripcion}</p>
            <div className="card-footer"><span>{item.direccion.dependencia.nombre}</span><a href={`/tramites/${item.id}`}>Ver información →</a></div>
          </article>
        ))}</div> : <div className="empty"><h3>No encontramos resultados</h3><p>Prueba con otros términos o filtros.</p></div>}
        <nav className="pagination" aria-label="Paginación">
          {tramites.previous && <a href={pageLink(page - 1)}>← Anterior</a>}
          {tramites.next && <a href={pageLink(page + 1)}>Siguiente →</a>}
        </nav>
      </section>
    </>
  );
}
