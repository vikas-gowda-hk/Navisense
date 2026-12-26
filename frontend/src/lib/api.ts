import axios, { AxiosError } from "axios";
import type { StringKey, Translate } from "../context/I18n";
import { strings } from "./strings";

const TOKEN_KEY = "navisense.token";
export const API_BASE: string = import.meta.env.VITE_API_URL ?? "";
export const api = axios.create({ baseURL: `${API_BASE}/api`, timeout: 25_000 });

let memoryToken: string | null = null; // used when the browser blocks storage
export function getToken(): string | null {
  try { return localStorage.getItem(TOKEN_KEY) ?? memoryToken; } catch { return memoryToken; }
}
export function setToken(token: string | null): void {
  memoryToken = token;
  try { if (token) localStorage.setItem(TOKEN_KEY, token); else localStorage.removeItem(TOKEN_KEY); } catch { /* keep it in memory */ }
}

api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

let onSessionEnd = () => {};
export function setSessionEndHandler(handler: () => void): void { onSessionEnd = handler; }
api.interceptors.response.use(undefined, (error: AxiosError<{ code?: string }>) => {
  if (error.response?.data?.code === "invalid_token" && getToken()) { setToken(null); onSessionEnd(); }
  return Promise.reject(error);
});

export const get = async <T,>(url: string, params?: object): Promise<T> => (await api.get<T>(url, { params })).data;

interface ApiProblem { code: string; message: string; fields?: { field: string; message: string }[] }

/** A message people can act on, in their language when we have one. */
export function errorText(error: unknown, t: Translate): string {
  if (!axios.isAxiosError(error)) return t("err_unknown");
  if (!error.response) return t("err_offline");
  const data = error.response.data as ApiProblem | undefined;
  if (!data?.code) return error.response.status >= 500 ? t("err_server") : t("err_unknown");
  if (data.code === "invalid_input" && data.fields?.length) return data.fields.map((f) => f.message).join(". ");
  const key = `err_${data.code}`;
  return key in strings ? t(key as StringKey) : data.message;
}
