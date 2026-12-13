"use client";

import { useEffect, useState } from "react";
import { interna } from "../../../lib/interna";

function formulario(item = null) {
  return { id: item?.id ?? null, nombre: item?.nombre ?? "", descripcion: item?.descripcion ?? "" };
}

export default function Catalogos() {
  const [sesion, setSesion] = useState(null);
  const [iniciando, setIniciando] = useState(true);
  const [error, setError] = useState("");
  const [aviso, setAviso] = useState("");
  const [tipo, setTipo] = useState("categorias");
  const [busqueda, setBusqueda] = useState("");
  const [pagina, setPagina] = useState(1);
  const [lista, setLista] = useState(null);
  const [valor, setValor] = useState(null);
  const [original, setOriginal] = useState(null);
  const [asociados, setAsociados] = useState(0);
  const [version, setVersion] = useState(0);
  const [cargando, setCargando] = useState(false);
  const [enProceso, setEnProceso] = useState(false);
  const modificado = valor !== null && JSON.stringify(valor) !== JSON.stringify(original);

  useEffect(() => {
    let activo = true;
    async function iniciar() {
      try {
        const usuario = await interna("sesion/");
        if (usuario.rol !== "root") throw new Error("Solo root puede administrar catálogos compartidos.");
        await interna("csrf/");
        if (activo) setSesion(usuario);
      } catch (fallo) {
        if (activo) setError(fallo.status === 403 ? "Inicia sesión con una cuenta root." : fallo.message);
      } finally {
        if (activo) setIniciando(false);
      }
    }
    iniciar();
    return () => { activo = false; };
  }, []);

  useEffect(() => {
    if (!sesion) return;
    let activo = true;
    setCargando(true);
    const query = new URLSearchParams({ page: String(pagina) });
    if (busqueda) query.set("search", busqueda);
    interna(`catalogos/${tipo}/?${query}`)
      .then((data) => { if (activo) setLista(data); })
      .catch((fallo) => { if (activo) { setLista(null); setError(fallo.message); } })
      .finally(() => { if (activo) setCargando(false); });
    return () => { activo = false; };
  }, [sesion, tipo, pagina, busqueda, version]);

  useEffect(() => {
    if (!modificado) return;
    const advertir = (event) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", advertir);
    return () => window.removeEventListener("beforeunload", advertir);
  }, [modificado]);

  function descartar() {
    return !modificado || window.confirm("Hay cambios sin guardar. ¿Descartarlos?");
  }

  function seleccionar(item) {
    if (!descartar()) return;
    const datos = formulario(item);
    setValor(datos);
    setOriginal(datos);
    setAsociados(item?.tramites_asociados ?? 0);
    setError("");
    setAviso("");
  }

  function cambiarTipo(nuevo) {
    if (nuevo === tipo || !descartar()) return;
    setTipo(nuevo);
    setBusqueda("");
    setPagina(1);
    setValor(null);
    setOriginal(null);
    setLista(null);
    setError("");
    setAviso("");
  }

  async function guardar(event) {
    event.preventDefault();
    if (valor.id && !window.confirm(
      "Editar este elemento reiniciará la revisión de todos los trámites asociados y retirará los publicados. El número de asociaciones puede cambiar. ¿Continuar?"
    )) return;
    const { id, ...datos } = valor;
    setEnProceso(true);
    setError("");
    setAviso("");
    try {
      const resultado = await interna(`catalogos/${tipo}/${id ? `${id}/` : ""}`, {
        method: id ? "PATCH" : "POST", body: JSON.stringify(datos),
      });
      const guardado = formulario(resultado);
      setValor(guardado);
      setOriginal(guardado);
      setAsociados(resultado.tramites_asociados);
      setAviso("El elemento se guardó correctamente.");
      setVersion((actual) => actual + 1);
    } catch (fallo) {
      setError(fallo.message);
    } finally {
      setEnProceso(false);
    }
  }

  async function eliminar() {
    if (!window.confirm(
      `¿Eliminar «${original.nombre}»? Se quitará de todos los trámites asociados, se reiniciará su revisión y se retirarán los publicados. El número de asociaciones puede cambiar.`
    )) return;
    setEnProceso(true);
    setError("");
    setAviso("");
    try {
      await interna(`catalogos/${tipo}/${original.id}/`, { method: "DELETE", body: "{}" });
      setValor(null);
      setOriginal(null);
      setAviso("El elemento se eliminó.");
      setPagina(1);
      setVersion((actual) => actual + 1);
    } catch (fallo) {
      setError(fallo.message);
    } finally {
      setEnProceso(false);
    }
  }

  if (iniciando) return <section className="container section"><p>Cargando catálogos…</p></section>;
  if (!sesion) return <section className="container section"><h1>Catálogos compartidos</h1><p role="alert">{error}</p><a href="/gestion/">Volver a gestión</a></section>;

  const singular = tipo === "categorias" ? "categoría" : "requisito";
  const campo = (nombre) => ({
    value: valor[nombre],
    onChange: (event) => setValor((actual) => ({ ...actual, [nombre]: event.target.value })),
  });
  return <div className="container section gestion">
    <div className="gestion-header">
      <div><span className="eyebrow">CONFIGURACIÓN ROOT</span><h1>Catálogos compartidos</h1><p>Sesión: {sesion.username}</p></div>
      <a href="/gestion/" onClick={(event) => { if (!descartar()) event.preventDefault(); }}>Volver a gestión</a>
    </div>
    {error && <p className="gestion-alert error" role="alert">{error}</p>}
    {aviso && <p className="gestion-alert success" role="status">{aviso}</p>}
    <div className="gestion-buttons">
      <button type="button" className="secondary-button" aria-pressed={tipo === "categorias"} disabled={enProceso} onClick={() => cambiarTipo("categorias")}>Categorías</button>
      <button type="button" className="secondary-button" aria-pressed={tipo === "requisitos"} disabled={enProceso} onClick={() => cambiarTipo("requisitos")}>Requisitos</button>
      <button type="button" disabled={enProceso} onClick={() => seleccionar(null)}>Crear {singular}</button>
    </div>
    <div className="gestion-layout gestion-organizaciones">
      <section className="panel">
        <h2>{tipo === "categorias" ? "Categorías" : "Requisitos"}</h2>
        <label>Buscar por nombre o descripción <input value={busqueda} onChange={(event) => { setBusqueda(event.target.value); setPagina(1); }} /></label>
        {cargando ? <p>Cargando…</p> : !lista ? <p>No fue posible cargar el catálogo.</p> : <>
          <p>{lista.count} resultados</p>
          {lista.results.map((item) => <button key={item.id} type="button" className={`gestion-item ${valor?.id === item.id ? "selected" : ""}`}
            aria-pressed={valor?.id === item.id} disabled={enProceso} onClick={() => seleccionar(item)}>
            <strong>{item.nombre}</strong><span>{item.tramites_asociados} trámites asociados</span>
          </button>)}
          <div className="gestion-pagination">
            <button type="button" disabled={!lista.previous || enProceso} onClick={() => setPagina((actual) => actual - 1)}>Anterior</button>
            <span>Página {pagina}</span>
            <button type="button" disabled={!lista.next || enProceso} onClick={() => setPagina((actual) => actual + 1)}>Siguiente</button>
          </div>
        </>}
      </section>
      <section className="panel">
        {!valor ? <p>Selecciona un elemento o crea uno nuevo.</p> : <>
          <h2>{valor.id ? "Editar" : "Crear"} {singular}</h2>
          {valor.id && <p>Asociaciones al seleccionar: {asociados}. Una edición o eliminación reinicia la revisión de los trámites asociados y retira los publicados; eliminar también quita sus asociaciones.</p>}
          <form className="gestion-form" onSubmit={guardar}>
            <label className="gestion-wide">Nombre <input required maxLength={255} disabled={enProceso} {...campo("nombre")} /></label>
            <label className="gestion-wide">Descripción <textarea rows={4} disabled={enProceso} {...campo("descripcion")} /></label>
            <div className="gestion-buttons gestion-wide">
              <button disabled={enProceso || !modificado}>Guardar</button>
              {valor.id && <button type="button" className="secondary-button" disabled={enProceso || modificado} onClick={eliminar}>Eliminar</button>}
            </div>
          </form>
        </>}
      </section>
    </div>
  </div>;
}
