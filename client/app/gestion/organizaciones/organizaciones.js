"use client";

import { useEffect, useState } from "react";
import { catalogoCompleto, interna } from "../../../lib/interna";

function formulario(tipo, item = null) {
  const datos = { id: item?.id ?? null, nombre: item?.nombre ?? "", siglas: item?.siglas ?? "" };
  if (tipo === "direcciones") Object.assign(datos, {
    dependencia: item ? String(item.dependencia) : "",
    ubicacion: item?.ubicacion ?? "", contacto: item?.contacto ?? "",
    latitud: item?.latitud ?? "", longitud: item?.longitud ?? "",
  });
  return datos;
}

export default function Organizaciones() {
  const [sesion, setSesion] = useState(null);
  const [iniciando, setIniciando] = useState(true);
  const [error, setError] = useState("");
  const [aviso, setAviso] = useState("");
  const [tipo, setTipo] = useState("dependencias");
  const [busqueda, setBusqueda] = useState("");
  const [pagina, setPagina] = useState(1);
  const [lista, setLista] = useState(null);
  const [dependencias, setDependencias] = useState([]);
  const [valor, setValor] = useState(null);
  const [original, setOriginal] = useState(null);
  const [version, setVersion] = useState(0);
  const [cargando, setCargando] = useState(false);
  const [enProceso, setEnProceso] = useState(false);
  const modificado = valor !== null && JSON.stringify(valor) !== JSON.stringify(original);

  useEffect(() => {
    let activo = true;
    async function iniciar() {
      try {
        const usuario = await interna("sesion/");
        if (usuario.rol !== "root") throw new Error("Solo root puede administrar organizaciones.");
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
    interna(`organizaciones/${tipo}/?${query}`)
      .then((data) => { if (activo) setLista(data); })
      .catch((fallo) => { if (activo) { setLista(null); setError(fallo.message); } })
      .finally(() => { if (activo) setCargando(false); });
    return () => { activo = false; };
  }, [sesion, tipo, pagina, busqueda, version]);

  useEffect(() => {
    if (!sesion) return;
    let activo = true;
    catalogoCompleto("organizaciones/dependencias/")
      .then((datos) => { if (activo) setDependencias(datos); })
      .catch((fallo) => { if (activo) setError(fallo.message); });
    return () => { activo = false; };
  }, [sesion, version]);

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
    const datos = formulario(tipo, item);
    setValor(datos);
    setOriginal(datos);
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
      tipo === "direcciones" && valor.dependencia !== original.dependencia
        ? "Cambiar la dependencia modifica el ámbito de acceso y la información pública de los trámites de esta dirección. ¿Continuar?"
        : "Los cambios se reflejan inmediatamente en los trámites asociados. Las siglas solo afectan homoclaves nuevas. ¿Continuar?"
    )) return;
    const { id, ...datos } = valor;
    if (tipo === "direcciones") {
      datos.dependencia = Number(datos.dependencia);
      for (const campo of ["latitud", "longitud"]) if (datos[campo] === "") datos[campo] = null;
    }
    setEnProceso(true);
    setError("");
    setAviso("");
    try {
      const resultado = await interna(`organizaciones/${tipo}/${id ? `${id}/` : ""}`, {
        method: id ? "PATCH" : "POST", body: JSON.stringify(datos),
      });
      const guardado = formulario(tipo, resultado);
      setValor(guardado);
      setOriginal(guardado);
      setAviso("La organización se guardó correctamente.");
      setVersion((actual) => actual + 1);
    } catch (fallo) {
      setError(fallo.message);
    } finally {
      setEnProceso(false);
    }
  }

  async function eliminar() {
    if (!window.confirm(`¿Eliminar «${original.nombre}»? No se puede eliminar si tiene registros asociados.`)) return;
    setEnProceso(true);
    setError("");
    setAviso("");
    try {
      await interna(`organizaciones/${tipo}/${original.id}/`, { method: "DELETE", body: "{}" });
      setValor(null);
      setOriginal(null);
      setAviso("La organización se eliminó.");
      setPagina(1);
      setVersion((actual) => actual + 1);
    } catch (fallo) {
      setError(fallo.message);
    } finally {
      setEnProceso(false);
    }
  }

  if (iniciando) return <section className="container section"><p>Cargando organizaciones…</p></section>;
  if (!sesion) return <section className="container section"><h1>Organizaciones</h1><p role="alert">{error}</p><a href="/gestion/">Volver a gestión</a></section>;

  const campo = (nombre) => ({
    value: valor[nombre],
    onChange: (event) => setValor((actual) => ({ ...actual, [nombre]: event.target.value })),
  });
  return <div className="container section gestion">
    <div className="gestion-header">
      <div><span className="eyebrow">CONFIGURACIÓN ROOT</span><h1>Organizaciones</h1><p>Sesión: {sesion.username}</p></div>
      <a href="/gestion/" onClick={(event) => { if (!descartar()) event.preventDefault(); }}>Volver a gestión</a>
    </div>
    {error && <p className="gestion-alert error" role="alert">{error}</p>}
    {aviso && <p className="gestion-alert success" role="status">{aviso}</p>}
    <div className="gestion-buttons">
      <button type="button" className="secondary-button" aria-pressed={tipo === "dependencias"} disabled={enProceso} onClick={() => cambiarTipo("dependencias")}>Dependencias</button>
      <button type="button" className="secondary-button" aria-pressed={tipo === "direcciones"} disabled={enProceso} onClick={() => cambiarTipo("direcciones")}>Direcciones</button>
      <button type="button" disabled={enProceso} onClick={() => seleccionar(null)}>{tipo === "dependencias" ? "Nueva dependencia" : "Nueva dirección"}</button>
    </div>
    <div className="gestion-layout gestion-organizaciones">
      <section className="panel">
        <h2>{tipo === "dependencias" ? "Dependencias" : "Direcciones"}</h2>
        <label>Buscar por nombre o siglas <input value={busqueda} onChange={(event) => { setBusqueda(event.target.value); setPagina(1); }} /></label>
        {cargando ? <p>Cargando…</p> : !lista ? <p>No fue posible cargar las organizaciones.</p> : <>
          <p>{lista.count} resultados</p>
          {lista.results.map((item) => <button key={item.id} type="button" className={`gestion-item ${valor?.id === item.id ? "selected" : ""}`}
            aria-pressed={valor?.id === item.id} disabled={enProceso} onClick={() => seleccionar(item)}>
            <strong>{item.nombre}</strong><span>{item.siglas}{item.dependencia_nombre ? ` · ${item.dependencia_nombre}` : ""}</span>
          </button>)}
          <div className="gestion-pagination">
            <button type="button" disabled={!lista.previous || enProceso} onClick={() => setPagina((actual) => actual - 1)}>Anterior</button>
            <span>Página {pagina}</span>
            <button type="button" disabled={!lista.next || enProceso} onClick={() => setPagina((actual) => actual + 1)}>Siguiente</button>
          </div>
        </>}
      </section>
      <section className="panel">
        {!valor ? <p>Selecciona una organización o crea una nueva.</p> : <>
          <h2>{valor.id ? "Editar" : "Crear"} {tipo === "dependencias" ? "dependencia" : "dirección"}</h2>
          <p>Los cambios afectan de inmediato a los registros asociados. Cambiar siglas no modifica las homoclaves existentes.</p>
          <form className="gestion-form" onSubmit={guardar}>
            <label>Nombre <input required maxLength={255} disabled={enProceso} {...campo("nombre")} /></label>
            <label>Siglas <input required maxLength={40} disabled={enProceso} {...campo("siglas")} /></label>
            {tipo === "direcciones" && <>
              <label className="gestion-wide">Dependencia <select required disabled={enProceso} {...campo("dependencia")}>
                <option value="">Selecciona una dependencia</option>
                {dependencias.map((item) => <option key={item.id} value={item.id}>{item.nombre}</option>)}
              </select></label>
              <label className="gestion-wide">Ubicación <textarea rows={2} disabled={enProceso} {...campo("ubicacion")} /></label>
              <label>Latitud <input type="number" step="0.000001" min="-90" max="90" disabled={enProceso} {...campo("latitud")} /></label>
              <label>Longitud <input type="number" step="0.000001" min="-180" max="180" disabled={enProceso} {...campo("longitud")} /></label>
              <p className="gestion-wide">Indica ambas coordenadas en grados decimales o deja ambas vacías.</p>
              <label className="gestion-wide">Contacto <textarea rows={2} disabled={enProceso} {...campo("contacto")} /></label>
            </>}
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
