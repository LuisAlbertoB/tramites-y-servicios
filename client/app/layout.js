import "./styles.css";
import "./identidad-oficial.css";
import PreferenciasAccesibilidad from "./accesibilidad";

export const metadata = {
  title: "Trámites y servicios | Tuxtla Gutiérrez",
  description: "Consulta el catálogo municipal de trámites y servicios.",
};

export const dynamic = "force-dynamic";

const enlacesInstitucionales = [
  ["Transparencia", process.env.INSTITUCIONAL_TRANSPARENCIA_URL],
  ["Privacidad", process.env.INSTITUCIONAL_PRIVACIDAD_URL],
  ["Términos", process.env.INSTITUCIONAL_TERMINOS_URL],
  ["Quejas", process.env.INSTITUCIONAL_QUEJAS_URL],
  ["Pagos", process.env.INSTITUCIONAL_PAGOS_URL],
  ["Contacto", process.env.INSTITUCIONAL_CONTACTO_URL],
].filter(([, href]) => Boolean(href));

const serviciosExternos = [
  ["Ventanilla digital", process.env.SERVICIO_VENTANILLA_URL],
  ["Citas", process.env.SERVICIO_CITAS_URL],
  ["Consulta de folio", process.env.SERVICIO_FOLIO_URL],
  ["Seguimiento", process.env.SERVICIO_SEGUIMIENTO_URL],
].filter(([, href]) => Boolean(href));

function InstitucionalLinks() {
  if (!enlacesInstitucionales.length) return null;
  return (
    <nav className="footer-links" aria-label="Información institucional">
      {enlacesInstitucionales.map(([label, href]) => (
        <a href={href} key={label} target={/^https?:\/\//i.test(href) ? "_blank" : undefined}
           rel={/^https?:\/\//i.test(href) ? "noopener noreferrer" : undefined}>
          {label}{/^https?:\/\//i.test(href) ? " ↗" : ""}
        </a>
      ))}
    </nav>
  );
}

function ServiciosExternos() {
  if (!serviciosExternos.length) return null;
  return (
    <nav className="service-links" aria-label="Servicios digitales">
      {serviciosExternos.map(([label, href]) => (
        <a href={href} key={label} target={/^https?:\/\//i.test(href) ? "_blank" : undefined}
           rel={/^https?:\/\//i.test(href) ? "noopener noreferrer" : undefined}>
          {label}{/^https?:\/\//i.test(href) ? " ↗" : ""}
        </a>
      ))}
    </nav>
  );
}

export default function Layout({ children }) {
  return (
    <html lang="es" data-release-commit={process.env.APP_RELEASE_COMMIT || "unknown"}>
      <body>
        <a className="skip-link" href="#contenido">Saltar al contenido principal</a>
        <div className="utility">
          <div className="container utility-content">
            <span>H. Ayuntamiento de Tuxtla Gutiérrez</span>
            <PreferenciasAccesibilidad />
          </div>
        </div>
        <header className="header">
          <div className="container header-content">
            <a className="brand" href="/" aria-label="Tuxtla Gutiérrez: trámites y servicios municipales">
              <img className="brand-logo"
                src="https://www.tuxtla.gob.mx/admin/archivos/tuxtla/multimedia/4d3c0b1a_03102024_2203.png"
                alt="H. Ayuntamiento de Tuxtla Gutiérrez, 2024–2027" width="180" height="77" />
              <span><small>Trámites y servicios municipales</small></span>
            </a>
            <nav aria-label="Navegación principal" className="main-nav"><a href="/">Catálogo</a><a href="/gestion/">Gestión interna</a></nav>
            <ServiciosExternos />
          </div>
        </header>
        {process.env.CATALOGO_DATOS_DEMO === "1" && <div className="demo-notice"><div className="container"><strong>Demostración:</strong> Información no verificada y requisitos de ejemplo. No utilices este catálogo para realizar trámites.</div></div>}
        <main id="contenido" tabIndex={-1}>{children}</main>
        <footer>
          <div className="container footer-content">
            <span>H. Ayuntamiento de Tuxtla Gutiérrez · Trámites y servicios</span>
            <InstitucionalLinks />
          </div>
        </footer>
      </body>
    </html>
  );
}
