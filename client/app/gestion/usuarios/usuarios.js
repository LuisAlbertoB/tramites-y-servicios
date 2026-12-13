"use client";

import { useEffect, useState } from "react";
import { catalogoCompleto, interna } from "../../../lib/interna";

const roles = { root: "Root", subenlace: "Subenlace", enlace: "Enlace", asesor: "Asesor" };

function formulario(item = null) {
  return {
    id: item?.id ?? null, username: item?.username ?? "", first_name: item?.first_name ?? "",
    last_name: item?.last_name ?? "", email: item?.email ?? "", is_active: item?.is_active ?? true,
    rol: item?.rol ?? "", direccion: item?.direccion ? String(item.direccion) : "",
    dependencia: item?.dependencia ? String(item.dependencia) : "", password: "",
  };
}

export default function Usuarios() {
  const [sesion, setSesion] = useState(null);
  const [iniciando, setIniciando] = useState(true);
  const [error, setError] = useState("");
  const [aviso, setAviso] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [pagina, setPagina] = useState(1);
  const [lista, setLista] = useState(null);
  const [dependencias, setDependencias] = useState([]);
  const [direcciones, setDirecciones] = useState([]);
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
        if (usuario.rol !== "root") throw new Error("Solo root puede administrar usuarios.");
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
    const query = new URLSearchParams({ page: String(pagina) });
    if (busqueda) query.set("search", busqueda);
    setCargando(true);
    interna(`usuarios/?${query}`).then((datos) => { if (activo) setLista(datos); })
      .catch((fallo) => { if (activo) { setLista(null); setError(fallo.message); } })
      .finally(() => { if (activo) setCargando(false); });
    return () => { activo = false; };
  }, [sesion, pagina, busqueda, version]);

  useEffect(() => {
    if (!sesion) return;
    let activo = true;
    Promise.all(["organizaciones/dependencias/", "organizaciones/direcciones/"].map(catalogoCompleto))
      .then(([deps, dirs]) => { if (activo) { setDependencias(deps); setDirecciones(dirs); } })
      .catch((fallo) => { if (activo) setError(fallo.message); });
    return () => { activo = false; };
  }, [sesion]);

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
    setError("");
    setAviso("");
  }

  async function guardar(event) {
    event.preventDefault();
    const datos = {};
    for (const campo of ["username", "first_name", "last_name", "email", "is_active"]) {
      if (!valor.id || valor[campo] !== original[campo]) datos[campo] = valor[campo];
    }
    if (valor.password) datos.password = valor.password;
    if (!valor.id || ["rol", "direccion", "dependencia"].some((campo) => valor[campo] !== original[campo])) {
      datos.rol = valor.rol;
      datos.direccion = valor.rol === "subenlace" ? Number(valor.direccion) : null;
      datos.dependencia = valor.rol === "enlace" ? Number(valor.dependencia) : null;
    }
    if (valor.id && !window.confirm("Los cambios de rol, ámbito, estado o contraseña afectan el acceso del usuario. ¿Continuar?")) return;
    setEnProceso(true);
    setError("");
    setAviso("");
    try {
      const resultado = await interna(`usuarios/${valor.id ? `${valor.id}/` : ""}`, {
        method: valor.id ? "PATCH" : "POST", body: JSON.stringify(datos),
      });
      if (original.id && original.username === sesion.username) {
        setSesion((actual) => ({ ...actual, username: resultado.username }));
      }
      const guardado = formulario(resultado);
      setValor(guardado);
      setOriginal(guardado);
      setAviso("El usuario se guardó correctamente.");
      setVersion((actual) => actual + 1);
    } catch (fallo) {
      setError(fallo.message);
    } finally {
      setEnProceso(false);
    }
  }

  async function eliminar() {
    if (!window.confirm(`¿Eliminar al usuario «${original.username}»? Si tiene registros asociados, desactívalo en su lugar.`)) return;
    setEnProceso(true);
    setError("");
    setAviso("");
    try {
      await interna(`usuarios/${original.id}/`, { method: "DELETE", body: "{}" });
      setValor(null);
      setOriginal(null);
      setAviso("El usuario se eliminó.");
      setPagina(1);
      setVersion((actual) => actual + 1);
    } catch (fallo) {
      setError(fallo.message);
    } finally {
      setEnProceso(false);
    }
  }

  if (iniciando) return <section className="container section"><p>Cargando usuarios…</p></section>;
  if (!sesion) return <section className="container section"><h1>Usuarios y roles</h1><p role="alert">{error}</p><a href="/gestion/">Volver a gestión</a></section>;
  const campo = (nombre) => ({
    value: valor[nombre],
    onChange: (event) => setValor((actual) => ({ ...actual, [nombre]: event.target.value })),
  });
  return <div className="container section gestion">
    <div className="gestion-header">
      <div><span className="eyebrow">CONFIGURACIÓN ROOT</span><h1>Usuarios y roles</h1><p>Sesión: {sesion.username}</p></div>
      <a href="/gestion/" onClick={(event) => { if (!descartar()) event.preventDefault(); }}>Volver a gestión</a>
    </div>
    {error && <p className="gestion-alert error" role="alert">{error}</p>}
    {aviso && <p className="gestion-alert success" role="status">{aviso}</p>}
    <button type="button" disabled={enProceso} onClick={() => seleccionar(null)}>Nuevo usuario</button>
    <div className="gestion-layout gestion-organizaciones">
      <section className="panel">
        <h2>Usuarios</h2>
        <label>Buscar usuario <input value={busqueda} onChange={(event) => { setBusqueda(event.target.value); setPagina(1); }} /></label>
        {cargando ? <p>Cargando…</p> : !lista ? <p>No fue posible cargar los usuarios.</p> : <>
          <p>{lista.count} resultados</p>
          {lista.results.map((item) => <button key={item.id} type="button" className={`gestion-item ${valor?.id === item.id ? "selected" : ""}`}
            aria-pressed={valor?.id === item.id} disabled={enProceso} onClick={() => seleccionar(item)}>
            <strong>{item.username}</strong><span>{roles[item.rol] || "Sin rol"} · {item.is_active ? "Activo" : "Inactivo"}</span>
          </button>)}
          <div className="gestion-pagination">
            <button type="button" disabled={!lista.previous || enProceso} onClick={() => setPagina((actual) => actual - 1)}>Anterior</button>
            <span>Página {pagina}</span>
            <button type="button" disabled={!lista.next || enProceso} onClick={() => setPagina((actual) => actual + 1)}>Siguiente</button>
          </div>
        </>}
      </section>
      <section className="panel">
        {!valor ? <p>Selecciona un usuario o crea uno nuevo.</p> : <>
          <h2>{valor.id ? "Editar usuario" : "Crear usuario"}</h2>
          <form className="gestion-form" onSubmit={guardar}>
            <label>Nombre de usuario <input required maxLength={150} disabled={enProceso} autoComplete="off" {...campo("username")} /></label>
            <label>Nombre <input maxLength={150} disabled={enProceso} {...campo("first_name")} /></label>
            <label>Apellido <input maxLength={150} disabled={enProceso} {...campo("last_name")} /></label>
            <label>Correo <input type="email" maxLength={254} disabled={enProceso} {...campo("email")} /></label>
            <label>Rol <select required={!valor.id || Boolean(original.rol)} disabled={enProceso} value={valor.rol} onChange={(event) => setValor((actual) => ({
              ...actual, rol: event.target.value, direccion: "", dependencia: "",
            }))}>
              <option value="" disabled={Boolean(original.rol)}>Sin rol</option>
              {Object.entries(roles).map(([id, nombre]) => <option key={id} value={id}>{nombre}</option>)}
            </select></label>
            {valor.rol === "subenlace" && <label>Dirección <select required disabled={enProceso} {...campo("direccion")}>
              <option value="">Selecciona una dirección</option>
              {direcciones.map((item) => <option key={item.id} value={item.id}>{item.dependencia_nombre} / {item.nombre}</option>)}
            </select></label>}
            {valor.rol === "enlace" && <label>Dependencia <select required disabled={enProceso} {...campo("dependencia")}>
              <option value="">Selecciona una dependencia</option>
              {dependencias.map((item) => <option key={item.id} value={item.id}>{item.nombre}</option>)}
            </select></label>}
            <label>Contraseña {valor.id ? "(dejar vacía para conservarla)" : ""} <input type="password" required={!valor.id}
              maxLength={1024} autoComplete="new-password" disabled={enProceso} {...campo("password")} /></label>
            <label className="gestion-check"><input type="checkbox" checked={valor.is_active} disabled={enProceso}
              onChange={(event) => setValor((actual) => ({ ...actual, is_active: event.target.checked }))} /> Cuenta activa</label>
            <p className="gestion-wide">Las contraseñas se validan y no se muestran después de guardarlas. Al cambiar la contraseña de otra persona, sus sesiones anteriores dejan de ser válidas.</p>
            <div className="gestion-buttons gestion-wide">
              <button disabled={enProceso || !modificado}>Guardar</button>
              {valor.id && <button type="button" className="secondary-button" disabled={enProceso || modificado || valor.username === sesion.username} onClick={eliminar}>Eliminar</button>}
            </div>
          </form>
        </>}
      </section>
    </div>
  </div>;
}
