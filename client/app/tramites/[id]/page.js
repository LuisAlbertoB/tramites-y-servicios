import { notFound } from "next/navigation";
import { api } from "../../../lib/api";

export const dynamic = "force-dynamic";

function Field({ label, value }) {
  return value ? <div className="detail-field"><h3>{label}</h3><p>{value}</p></div> : null;
}

export default async function Detalle({ params }) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  let item;
  try {
    item = await api(`/tramites/${id}/`);
  } catch (error) {
    if (error.status === 404) notFound();
    console.error("Error al consultar el trámite:", error);
    return <section className="container section"><p role="alert">No fue posible consultar el trámite. Inténtalo más tarde.</p><a href="/">Volver al catálogo</a></section>;
  }
  return (
    <div className="container section">
      <nav className="breadcrumb" aria-label="Ruta de navegación"><a href="/">Catálogo</a> / {item.nombre}</nav>
      <div className="detail-header"><span className="badge">{item.homoclave}</span><h1>{item.nombre}</h1><p>{item.descripcion}</p><p className="muted">{item.direccion.dependencia.nombre} · {item.direccion.nombre}</p></div>
      <div className="detail-layout">
        <article className="panel">
          <h2>Información del trámite</h2>
          <Field label="Fundamento jurídico" value={item.fundamento_juridico} />
          <Field label="Modalidad" value={item.modalidad} />
          <Field label="Tiempo de respuesta" value={item.tiempo_respuesta} />
          <Field label="Vigencia" value={item.vigencia} />
          <Field label="Costo" value={item.informacion_pago || (item.genera_pago === false ? "Sin pago de derechos" : null)} />
          <Field label="Ubicación" value={item.ubicacion || item.direccion.ubicacion} />
          <Field label="Contacto" value={item.direccion.contacto} />
          {item.requisitos.length > 0 && <div className="detail-field"><h3>Requisitos</h3><ul>{item.requisitos.map((r) => <li key={r.id}><strong>{r.nombre}</strong>{r.descripcion && `: ${r.descripcion}`}</li>)}</ul></div>}
        </article>
        {(item.vinculo_oficial || item.vinculo_formato) && <aside className="panel"><h2>Enlaces</h2>
          {item.vinculo_oficial && <a className="button-link" href={item.vinculo_oficial} target="_blank" rel="noopener noreferrer">Ir al sitio oficial ↗</a>}
          {item.vinculo_formato && <a className="button-link secondary" href={item.vinculo_formato} target="_blank" rel="noopener noreferrer">Consultar formato ↗</a>}
        </aside>}
      </div>
    </div>
  );
}
