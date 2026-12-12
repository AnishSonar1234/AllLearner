import axios from "axios";

import {
  AUTH_EXPIRED_EVENT,
  clearStoredSession,
  getStoredToken,
} from "@/lib/auth-storage";

const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();

export const API_BASE_URL = (
  configuredBaseUrl || "http://localhost:8000/api/v1"
).replace(/\/$/, "");

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    Accept: "application/json",
  },
});

api.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (
      axios.isAxiosError(error) &&
      error.response?.status === 401 &&
      getStoredToken()
    ) {
      clearStoredSession();
      if (typeof window !== "undefined") {
        window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
      }
    }
    return Promise.reject(error);
  },
);

export function getApiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (!error.response) {
      return `Cannot reach the API at ${API_BASE_URL}. Check that the FastAPI server is running.`;
    }
    const data = error.response.data as
      | { detail?: unknown; message?: string }
      | string
      | undefined;
    if (typeof data === "string" && data.trim()) return data;
    if (data && typeof data === "object") {
      if (typeof data.detail === "string") return data.detail;
      if (Array.isArray(data.detail)) {
        const first = data.detail[0] as { msg?: string; loc?: unknown[] } | undefined;
        if (first?.msg) {
          const location = Array.isArray(first.loc)
            ? first.loc.filter((part) => part !== "body").join(".")
            : "";
          return location ? `${location}: ${first.msg}` : first.msg;
        }
      }
      if (typeof data.message === "string") return data.message;
    }
    if (error.response.status === 401) {
      return "Your session may have expired. Please sign in again.";
    }
    if (error.response.status === 503) {
      return "This feature needs a database connection. Check the backend configuration.";
    }
    return `Request failed with status ${error.response.status}.`;
  }
  if (error instanceof Error) return error.message;
  return "Something went wrong. Please try again.";
}

export function getErrorStatus(error: unknown): number | undefined {
  return axios.isAxiosError(error) ? error.response?.status : undefined;
}
