import "./styles.css";
import "./identidad-oficial.css";

export const metadata = {
  title: "Trámites y servicios | Tuxtla Gutiérrez",
  description: "Consulta el catálogo municipal de trámites y servicios.",
};

export default function Layout({ children }) {
  return (
    <html lang="es">
      <body>
        <div className="utility"><div className="container">H. Ayuntamiento de Tuxtla Gutiérrez</div></div>
        <header className="header">
          <div className="container header-content">
            <a className="brand" href="/" aria-label="Tuxtla Gutiérrez: trámites y servicios municipales">
              <img className="brand-logo"
                src="https://www.tuxtla.gob.mx/admin/archivos/tuxtla/multimedia/4d3c0b1a_03102024_2203.png"
                alt="H. Ayuntamiento de Tuxtla Gutiérrez, 2024–2027" width="180" height="77" />
              <span><small>Trámites y servicios municipales</small></span>
            </a>
            <nav aria-label="Navegación principal"><a href="/">Catálogo</a></nav>
          </div>
        </header>
        <main>{children}</main>
        <footer><div className="container">H. Ayuntamiento de Tuxtla Gutiérrez · Trámites y servicios</div></footer>
      </body>
    </html>
  );
}
