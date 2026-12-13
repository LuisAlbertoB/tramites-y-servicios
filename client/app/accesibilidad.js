"use client";

import { useEffect, useState } from "react";

export default function PreferenciasAccesibilidad() {
  const [modo, setModo] = useState("normal");

  useEffect(() => {
    const guardado = localStorage.getItem("preferencia-accesibilidad");
    if (["normal", "contraste", "texto"].includes(guardado)) setModo(guardado);
  }, []);

  useEffect(() => {
    document.body.classList.toggle("alto-contraste", modo === "contraste");
    document.body.classList.toggle("texto-grande", modo === "texto");
    localStorage.setItem("preferencia-accesibilidad", modo);
  }, [modo]);

  return (
    <div className="accesibilidad" aria-label="Preferencias de accesibilidad">
      <button type="button" aria-pressed={modo === "contraste"}
        onClick={() => setModo(modo === "contraste" ? "normal" : "contraste")}>
        Contraste alto
      </button>
      <button type="button" aria-pressed={modo === "texto"}
        onClick={() => setModo(modo === "texto" ? "normal" : "texto")}>
        Texto grande
      </button>
    </div>
  );
}
