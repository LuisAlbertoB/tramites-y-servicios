"use client";

import { useState } from "react";

export function RequisitosChecklist({ requisitos }) {
  const [seleccionados, setSeleccionados] = useState([]);
  function cambiar(id, marcado) {
    setSeleccionados((actual) => marcado ? [...actual, id] : actual.filter((item) => item !== id));
  }
  return <div className="detail-field">
    <h3>Requisitos</h3>
    <p className="no-imprimir">Lista de preparación personal: {seleccionados.length} de {requisitos.length} listos. No se guarda ni envía una solicitud.</p>
    <ul className="requisitos-lista">{requisitos.map((requisito) => <li key={requisito.id}>
      <label>
        <input className="no-imprimir" type="checkbox" checked={seleccionados.includes(requisito.id)}
          onChange={(event) => cambiar(requisito.id, event.target.checked)} />
        <strong>{requisito.nombre}</strong>{requisito.descripcion && `: ${requisito.descripcion}`}
      </label>
    </li>)}</ul>
    <button className="secondary-button no-imprimir" type="button"
      onClick={() => setSeleccionados(requisitos.map((requisito) => requisito.id))}>Marcar todos</button>
  </div>;
}

export function ImprimirFicha() {
  return <button className="button-link secondary no-imprimir" type="button" onClick={() => window.print()}>Imprimir ficha informativa</button>;
}
