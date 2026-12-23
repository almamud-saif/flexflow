export const BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api";

let pendingRequests = 0;
function notifyLoading() {
  window.dispatchEvent(new CustomEvent("flexflow-loading", { detail: pendingRequests }));
}

export async function api(path, { method = "GET", body, form } = {}) {
  pendingRequests += 1;
  notifyLoading();
  try {
    return await apiRequest(path, { method, body, form });
  } finally {
    pendingRequests = Math.max(0, pendingRequests - 1);
    notifyLoading();
  }
}

async function apiRequest(path, { method = "GET", body, form } = {}) {
  const token = localStorage.getItem("flexflow_token");
  const headers = {};
  if (token) headers.Authorization = `Token ${token}`;
  let payload;
  if (form) {
    payload = form;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const res = await fetch(`${BASE}${path}`, { method, headers, body: payload });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && token) {
    localStorage.removeItem("flexflow_token");
    localStorage.removeItem("flexflow_user");
    window.dispatchEvent(new Event("flexflow-session-expired"));
  }
  if (!res.ok) throw new Error(data.detail || "Something went wrong. Please try again.");
  return data;
}
