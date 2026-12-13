"use client";

import { useEffect, useState } from "react";
import { catalogoCompleto, interna } from "../../lib/interna";

const estados = {
  borrador: "Borrador",
  revision_dependencia: "Revisión de dependencia",
  revision_final: "Revisión final",
  rechazado: "Devuelto a corrección",
  publicado: "Publicado",
};

const acciones = {
  enviar: "Enviado a dependencia", validar: "Enviado a revisión final",
  devolver_enlace: "Devuelto por enlace", publicar: "Publicado",
  devolver_asesor: "Devuelto por asesor", retirar: "Retirado",
  editar: "Editado", comentar: "Comentario", aclarar: "Aclaración",
};

const vacio = {
  nombre: "", descripcion: "", direccion: "", tipo: "tramite", fundamento_juridico: "",
  modalidad: "", vinculo_oficial: "", vinculo_formato: "", genera_pago: "",
  informacion_pago: "", importe_pago: "", moneda_pago: "", fundamento_pago: "",
  tiempo_respuesta: "", vigencia: "", ubicacion: "", latitud: "", longitud: "",
  categorias: [], requisitos: [],
  criterios: "", restricciones: "", pasos: "", servicios_relacionados: "[]",
};

function formulario(tramite) {
  if (!tramite) return { ...vacio, categorias: [], requisitos: [] };
  return {
    ...vacio, ...Object.fromEntries(Object.keys(vacio).filter((key) => !["direccion", "categorias", "requisitos", "genera_pago"].includes(key)).map((key) => [key, tramite[key] ?? ""])),
    direccion: String(tramite.direccion.id),
    categorias: tramite.categorias.map((item) => item.id),
    requisitos: tramite.requisitos.map((item) => item.id),
    servicios_relacionados: JSON.stringify(tramite.servicios_relacionados || [], null, 2),
    genera_pago: tramite.genera_pago === null ? "" : String(tramite.genera_pago),
  };
}

function SelectorCatalogo({ titulo, items, seleccion, onChange }) {
  return <fieldset className="gestion-catalogo"><legend>{titulo}</legend>
    {items.length ? items.map((item) => <label key={item.id}>
      <input type="checkbox" checked={seleccion.includes(item.id)} onChange={(event) => onChange(
        event.target.checked ? [...seleccion, item.id] : seleccion.filter((id) => id !== item.id)
      )} /> {item.nombre}
    </label>) : <p>No hay elementos registrados.</p>}
  </fieldset>;
}

