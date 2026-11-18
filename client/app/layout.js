import "./styles.css";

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
            <a className="brand" href="/">
              <span className="brand-mark" aria-hidden="true">T</span>
              <span><strong>Tuxtla Gutiérrez</strong><small>Trámites y servicios municipales</small></span>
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
