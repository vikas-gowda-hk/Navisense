import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, get, getToken, setSessionEndHandler, setToken } from "../lib/api";
import type { User } from "../lib/types";
import { useI18n } from "./I18n";

interface AuthValue {
  user: User | null; loading: boolean; setUser: (user: User) => void;
  signIn: (session: { token: string; user: User }) => void; signOut: () => Promise<void>;
}
const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(() => getToken() !== null);
  const queries = useQueryClient();
  const { setLang } = useI18n();

  const forget = useCallback(() => { setToken(null); setUser(null); queries.clear(); }, [queries]);
  useEffect(() => {
    setSessionEndHandler(forget);
    if (getToken()) get<User>("/users/me").then(setUser).catch(() => undefined).finally(() => setLoading(false));
  }, [forget]);

  const value = useMemo<AuthValue>(() => ({
    user, loading, setUser,
    signIn: ({ token, user: next }) => { queries.clear(); setToken(token); setUser(next); setLang(next.language); },
    signOut: async () => { await api.post("/auth/logout").catch(() => undefined); forget(); },
  }), [user, loading, forget, queries, setLang]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth needs AuthProvider");
  return value;
}
