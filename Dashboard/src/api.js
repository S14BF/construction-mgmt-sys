import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api/v1",
  headers: { Accept: "application/json" },
  withCredentials: true,
});

const readCookie = (name) => {
  if (typeof document === "undefined") return null;
  const cookie = document.cookie
    .split("; ")
    .find((entry) => entry.startsWith(`${name}=`));
  return cookie ? decodeURIComponent(cookie.slice(name.length + 1)) : null;
};

api.interceptors.request.use((config) => {
  const method = (config.method || "get").toLowerCase();
  if (["post", "put", "patch", "delete"].includes(method)) {
    const isRefresh = config.url?.endsWith("/auth/refresh");
    const csrf = readCookie(isRefresh ? "csrf_refresh_token" : "csrf_access_token");
    if (csrf) config.headers["X-CSRF-TOKEN"] = csrf;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (
      error.response?.status !== 401 ||
      !originalRequest ||
      originalRequest._authRetry ||
      originalRequest.url?.includes("/auth/")
    ) {
      return Promise.reject(error);
    }

    originalRequest._authRetry = true;
    try {
      await api.post("/auth/refresh");
      return api(originalRequest);
    } catch {
      return Promise.reject(error);
    }
  }
);

export default api;
