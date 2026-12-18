import axios from "axios";

export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export const api = axios.create({
  baseURL: API_URL,
});

export function authHeaders(token: string) {
  return { headers: { Authorization: `Bearer ${token}` } };
}

export function getApiErrorMessage(err: unknown, fallback = "Request failed."): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (Array.isArray(detail)) {
      return detail
        .map((d: { msg?: string }) => (d.msg ? d.msg.replace(/^Value error, /, "") : ""))
        .filter(Boolean)
        .join(" · ") || fallback;
    }
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
  }
  return fallback;
}
