import WebApp from "@twa-dev/sdk";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers);
  headers.set("x-telegram-init-data", WebApp.initData);
  const response = await fetch(API_URL + "/api/v1/" + path, { ...options, headers });
  // Quota errors have their own UI in the three AI flows.
  if (!response.ok && !(response.status === 429 && ["chat/message", "diagnosis/photo", "diagnosis/lab-results"].includes(path))) {
    throw new Error(`HTTP ${response.status}`);
  }
  return response;
}