function Editor({ valor, setValor, catalogos, setCatalogos, onGuardar, onCancelar, enProceso, reportarError }) {
  const [categoria, setCategoria] = useState("");
  const [requisito, setRequisito] = useState("");
  const [descripcionRequisito, setDescripcionRequisito] = useState("");
  const [creandoCatalogo, setCreandoCatalogo] = useState(false);
  const campo = (name) => ({
    value: valor[name],
    onChange: (event) => setValor((actual) => ({ ...actual, [name]: event.target.value })),
  });
  async function crearCatalogo(event, tipo) {
    event.preventDefault();
    const nombre = tipo === "categorias" ? categoria : requisito;
    setCreandoCatalogo(true);
    try {
      const elemento = await interna(`${tipo}/`, {
        method: "POST", body: JSON.stringify({ nombre, ...(tipo === "requisitos" ? { descripcion: descripcionRequisito } : {}) }),
      });
      setCatalogos((actual) => ({ ...actual, [tipo]: [...actual[tipo], elemento] }));
      setValor((actual) => ({ ...actual, [tipo]: [...actual[tipo], elemento.id] }));
      if (tipo === "categorias") setCategoria("");
      else { setRequisito(""); setDescripcionRequisito(""); }
    } catch (error) {
      reportarError(error.message);
    } finally {
      setCreandoCatalogo(false);
    }
  }
  return <section className="panel gestion-editor">
    <h2>{valor.id ? "Editar trámite o servicio" : "Nuevo trámite o servicio"}</h2>
    <form onSubmit={onGuardar} className="gestion-form">
      <label>Nombre <input required maxLength={500} {...campo("nombre")} /></label>
      <label>Tipo <select {...campo("tipo")}><option value="tramite">Trámite</option><option value="servicio">Servicio</option></select></label>
      <label>Dirección <select required disabled={Boolean(valor.id)} {...campo("direccion")}>
        <option value="">Selecciona una dirección</option>
        {catalogos.direcciones.map((dir) => <option key={dir.id} value={dir.id}>{dir.dependencia.nombre} / {dir.nombre}</option>)}
      </select></label>
      <label className="gestion-wide">Descripción <textarea rows={3} {...campo("descripcion")} /></label>
      <label className="gestion-wide">Fundamento jurídico <textarea rows={3} {...campo("fundamento_juridico")} /></label>
      <label className="gestion-wide">Criterios de aplicación <textarea rows={2} {...campo("criterios")} /></label>
      <label className="gestion-wide">Restricciones <textarea rows={2} {...campo("restricciones")} /></label>
      <label className="gestion-wide">Pasos <textarea rows={3} {...campo("pasos")} /></label>
      <label className="gestion-wide">Servicios relacionados (JSON) <textarea rows={4} {...campo("servicios_relacionados")} placeholder={'[{\"nombre\":\"Servicio de prueba\",\"vinculo\":\"https://ejemplo.test\"}]'} /></label>
      <label>Modalidad <input maxLength={255} {...campo("modalidad")} /></label>
      <label>Tiempo de respuesta <input maxLength={255} {...campo("tiempo_respuesta")} /></label>
      <label>Vigencia <input maxLength={255} {...campo("vigencia")} /></label>
      <label>Genera pago <select {...campo("genera_pago")}><option value="">Desconocido</option><option value="true">Sí</option><option value="false">No</option></select></label>
      <label className="gestion-wide">Información de pago <textarea rows={2} {...campo("informacion_pago")} /></label>
      <label>Importe de pago <input type="number" min="0" max="999999999999.99" step="0.01" {...campo("importe_pago")} /></label>
      <label>Moneda (código de tres letras) <input maxLength={3} pattern="[A-Z]{3}" {...campo("moneda_pago")} /></label>
      <p className="gestion-wide">Importe y moneda son opcionales, pero deben indicarse juntos y no pueden registrarse si el trámite no genera pago.</p>
      <label className="gestion-wide">Fundamento del pago <textarea rows={2} {...campo("fundamento_pago")} /></label>
      <label className="gestion-wide">Ubicación <textarea rows={2} {...campo("ubicacion")} /></label>
      <label>Latitud del trámite <input type="number" step="0.000001" min="-90" max="90" {...campo("latitud")} /></label>
      <label>Longitud del trámite <input type="number" step="0.000001" min="-180" max="180" {...campo("longitud")} /></label>
      <p className="gestion-wide">Las coordenadas son opcionales; indica ambas en grados decimales o deja ambas vacías.</p>
      <label>Vínculo oficial <input type="url" maxLength={1000} {...campo("vinculo_oficial")} /></label>
      <label>Vínculo del formato <input type="url" maxLength={1000} {...campo("vinculo_formato")} /></label>
      <SelectorCatalogo titulo="Categorías" items={catalogos.categorias} seleccion={valor.categorias} onChange={(categorias) => setValor((actual) => ({ ...actual, categorias }))} />
      <SelectorCatalogo titulo="Requisitos" items={catalogos.requisitos} seleccion={valor.requisitos} onChange={(requisitos) => setValor((actual) => ({ ...actual, requisitos }))} />
      {valor.id && <p className="gestion-wide">Si cambias información, el registro volverá a borrador y deberá revisarse nuevamente.</p>}
      <div className="gestion-buttons gestion-wide"><button disabled={enProceso}>Guardar</button><button type="button" className="secondary-button" onClick={onCancelar}>Cancelar</button></div>
    </form>
    <div className="gestion-add-catalogos">
      <form onSubmit={(event) => crearCatalogo(event, "categorias")}>
        <h3>Nueva categoría</h3><label>Nombre <input required value={categoria} onChange={(event) => setCategoria(event.target.value)} /></label>
        <button type="submit" disabled={creandoCatalogo}>Crear y agregar</button>
      </form>
      <form onSubmit={(event) => crearCatalogo(event, "requisitos")}>
        <h3>Nuevo requisito</h3><label>Nombre <input required value={requisito} onChange={(event) => setRequisito(event.target.value)} /></label>
        <label>Descripción <textarea rows={2} value={descripcionRequisito} onChange={(event) => setDescripcionRequisito(event.target.value)} /></label>
        <button type="submit" disabled={creandoCatalogo}>Crear y agregar</button>
      </form>
    </div>
  </section>;
}

