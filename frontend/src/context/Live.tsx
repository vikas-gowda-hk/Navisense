import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { API_BASE, getToken } from "../lib/api";
import type { Advice, LiveVehicle, Notice, SimState } from "../lib/types";
import { speak } from "../lib/voice";
import { useAuth } from "./Auth";
import { useI18n } from "./I18n";

interface LiveValue {
  connected: boolean; vehicles: LiveVehicle[]; advice: Record<string, Advice>; simulation: SimState | null;
  toasts: Notice[]; dismiss: (id: number) => void;
}
const LiveContext = createContext<LiveValue | null>(null);

/** Which cached pages must be loaded again when the server says something changed. */
const AFFECTED: Record<string, string[]> = {
  wildlife: ["wildlife", "dashboard", "admin"], traffic: ["traffic", "dashboard", "admin"], reports: ["reports", "dashboard", "admin"],
  weather: ["weather", "dashboard"], emergency: ["emergency", "admin"],
  all: ["wildlife", "traffic", "reports", "weather", "dashboard", "ghats", "admin", "emergency"],
};

function socketUrl(): string {
  const base = API_BASE || window.location.origin;
  return `${base.replace(/^http/, "ws")}/ws`;
}

export function LiveProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const { lang } = useI18n();
  const queries = useQueryClient();
  const langRef = useRef(lang);
  langRef.current = lang;
  const [connected, setConnected] = useState(false);
  const [vehicles, setVehicles] = useState<LiveVehicle[]>([]);
  const [advice, setAdvice] = useState<Record<string, Advice>>({});
  const [simulation, setSimulation] = useState<SimState | null>(null);
  const [toasts, setToasts] = useState<Notice[]>([]);
  const dismiss = useCallback((id: number) => setToasts((list) => list.filter((n) => n.id !== id)), []);

  useEffect(() => {
    let socket: WebSocket | undefined, retry: number | undefined, ping: number | undefined, wait = 1000, closed = false;

    const receive = (event: MessageEvent<string>) => {
      const message = JSON.parse(event.data);
      if (message.type === "vehicles") { setVehicles(message.vehicles); setAdvice(message.advice); }
      else if (message.type === "simulation") setSimulation(message.state);
      else if (message.type === "changed") {
        const keys = AFFECTED[message.what] ?? [];
        void queries.invalidateQueries({ predicate: (q) => keys.includes(String(q.queryKey[0])) });
      } else if (message.type === "notification") {
        const notice = message.notification as Notice;
        // The emergency page already shows SOS events. A pop-up there would cover the button that calls 112.
        if (notice.category !== "emergency") setToasts((list) => [notice, ...list].slice(0, 3));
        window.setTimeout(() => dismiss(notice.id), notice.severity === "critical" ? 15_000 : 8000);
        void queries.invalidateQueries({ queryKey: ["notifications"] });
        const say = langRef.current;
        if (message.channels.voice && (notice.severity === "critical" || notice.severity === "warning")) speak(notice.body, say);
        if (message.channels.browser && document.hidden && "Notification" in window && Notification.permission === "granted") {
          try { new Notification(notice.title[say], { body: notice.body[say], icon: "/icon.svg", tag: String(notice.id) }); }
          catch { /* some phones only allow this from a service worker */ }
        }
      }
    };
    const connect = () => {
      socket = new WebSocket(socketUrl());
      socket.onopen = () => {
        socket?.send(JSON.stringify({ token: getToken() }));
        setConnected(true);
        wait = 1000;
        ping = window.setInterval(() => socket?.readyState === WebSocket.OPEN && socket.send("ping"), 25_000);
      };
      socket.onmessage = receive;
      socket.onclose = () => {
        setConnected(false);
        window.clearInterval(ping);
        if (!closed) { retry = window.setTimeout(connect, wait); wait = Math.min(wait * 2, 30_000); }
      };
    };
    connect();
    return () => { closed = true; window.clearTimeout(retry); window.clearInterval(ping); socket?.close(); };
  }, [user?.id, queries, dismiss]);

  const value = useMemo(() => ({ connected, vehicles, advice, simulation, toasts, dismiss }),
    [connected, vehicles, advice, simulation, toasts, dismiss]);
  return <LiveContext.Provider value={value}>{children}</LiveContext.Provider>;
}

export function useLive(): LiveValue {
  const value = useContext(LiveContext);
  if (!value) throw new Error("useLive needs LiveProvider");
  return value;
}
