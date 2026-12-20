const TOKEN_KEY = "dms_access_token";
const USER_KEY = "dms_user";

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser() {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function saveAuth(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function request(path, options = {}, onUnauthorized = null) {
  const token = getStoredToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(path, { ...options, headers });
  if (res.status === 401 && path !== "/api/auth/login") {
    clearAuth();
    if (onUnauthorized) onUnauthorized();
    throw new Error("Session expired. Please sign in again.");
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  health: () => request("/api/health"),
  login: (username, password) =>
    request("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  me: (onUnauthorized) => request("/api/auth/me", {}, onUnauthorized),
  logout: () => request("/api/auth/logout", { method: "POST" }).catch(() => {}),
  getState: (onUnauthorized) => request("/api/state", {}, onUnauthorized),
  resetScenario: (scenarioKey, onUnauthorized) =>
    request(
      "/api/simulation/reset",
      {
        method: "POST",
        body: JSON.stringify({ scenario_key: scenarioKey }),
      },
      onUnauthorized
    ),
  stepSimulation: (steps = 1, onUnauthorized) =>
    request(
      "/api/simulation/step",
      {
        method: "POST",
        body: JSON.stringify({ steps }),
      },
      onUnauthorized
    ),
  liveTick: (intensity = "DYNAMIC", onUnauthorized) =>
    request(
      "/api/simulation/live-tick",
      {
        method: "POST",
        body: JSON.stringify({ intensity }),
      },
      onUnauthorized
    ),
  injectEvent: (payload, onUnauthorized) =>
    request(
      "/api/simulation/inject",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      onUnauthorized
    ),
  getRuns: (onUnauthorized) => request("/api/runs", {}, onUnauthorized),
};