function EditorOrganizacion({ valor, setValor, rol, onGuardar, onCancelar, enProceso }) {
  const campo = (name) => ({
    value: valor[name] ?? "",
    onChange: (event) => setValor((actual) => ({ ...actual, [name]: event.target.value })),
  });
  return <section className="panel gestion-editor">
    <h2>{rol === "subenlace" ? "Configurar mi dirección" : "Configurar mi dependencia"}</h2>
    {rol === "subenlace" && <p>Dependencia: {valor.dependencia.nombre}</p>}
    <p>Los cambios se reflejan inmediatamente en las fichas públicas. Las nuevas siglas solo afectan las homoclaves generadas después del cambio.</p>
    <form className="gestion-form" onSubmit={onGuardar}>
      <label>Nombre <input required maxLength={255} {...campo("nombre")} /></label>
      <label>Siglas <input required maxLength={40} {...campo("siglas")} /></label>
      {rol === "subenlace" && <>
        <label className="gestion-wide">Ubicación <textarea rows={3} {...campo("ubicacion")} /></label>
        <label>Latitud de la dirección <input type="number" step="0.000001" min="-90" max="90" {...campo("latitud")} /></label>
        <label>Longitud de la dirección <input type="number" step="0.000001" min="-180" max="180" {...campo("longitud")} /></label>
        <p className="gestion-wide">Las coordenadas son opcionales; indica ambas en grados decimales o deja ambas vacías.</p>
        <label className="gestion-wide">Contacto <textarea rows={3} {...campo("contacto")} /></label>
        <label className="gestion-wide">Horarios <textarea rows={3} {...campo("horarios")} /></label>
        <label>Teléfono <input maxLength={50} {...campo("telefono")} /></label>
        <label>Correo <input type="email" maxLength={254} {...campo("correo")} /></label>
        <label className="gestion-wide">Vínculo del mapa <input type="url" maxLength={1000} {...campo("mapa_vinculo")} /></label>
      </>}
      <div className="gestion-buttons gestion-wide">
        <button disabled={enProceso}>Guardar configuración</button>
        <button type="button" className="secondary-button" disabled={enProceso} onClick={onCancelar}>Cancelar</button>
      </div>
    </form>
  </section>;
}

function EditorVinculos({ tramite, onGuardar, onCambios, enProceso }) {
  const [oficial, setOficial] = useState(tramite.vinculo_oficial);
  const [formato, setFormato] = useState(tramite.vinculo_formato);
  const [referencias, setReferencias] = useState(tramite.referencias_normativas);
  const cambioReferencias = (valor) => JSON.stringify(valor) !== JSON.stringify(tramite.referencias_normativas);
  const modificado = oficial !== tramite.vinculo_oficial || formato !== tramite.vinculo_formato || cambioReferencias(referencias);

  function cambiarOficial(valor) {
    setOficial(valor);
    onCambios(valor !== tramite.vinculo_oficial || formato !== tramite.vinculo_formato || cambioReferencias(referencias));
  }

  function cambiarFormato(valor) {
    setFormato(valor);
    onCambios(oficial !== tramite.vinculo_oficial || valor !== tramite.vinculo_formato || cambioReferencias(referencias));
  }

  function cambiarReferencias(valor) {
    setReferencias(valor);
    onCambios(oficial !== tramite.vinculo_oficial || formato !== tramite.vinculo_formato || cambioReferencias(valor));
  }

  function guardar(event) {
    event.preventDefault();
    if (tramite.estado !== "borrador" && !window.confirm(
      "Cambiar los vínculos devolverá el registro a borrador. Si está publicado, dejará de ser visible hasta revisarlo y publicarlo de nuevo. ¿Continuar?"
    )) return;
    onGuardar({ vinculo_oficial: oficial, vinculo_formato: formato, referencias_normativas: referencias });
  }

  return <form className="gestion-vinculos" onSubmit={guardar}>
    <h3>Editar vínculos</h3>
    <p>Un cambio devuelve el trámite a borrador y requiere una nueva revisión. Deja un campo vacío para deshabilitar su botón público.</p>
    <label>Vínculo oficial <input type="url" maxLength={1000} value={oficial} disabled={enProceso} onChange={(event) => cambiarOficial(event.target.value)} /></label>
    <label>Vínculo del formato <input type="url" maxLength={1000} value={formato} disabled={enProceso} onChange={(event) => cambiarFormato(event.target.value)} /></label>
    <h4>Referencias normativas</h4>
    <p>Agrega solo nombres y vínculos verificados; se conserva el fundamento jurídico de texto libre.</p>
    {referencias.map((referencia, indice) => <fieldset key={indice} className="gestion-catalogo">
      <legend>Referencia {indice + 1}</legend>
      <label>Nombre <input required maxLength={255} value={referencia.nombre} disabled={enProceso}
        onChange={(event) => cambiarReferencias(referencias.map((item, i) => i === indice ? { ...item, nombre: event.target.value } : item))} /></label>
      <label>Vínculo normativo <input required type="url" maxLength={1000} value={referencia.vinculo} disabled={enProceso}
        onChange={(event) => cambiarReferencias(referencias.map((item, i) => i === indice ? { ...item, vinculo: event.target.value } : item))} /></label>
      <button type="button" className="secondary-button" disabled={enProceso} onClick={() => cambiarReferencias(referencias.filter((_, i) => i !== indice))}>Quitar referencia</button>
    </fieldset>)}
    <button type="button" className="secondary-button" disabled={enProceso} onClick={() => cambiarReferencias([...referencias, { nombre: "", vinculo: "" }])}>Agregar referencia normativa</button>
    <button disabled={enProceso || !modificado}>Guardar vínculos</button>
  </form>;
}

