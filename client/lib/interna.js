function mensajeError(value) {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map(mensajeError).join(" ");
  if (value && typeof value === "object") {
    return Object.entries(value).map(([key, item]) => `${key === "detail" ? "" : `${key}: `}${mensajeError(item)}`).join(" ");
  }
  return "Ocurrió un error inesperado.";
}

export async function interna(path, options = {}) {
  const headers = { ...options.headers };
  if (options.body !== undefined) {
    const cookie = document.cookie.split("; ").find((value) => value.startsWith("csrftoken="));
    if (!cookie) throw new Error("No se encontró el token de seguridad. Recarga la página.");
    headers["Content-Type"] = "application/json";
    headers["X-CSRFToken"] = decodeURIComponent(cookie.slice("csrftoken=".length));
  }
  const response = await fetch(`/api/interno/${path}`, { ...options, headers, cache: "no-store" });
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    const error = new Error(data ? mensajeError(data) : `La solicitud falló (${response.status}).`);
    error.status = response.status;
    throw error;
  }
  return response.status === 204 ? null : response.json();
}

export async function catalogoCompleto(path) {
  let page = 1;
  const items = [];
  let data;
  do {
    data = await interna(`${path}?page=${page}`);
    items.push(...data.results);
    page++;
  } while (data.next);
  return items;
}
