import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, setUnauthorizedHandler } from "../api/client";
import type { PublicConfig, SessionInfo, User } from "../api/types";

interface AuthValue {
  user: User | null;
  config: PublicConfig | null;
  ready: boolean;
  sessionExpired: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshConfig: () => Promise<void>;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [config, setConfig] = useState<PublicConfig | null>(null);
  const [ready, setReady] = useState(false);
  const [sessionExpired, setSessionExpired] = useState(false);

  const refreshConfig = useCallback(async () => {
    try {
      setConfig(await api<PublicConfig>("/config"));
    } catch {
      /* la configuration publique est facultative pour l'affichage */
    }
  }, []);

  useEffect(() => {
    let alive = true;
    (async () => {
      await refreshConfig();
      try {
        const s = await api<SessionInfo>("/auth/me", { skipAuthRedirect: true });
        if (alive) setUser(s.user);
      } catch {
        if (alive) setUser(null);
      } finally {
        if (alive) setReady(true);
      }
    })();
    return () => {
      alive = false;
    };
  }, [refreshConfig]);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser((u) => {
        if (u) setSessionExpired(true);
        return null;
      });
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const s = await api<SessionInfo>("/auth/login", { method: "POST", body: { email, password }, skipAuthRedirect: true });
    setSessionExpired(false);
    setUser(s.user);
  }, []);
  const register = useCallback(async (email: string, password: string) => {
    const s = await api<SessionInfo>("/auth/register", { method: "POST", body: { email, password }, skipAuthRedirect: true });
    setSessionExpired(false);
    setUser(s.user);
  }, []);
  const logout = useCallback(async () => {
    try {
      await api("/auth/logout", { method: "POST", skipAuthRedirect: true });
    } finally {
      setUser(null);
      setSessionExpired(false);
    }
  }, []);

  const value = useMemo(
    () => ({ user, config, ready, sessionExpired, login, register, logout, refreshConfig }),
    [user, config, ready, sessionExpired, login, register, logout, refreshConfig],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth doit être utilisé dans <AuthProvider>");
  return ctx;
}