export default function Gestion() {
  const [sesion, setSesion] = useState(null);
  const [autenticando, setAutenticando] = useState(true);
  const [error, setError] = useState("");
  const [aviso, setAviso] = useState("");
  const [lista, setLista] = useState(null);
  const [cargandoLista, setCargandoLista] = useState(false);
  const [busqueda, setBusqueda] = useState("");
  const [estado, setEstado] = useState("");
  const [pendientes, setPendientes] = useState(false);
  const [pagina, setPagina] = useState(1);
  const [seleccion, setSeleccion] = useState(null);
  const [detalle, setDetalle] = useState(null);
  const [cargandoDetalle, setCargandoDetalle] = useState(false);
  const [revisiones, setRevisiones] = useState([]);
  const [catalogos, setCatalogos] = useState(null);
  const [editor, setEditor] = useState(null);
  const [comentario, setComentario] = useState("");
  const [aclarando, setAclarando] = useState(null);
  const [aclaracion, setAclaracion] = useState("");
  const [decision, setDecision] = useState("");
  const [version, setVersion] = useState(0);
  const [enProceso, setEnProceso] = useState(false);
  const [organizacion, setOrganizacion] = useState(null);
  const [editarVinculos, setEditarVinculos] = useState(false);
  const [vinculosSinGuardar, setVinculosSinGuardar] = useState(false);

  useEffect(() => {
    if (!aclaracion.trim()) return;
    const advertir = (event) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", advertir);
    return () => window.removeEventListener("beforeunload", advertir);
  }, [aclaracion]);

  useEffect(() => {
    let activo = true;
    async function iniciar() {
      try {
        const usuario = await interna("sesion/");
        await interna("csrf/");
        if (activo) setSesion(usuario);
      } catch (fallo) {
        if (activo) setError(fallo.status === 403 ? "Inicia sesión con una cuenta autorizada para acceder a la gestión." : fallo.message);
      } finally {
        if (activo) setAutenticando(false);
      }
    }
    iniciar();
    return () => { activo = false; };
  }, []);

  useEffect(() => {
    if (!sesion) return;
    let activo = true;
    const query = new URLSearchParams({ page: String(pagina) });
    if (busqueda) query.set("q", busqueda);
    if (estado) query.set("estado", estado);
    if (pendientes) query.set("pendientes", "1");
    setCargandoLista(true);
    interna(`tramites/?${query}`).then((data) => { if (activo) setLista(data); })
      .catch((fallo) => { if (activo) { setLista(null); setError(fallo.message); } })
      .finally(() => { if (activo) setCargandoLista(false); });
    return () => { activo = false; };
  }, [sesion, pagina, busqueda, estado, pendientes, version]);

  useEffect(() => {
    if (!sesion || !["root", "subenlace"].includes(sesion.rol)) return;
    let activo = true;
    Promise.all(["direcciones/", "categorias/", "requisitos/"].map(catalogoCompleto))
      .then(([direcciones, categorias, requisitos]) => { if (activo) setCatalogos({ direcciones, categorias, requisitos }); })
      .catch((fallo) => { if (activo) setError(fallo.message); });
    return () => { activo = false; };
  }, [sesion]);

  useEffect(() => {
    if (!sesion || !seleccion) return;
    let activo = true;
    setDetalle(null);
    setCargandoDetalle(true);
    Promise.all([interna(`tramites/${seleccion}/`), interna(`tramites/${seleccion}/revisiones/`)])
      .then(([registro, historial]) => { if (activo) { setDetalle(registro); setRevisiones(historial); } })
      .catch((fallo) => { if (activo) setError(fallo.message); })
      .finally(() => { if (activo) setCargandoDetalle(false); });
    return () => { activo = false; };
  }, [sesion, seleccion, version]);

  async function ejecutar(operacion, mensaje) {
    setError("");
    setAviso("");
    setEnProceso(true);
    try {
      const resultado = await operacion();
      setVersion((actual) => actual + 1);
      setAviso(mensaje);
      return resultado;
    } catch (fallo) {
      setError(fallo.message);
      return null;
    } finally {
      setEnProceso(false);
    }
  }

  async function guardar(event) {
    event.preventDefault();
    const { id, ...datos } = editor;
    datos.genera_pago = datos.genera_pago === "" ? null : datos.genera_pago === "true";
    try {
      datos.servicios_relacionados = JSON.parse(datos.servicios_relacionados || "[]");
    } catch {
      setError("Servicios relacionados debe contener JSON válido.");
      return;
    }
    for (const campo of ["latitud", "longitud", "importe_pago", "moneda_pago"]) if (datos[campo] === "") datos[campo] = null;
    if (id) delete datos.direccion;
    else datos.direccion = Number(datos.direccion);
    const resultado = await ejecutar(() => interna(id ? `tramites/${id}/` : "tramites/", {
      method: id ? "PATCH" : "POST", body: JSON.stringify(datos),
    }), "Los datos se guardaron correctamente.");
    if (resultado) { setEditor(null); setSeleccion(resultado.id); }
  }

  async function transicionar(accion) {
    const resultado = await ejecutar(() => interna(`tramites/${detalle.id}/transiciones/`, {
      method: "POST", body: JSON.stringify({ accion, comentario: decision }),
    }), "La decisión se registró correctamente.");
    if (resultado) setDecision("");
  }

  async function agregarComentario(event) {
    event.preventDefault();
    const resultado = await ejecutar(() => interna(`tramites/${detalle.id}/revisiones/`, {
      method: "POST", body: JSON.stringify({ comentario }),
    }), "El comentario se registró como pendiente.");
    if (resultado) setComentario("");
  }

  async function atender(id) {
    await ejecutar(async () => { await interna(`observaciones/${id}/atender/`, { method: "POST", body: "{}" }); return true; }, "La observación se marcó como atendida.");
  }

  async function agregarAclaracion(event) {
    event.preventDefault();
    const resultado = await ejecutar(() => interna(`observaciones/${aclarando}/aclaraciones/`, {
      method: "POST", body: JSON.stringify({ comentario: aclaracion }),
    }), "La aclaración se agregó sin modificar el comentario original.");
    if (resultado) { setAclarando(null); setAclaracion(""); }
  }

  async function eliminar() {
    if (!window.confirm("¿Eliminar este registro? Esta acción no se puede deshacer.")) return;
    const resultado = await ejecutar(async () => { await interna(`tramites/${detalle.id}/`, { method: "DELETE", body: "{}" }); return true; }, "El registro se eliminó.");
    if (resultado) { setSeleccion(null); setDetalle(null); }
  }

  async function abrirOrganizacion() {
    setError("");
    setAviso("");
    setEnProceso(true);
    try {
      setOrganizacion(await interna("mi-organizacion/"));
    } catch (fallo) {
      setError(fallo.message);
    } finally {
      setEnProceso(false);
    }
  }

  async function guardarOrganizacion(event) {
    event.preventDefault();
    const campos = sesion.rol === "subenlace" ? ["nombre", "siglas", "ubicacion", "contacto", "latitud", "longitud", "horarios", "telefono", "correo", "mapa_vinculo"] : ["nombre", "siglas"];
    const datos = Object.fromEntries(campos.map((campo) => [campo, organizacion[campo] === "" && ["latitud", "longitud"].includes(campo) ? null : organizacion[campo]]));
    const resultado = await ejecutar(() => interna("mi-organizacion/", {
      method: "PATCH", body: JSON.stringify(datos),
    }), "La configuración se guardó correctamente.");
    if (resultado) {
      if (sesion.rol === "subenlace") setCatalogos((actual) => actual && ({
        ...actual, direcciones: actual.direcciones.map((direccion) => direccion.id === resultado.id ? resultado : direccion),
      }));
      setOrganizacion(null);
    }
  }

  async function guardarVinculos(datos) {
    const resultado = await ejecutar(() => interna(`matriz/${detalle.id}/`, {
      method: "PATCH", body: JSON.stringify(datos),
    }), "Los vínculos se guardaron correctamente.");
    if (resultado) setVinculosSinGuardar(false);
  }

  function descartarVinculos() {
    return !vinculosSinGuardar || window.confirm("Hay cambios de vínculos sin guardar. ¿Descartarlos?");
  }

  function descartarAclaracion() {
    return !aclaracion.trim() || window.confirm("Hay una aclaración sin guardar. ¿Descartarla?");
  }

  if (autenticando) return <section className="container section"><p>Cargando gestión interna…</p></section>;
  if (!sesion) return <section className="container section"><h1>Gestión interna</h1><p role="alert">{error}</p><a className="button-link gestion-login" href="/admin/login/?next=/gestion/">Iniciar sesión</a></section>;

  return <div className="container section gestion">
    <div className="gestion-header">
      <div><span className="eyebrow">GESTIÓN INTERNA</span><h1>Flujo de publicación</h1><p>Sesión: {sesion.username} · {sesion.rol}</p></div>
      <div className="gestion-buttons">
        {["root", "subenlace"].includes(sesion.rol) && <button disabled={!catalogos || Boolean(organizacion) || editarVinculos || enProceso} onClick={() => { if (!descartarAclaracion()) return; setAclarando(null); setAclaracion(""); setEditor(formulario(null)); setSeleccion(null); }}>Nuevo trámite o servicio</button>}
        {sesion.rol === "root" && !editor && <button type="button" className="secondary-button" disabled={enProceso}
          aria-pressed={editarVinculos} onClick={() => {
            if (editarVinculos && !descartarVinculos()) return;
            if (!editarVinculos && !descartarAclaracion()) return;
            setAclarando(null);
            setAclaracion("");
            setVinculosSinGuardar(false);
            setEditarVinculos((actual) => !actual);
          }}>
          {editarVinculos ? "Volver a revisión" : "Matriz de vínculos"}
        </button>}
        {sesion.rol === "root" && !editor && !editarVinculos && <><a href="/gestion/organizaciones/">Organizaciones</a><a href="/gestion/usuarios/">Usuarios y roles</a><a href="/gestion/catalogos/">Categorías y requisitos</a></>}
        {["subenlace", "enlace"].includes(sesion.rol) && !editor && !organizacion &&
          <button type="button" className="secondary-button" disabled={enProceso} onClick={abrirOrganizacion}>
            {sesion.rol === "subenlace" ? "Configurar mi dirección" : "Configurar mi dependencia"}
          </button>}
        {["root", "asesor"].includes(sesion.rol) && <><a href="/admin/catalogo/tramite/exportar/csv/">Exportar CSV</a><a href="/admin/catalogo/tramite/exportar/xlsx/">Exportar Excel</a><a href="/admin/catalogo/tramite/exportar/ods/">Exportar ODS</a></>}
        <a href="/admin/">Administración</a>
      </div>
    </div>
    {error && <p className="gestion-alert error" role="alert">{error}</p>}
    {aviso && <p className="gestion-alert success" role="status">{aviso}</p>}
    {organizacion && <EditorOrganizacion valor={organizacion} setValor={setOrganizacion} rol={sesion.rol}
      onGuardar={guardarOrganizacion} onCancelar={() => setOrganizacion(null)} enProceso={enProceso} />}
    {editor && <Editor valor={editor} setValor={setEditor} catalogos={catalogos} setCatalogos={setCatalogos}
      onGuardar={guardar} onCancelar={() => setEditor(null)} enProceso={enProceso} reportarError={setError} />}
    {!editor && <div className="gestion-layout">
      <section className="panel gestion-lista">
        <h2>Trámites y servicios</h2>
        {editarVinculos && <p>Busca y selecciona un registro para editar sus vínculos.</p>}
        <label>Buscar por nombre u homoclave<input value={busqueda} onChange={(event) => { setBusqueda(event.target.value); setPagina(1); }} /></label>
        <label>Estado<select value={estado} onChange={(event) => { setEstado(event.target.value); setPagina(1); }}>
          <option value="">Todos los estados</option>{Object.entries(estados).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></label>
        <label className="gestion-check"><input type="checkbox" checked={pendientes} onChange={(event) => { setPendientes(event.target.checked); setPagina(1); }} /> Solo con observaciones pendientes</label>
        {cargandoLista ? <p>Cargando registros…</p> : !lista ? <p>No fue posible cargar los registros.</p> : <>
          <p>{lista.count} resultados</p>
          {lista.results.map((item) => <button type="button" key={item.id} aria-pressed={seleccion === item.id} className={`gestion-item ${seleccion === item.id ? "selected" : ""}`}
            disabled={enProceso} onClick={() => {
              if (item.id !== seleccion && editarVinculos && !descartarVinculos()) return;
              if (!descartarAclaracion()) return;
              if (item.id !== seleccion) setVinculosSinGuardar(false);
              setSeleccion(item.id); setComentario(""); setDecision(""); setAclarando(null); setAclaracion("");
            }}>
            <strong>{item.nombre}</strong><span>{item.homoclave} · {estados[item.estado]}</span>
            {editarVinculos && <span>Oficial: {item.vinculo_oficial || "Sin vínculo"} · Formato: {item.vinculo_formato || "Sin vínculo"} · Normativa: {item.referencias_normativas.map((ref) => `${ref.nombre}: ${ref.vinculo}`).join("; ") || "Sin vínculos"}</span>}
            {item.observaciones_pendientes > 0 && <span>{item.observaciones_pendientes} observaciones pendientes</span>}
          </button>)}
          <div className="gestion-pagination"><button type="button" disabled={!lista.previous} onClick={() => setPagina((actual) => actual - 1)}>Anterior</button>
            <span>Página {pagina}</span><button type="button" disabled={!lista.next} onClick={() => setPagina((actual) => actual + 1)}>Siguiente</button></div>
        </>}
      </section>
      <section className="panel gestion-detalle">
        {!seleccion ? <p>{editarVinculos ? "Selecciona un registro para configurar sus vínculos." : "Selecciona un registro para revisar su información e historial."}</p> : cargandoDetalle ? <p>Cargando ficha…</p> : !detalle ? <p>No fue posible cargar la ficha.</p> : <>
          <span className="badge">{estados[detalle.estado]}</span><h2>{detalle.nombre}</h2>
          <p>{detalle.homoclave} · {detalle.direccion.dependencia.nombre} / {detalle.direccion.nombre}</p>
          <p>Última modificación: {detalle.actualizado_por_nombre || "Usuario no registrado"} · {new Date(detalle.actualizado).toLocaleString("es-MX")}</p>
          {editarVinculos ? <EditorVinculos key={`${detalle.id}-${version}`} tramite={detalle}
            onGuardar={guardarVinculos} onCambios={setVinculosSinGuardar} enProceso={enProceso} /> : <>
          <p className="gestion-preline">{detalle.descripcion}</p>
          <dl className="gestion-ficha">
            {[["Tipo", detalle.tipo === "servicio" ? "Servicio" : "Trámite"], ["Fundamento jurídico", detalle.fundamento_juridico],
              ["Criterios", detalle.criterios], ["Restricciones", detalle.restricciones], ["Pasos", detalle.pasos],
              ["Modalidad", detalle.modalidad], ["Tiempo de respuesta", detalle.tiempo_respuesta], ["Vigencia", detalle.vigencia],
              ["Genera pago", detalle.genera_pago === null ? "Desconocido" : detalle.genera_pago ? "Sí" : "No"],
              ["Información de pago", detalle.informacion_pago], ["Ubicación", detalle.ubicacion],
              ["Importe registrado", detalle.importe_pago != null && detalle.moneda_pago ? `${detalle.importe_pago} ${detalle.moneda_pago}` : ""],
              ["Fundamento del pago", detalle.fundamento_pago],
              ["Vínculo oficial", detalle.vinculo_oficial], ["Vínculo del formato", detalle.vinculo_formato],
              ["Categorías", detalle.categorias.map((item) => item.nombre).join(", ")],
              ["Requisitos", detalle.requisitos.map((item) => `${item.nombre}${item.descripcion ? `: ${item.descripcion}` : ""}`).join("\n")]
              ].filter(([, value]) => value).map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
          </dl>
          <div className="gestion-buttons">
            {detalle.puede_editar && <button type="button" className="secondary-button" disabled={!catalogos || Boolean(organizacion) || enProceso} onClick={() => { if (!descartarAclaracion()) return; setAclarando(null); setAclaracion(""); setEditor({ ...formulario(detalle), id: detalle.id }); }}>Editar información</button>}
            {detalle.puede_eliminar && <button type="button" className="secondary-button" disabled={enProceso} onClick={eliminar}>Eliminar registro</button>}
          </div>
          {detalle.acciones.length > 0 && <div className="gestion-revision"><h3>Decisión de revisión</h3>
            <label>Comentario de la decisión<textarea rows={3} value={decision} onChange={(event) => setDecision(event.target.value)} /></label>
            <p>El comentario es obligatorio para devolver, publicar o retirar.</p>
            {detalle.observaciones_pendientes > 0 && <p>Atiende las observaciones pendientes antes de enviar a revisión.</p>}
            <div className="gestion-buttons">{detalle.acciones.map((accion) => <button type="button" key={accion.accion}
              disabled={enProceso || (accion.requiere_comentario && !decision.trim()) || (accion.accion === "enviar" && detalle.observaciones_pendientes > 0)}
              onClick={() => transicionar(accion.accion)}>{accion.etiqueta}</button>)}</div>
          </div>}
          <div className="gestion-revision"><h3>Comentarios e historial</h3>
            <form onSubmit={agregarComentario}>
              <label>Nuevo comentario<textarea required rows={3} value={comentario} onChange={(event) => setComentario(event.target.value)} /></label>
              <button disabled={enProceso || !comentario.trim()}>Agregar comentario</button>
            </form>
            {revisiones.length ? <ol className="gestion-historial">{revisiones.map((revision) => <li key={revision.id} id={`revision-${revision.id}`}>
              <strong>{acciones[revision.accion] || revision.accion}</strong> · {revision.autor_nombre} · <time>{new Date(revision.creado).toLocaleString("es-MX")}</time>
              {revision.aclaracion_de && <p><a href={`#revision-${revision.aclaracion_de}`}>Aclaración del comentario #{revision.aclaracion_de}</a></p>}
              {revision.comentario && <p className="gestion-preline">{revision.comentario}</p>}
              {revision.pendiente ? <div><span className="gestion-pendiente">Observación pendiente</span>{detalle.puede_atender && <button type="button" disabled={enProceso} onClick={() => atender(revision.id)}>Marcar atendida</button>}</div>
                : revision.atendido_por_nombre && <p>Atendida por {revision.atendido_por_nombre}</p>}
              {revision.comentario && ["root", "asesor"].includes(sesion.rol) && (aclarando === revision.id
                ? <form onSubmit={agregarAclaracion}>
                  <label>Aclaración<textarea required rows={3} value={aclaracion} disabled={enProceso} onChange={(event) => setAclaracion(event.target.value)} /></label>
                  <div className="gestion-buttons"><button disabled={enProceso || !aclaracion.trim()}>Guardar aclaración</button>
                    <button type="button" className="secondary-button" disabled={enProceso} onClick={() => { if (!descartarAclaracion()) return; setAclarando(null); setAclaracion(""); }}>Cancelar</button></div>
                </form>
                : <button type="button" className="secondary-button" disabled={enProceso || aclarando !== null} onClick={() => { setAclarando(revision.id); setAclaracion(""); }}>Aclarar comentario</button>)}
            </li>)}</ol> : <p>Sin revisiones ni comentarios.</p>}
          </div>
          </>}
        </>}
      </section>
    </div>}
  </div>;
}
