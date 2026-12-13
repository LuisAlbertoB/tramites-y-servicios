const API_URL = process.env.API_URL || "http://127.0.0.1:8000/api";

export async function api(path, query = "") {
  const internalApi = new URL(API_URL).hostname === "api";
  const response = await fetch(`${API_URL}${path}${query}`, {
    cache: "no-store",
    headers: internalApi ? { "X-Forwarded-Proto": "https" } : undefined,
  });
  if (!response.ok) {
    const error = new Error(`La API respondió con código ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}
