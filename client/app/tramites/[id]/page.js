import { notFound } from "next/navigation";
import { api } from "../../../lib/api";
import { ImprimirFicha, RequisitosChecklist } from "./acciones-ficha";

export const dynamic = "force-dynamic";

function Field({ label, value }) {
  return value ? <div className="detail-field"><h3>{label}</h3><p>{value}</p></div> : null;
}

function MapaCoordenadas({ label, latitud, longitud }) {
  const lat = Number(latitud);
  const lon = Number(longitud);
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || lat < -90 || lat > 90 || lon < -180 || lon > 180) return null;

  const bbox = [
    Math.max(-180, lon - 0.01),
    Math.max(-85.05112878, lat - 0.01),
    Math.min(180, lon + 0.01),
    Math.min(85.05112878, lat + 0.01),
  ].map((value) => value.toFixed(6)).join(",");
  const params = new URLSearchParams({ bbox, layer: "mapnik", marker: `${lat},${lon}` });
  const mapaUrl = `https://www.openstreetmap.org/export/embed.html?${params}`;

  return (
    <div className="detail-field">
      <h3>{label}</h3>
      <p>{latitud}, {longitud}</p>
      {Math.abs(lat) <= 85.05112878
        ? <iframe className="coordinate-map" src={mapaUrl} title={`Mapa: ${label}`}
            loading="lazy" referrerPolicy="no-referrer" />
        : <p>Esta latitud no se puede representar en el mapa integrado.</p>}
      <p><a href={`https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=16/${lat}/${lon}`}
        target="_blank" rel="noopener noreferrer">Abrir mapa en OpenStreetMap ↗</a></p>
    </div>
  );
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
          {item.categorias?.length > 0 && <div className="detail-field">
            <h3>Categorías</h3>
            <ul>{item.categorias.map((categoria) => <li key={categoria.id}>{categoria.nombre}</li>)}</ul>
          </div>}
          <Field label="Fundamento jurídico" value={item.fundamento_juridico} />
          <Field label="Criterios" value={item.criterios} />
          <Field label="Restricciones" value={item.restricciones} />
          <Field label="Pasos" value={item.pasos} />
          {item.servicios_relacionados?.length > 0 && <div className="detail-field">
            <h3>Servicios relacionados</h3>
            <ul>{item.servicios_relacionados.map((servicio, indice) => <li key={`${servicio.nombre}-${indice}`}>
              {servicio.vinculo
                ? <a href={servicio.vinculo} target="_blank" rel="noopener noreferrer">{servicio.nombre} ↗</a>
                : servicio.nombre}
            </li>)}</ul>
          </div>}
          {item.referencias_normativas?.length > 0 && <div className="detail-field">
            <h3>Referencias normativas</h3>
            <ul>{item.referencias_normativas.map((referencia, indice) => <li key={`${referencia.vinculo}-${indice}`}>
              <a href={referencia.vinculo} target="_blank" rel="noopener noreferrer">{referencia.nombre} ↗</a>
            </li>)}</ul>
          </div>}
          <Field label="Modalidad" value={item.modalidad} />
          <Field label="Tiempo de respuesta" value={item.tiempo_respuesta} />
          <Field label="Vigencia" value={item.vigencia} />
          <Field label="Costo" value={item.informacion_pago || (item.genera_pago === false ? "Sin pago de derechos" : null)} />
          {item.importe_pago != null && item.moneda_pago && <Field label="Importe registrado" value={`${item.importe_pago} ${item.moneda_pago}`} />}
          <Field label="Fundamento del pago" value={item.fundamento_pago} />
          <Field label="Ubicación" value={item.ubicacion || item.direccion.ubicacion} />
          {item.latitud != null && item.longitud != null && <MapaCoordenadas
            label="Ubicación del trámite" latitud={item.latitud} longitud={item.longitud} />}
          {item.direccion.latitud != null && item.direccion.longitud != null && <MapaCoordenadas
            label="Ubicación de la dirección responsable"
            latitud={item.direccion.latitud} longitud={item.direccion.longitud} />}
          <Field label="Contacto" value={item.direccion.contacto} />
          <Field label="Horarios" value={item.direccion.horarios} />
          {item.direccion.telefono && <Field label="Teléfono" value={item.direccion.telefono} />}
          {item.direccion.correo && <Field label="Correo" value={item.direccion.correo} />}
          {item.direccion.mapa_vinculo && <div className="detail-field">
            <h3>Ubicación en mapa</h3>
            <p><a href={item.direccion.mapa_vinculo} target="_blank" rel="noopener noreferrer">Abrir mapa ↗</a></p>
          </div>}
          {item.requisitos.length > 0 && <RequisitosChecklist requisitos={item.requisitos} />}
        </article>
        <aside className="panel action-panel">
          <h2>Realizar trámite</h2>
          {item.vinculo_oficial
            ? <a className="button-link primary" href={item.vinculo_oficial} target="_blank" rel="noopener noreferrer">Iniciar trámite en línea ↗</a>
            : <button className="button-link primary" type="button" disabled>Iniciar trámite en línea</button>}
          {item.vinculo_formato
            ? <a className="button-link secondary" href={item.vinculo_formato} target="_blank" rel="noopener noreferrer">Descargar formato de solicitud ↗</a>
            : <button className="button-link secondary" type="button" disabled>Descargar formato de solicitud</button>}
          {(!item.vinculo_oficial || !item.vinculo_formato) && <p className="action-note">Las opciones deshabilitadas aún no tienen un vínculo registrado.</p>}
          <a className="button-link secondary no-imprimir" href={`/api/tramites/${item.id}/ficha-pdf/`}>Descargar ficha informativa PDF</a>
          <ImprimirFicha />
        </aside>
      </div>
    </div>
  );
}
