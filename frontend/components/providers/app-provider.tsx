"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { apiFetch, ApiError } from "@/lib/api";
import type { PaceMode, ProfilePayload, ThemeMode } from "@/lib/types";

interface ToastState {
  id: number;
  message: string;
  tone: "info" | "success" | "error";
}

interface AppContextValue {
  token: string | null;
  user: ProfilePayload | null;
  status: "loading" | "ready" | "guest" | "error";
  bootError: string;
  theme: ThemeMode;
  setTheme: (theme: ThemeMode) => void;
  textScale: number;
  setTextScale: (scale: number) => void;
  paceMode: PaceMode;
  setPaceMode: (mode: PaceMode) => void;
  request: <T>(path: string, options?: RequestInit) => Promise<T>;
  refreshUser: () => Promise<void>;
  retryBoot: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    password: string;
    display_name: string;
    accept_privacy: boolean;
    accept_terms: boolean;
    accept_refund: boolean;
  }) => Promise<void>;
  anonymousLogin: () => Promise<void>;
  localLogin: (handle: string, password: string) => Promise<void>;
  localRegister: (payload: {
    handle: string;
    password: string;
    display_name: string;
    accept_privacy: boolean;
    accept_terms: boolean;
    accept_refund: boolean;
  }) => Promise<void>;
  upgradeAccount: (payload: {
    email: string;
    password: string;
    display_name?: string;
    accept_privacy: boolean;
    accept_terms: boolean;
    accept_refund: boolean;
  }) => Promise<void>;
  logout: () => void;
  deleteAccount: () => Promise<void>;
  requestEmailVerification: () => Promise<{ sent: boolean; dev_code?: string }>;
  confirmEmailVerification: (code: string) => Promise<void>;
  showToast: (message: string, tone?: ToastState["tone"]) => void;
  online: boolean;
}

const AppContext = createContext<AppContextValue | null>(null);

const TOKEN_KEY = "shuaxue_token";
const THEME_KEY = "shuaxue_theme";
const SCALE_KEY = "shuaxue_text_scale";
const PACE_KEY = "shuaxue_pace";

function resolveDark(theme: ThemeMode): boolean {
  if (theme === "dark") return true;
  if (theme === "light") return false;
  if (typeof window === "undefined") return false;
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<ProfilePayload | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "guest" | "error">("loading");
  const [bootError, setBootError] = useState("");
  const [theme, setThemeState] = useState<ThemeMode>("system");
  const [textScale, setTextScaleState] = useState(100);
  const [paceMode, setPaceModeState] = useState<PaceMode>("normal");
  const [toast, setToast] = useState<ToastState | null>(null);
  const [online, setOnline] = useState(true);
  const bootStarted = useRef(false);
  const toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const applyUser = useCallback((next: ProfilePayload) => {
    setUser(next);
    const storedTheme = localStorage.getItem(THEME_KEY) as ThemeMode | null;
    const storedScale = Number(localStorage.getItem(SCALE_KEY) || 0);
    const storedPace = localStorage.getItem(PACE_KEY) as PaceMode | null;
    setThemeState(storedTheme || next.preferences.theme || "system");
    setTextScaleState(storedScale >= 85 && storedScale <= 130 ? storedScale : next.profile.text_scale || 100);
    setPaceModeState(storedPace || next.profile.pace_mode || "normal");
  }, []);

  const bootstrap = useCallback(async () => {
    setStatus("loading");
    setBootError("");
    const stored = typeof window !== "undefined" ? localStorage.getItem(TOKEN_KEY) : null;
    if (stored) {
      try {
        const me = await apiFetch<ProfilePayload>("/auth/me", {}, stored);
        setToken(stored);
        applyUser(me);
        setStatus("ready");
        return;
      } catch {
        localStorage.removeItem(TOKEN_KEY);
      }
    }
    setToken(null);
    setUser(null);
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 6000);
      const auto = await apiFetch<{ access_token: string; user: ProfilePayload }>("/auth/local-auto", {
        method: "POST",
        signal: controller.signal,
      }).finally(() => clearTimeout(timer));
      localStorage.setItem(TOKEN_KEY, auto.access_token);
      setToken(auto.access_token);
      applyUser(auto.user);
      setStatus("ready");
      return;
    } catch {
      setStatus("guest");
    }
  }, [applyUser]);

  // boot watchdog: never leave the UI on the loading screen forever
  useEffect(() => {
    const timer = setTimeout(() => {
      setStatus((current) => (current === "loading" ? "guest" : current));
    }, 5000);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (bootStarted.current) return;
    bootStarted.current = true;
    void bootstrap();
  }, [bootstrap]);

  useEffect(() => {
    const dark = resolveDark(theme);
    document.documentElement.classList.toggle("dark", dark);
    document.documentElement.style.colorScheme = dark ? "dark" : "light";
    if (theme !== "system") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const listener = () => {
      document.documentElement.classList.toggle("dark", media.matches);
      document.documentElement.style.colorScheme = media.matches ? "dark" : "light";
    };
    media.addEventListener("change", listener);
    return () => media.removeEventListener("change", listener);
  }, [theme]);

  useEffect(() => {
    document.documentElement.style.fontSize = `${Math.round(16 * (textScale / 100))}px`;
    localStorage.setItem(SCALE_KEY, String(textScale));
  }, [textScale]);

  useEffect(() => {
    localStorage.setItem(PACE_KEY, paceMode);
  }, [paceMode]);

  useEffect(() => {
    setOnline(navigator.onLine);
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);

  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !("serviceWorker" in navigator)) return;
    const register = () => {
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    };
    window.addEventListener("load", register);
    return () => window.removeEventListener("load", register);
  }, []);

  const showToast = useCallback((message: string, tone: ToastState["tone"] = "info") => {
    if (toastTimer.current) clearTimeout(toastTimer.current);
    const id = Date.now();
    setToast({ id, message, tone });
    toastTimer.current = setTimeout(() => setToast((current) => (current?.id === id ? null : current)), 3200);
  }, []);

  const request = useCallback(
    async <T,>(path: string, options: RequestInit = {}): Promise<T> => {
      if (!token) throw new ApiError(401, "正在准备账户，请稍候");
      try {
        return await apiFetch<T>(path, options, token);
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          localStorage.removeItem(TOKEN_KEY);
          setToken(null);
          void bootstrap();
        }
        throw error;
      }
    },
    [token, bootstrap],
  );

  const refreshUser = useCallback(async () => {
    if (!token) return;
    const me = await apiFetch<ProfilePayload>("/auth/me", {}, token);
    applyUser(me);
  }, [token, applyUser]);

  const adoptAuth = useCallback(
    (auth: { access_token: string; user: ProfilePayload }) => {
      localStorage.setItem(TOKEN_KEY, auth.access_token);
      setToken(auth.access_token);
      applyUser(auth.user);
      setStatus("ready");
    },
    [applyUser],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const auth = await apiFetch<{ access_token: string; user: ProfilePayload }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      adoptAuth(auth);
    },
    [adoptAuth],
  );

  const register = useCallback(
    async (payload: {
      email: string;
      password: string;
      display_name: string;
      accept_privacy: boolean;
      accept_terms: boolean;
      accept_refund: boolean;
    }) => {
      const auth = await apiFetch<{ access_token: string; user: ProfilePayload }>("/auth/register", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      adoptAuth(auth);
    },
    [adoptAuth],
  );

  const anonymousLogin = useCallback(async () => {
    const auth = await apiFetch<{ access_token: string; user: ProfilePayload }>("/auth/anonymous", {
      method: "POST",
    });
    adoptAuth(auth);
  }, [adoptAuth]);

  const localLogin = useCallback(
    async (handle: string, password: string) => {
      const auth = await apiFetch<{ access_token: string; user: ProfilePayload }>("/auth/local/login", {
        method: "POST",
        body: JSON.stringify({ handle, password }),
      });
      adoptAuth(auth);
    },
    [adoptAuth],
  );

  const localRegister = useCallback(
    async (payload: {
      handle: string;
      password: string;
      display_name: string;
      accept_privacy: boolean;
      accept_terms: boolean;
      accept_refund: boolean;
    }) => {
      const auth = await apiFetch<{ access_token: string; user: ProfilePayload }>("/auth/local/register", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      adoptAuth(auth);
    },
    [adoptAuth],
  );

  const upgradeAccount = useCallback(
    async (payload: {
      email: string;
      password: string;
      display_name?: string;
      accept_privacy: boolean;
      accept_terms: boolean;
      accept_refund: boolean;
    }) => {
      if (!token) throw new ApiError(401, "需要登录");
      const result = await apiFetch<{ user: ProfilePayload }>(
        "/auth/upgrade",
        { method: "POST", body: JSON.stringify(payload) },
        token,
      );
      applyUser(result.user);
      setStatus("ready");
    },
    [token, applyUser],
  );

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setUser(null);
    setStatus("guest");
  }, []);

  const deleteAccount = useCallback(async () => {
    if (!token) return;
    await apiFetch("/auth/me", { method: "DELETE" }, token);
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setUser(null);
    setStatus("guest");
  }, [token]);

  const requestEmailVerification = useCallback(async () => {
    if (!token) throw new ApiError(401, "需要登录");
    return await apiFetch<{ sent: boolean; dev_code?: string }>("/auth/verify/request", { method: "POST" }, token);
  }, [token]);

  const confirmEmailVerification = useCallback(
    async (code: string) => {
      if (!token) throw new ApiError(401, "需要登录");
      await apiFetch("/auth/verify/confirm", { method: "POST", body: JSON.stringify({ code }) }, token);
      await refreshUser();
    },
    [token, refreshUser],
  );

  const retryBoot = useCallback(async () => {
    await bootstrap();
  }, [bootstrap]);

  const setTheme = useCallback(
    (next: ThemeMode) => {
      setThemeState(next);
      localStorage.setItem(THEME_KEY, next);
      if (token) {
        void apiFetch("/auth/preferences", { method: "PUT", body: JSON.stringify({ theme: next }) }, token).catch(
          () => undefined,
        );
      }
    },
    [token],
  );

  const setTextScale = useCallback(
    (next: number) => {
      setTextScaleState(next);
      if (token) {
        void apiFetch("/auth/me", { method: "PATCH", body: JSON.stringify({ text_scale: next }) }, token).catch(
          () => undefined,
        );
      }
    },
    [token],
  );

  const setPaceMode = useCallback(
    (next: PaceMode) => {
      setPaceModeState(next);
      localStorage.setItem(PACE_KEY, next);
      if (token) {
        void apiFetch("/auth/me", { method: "PATCH", body: JSON.stringify({ pace_mode: next }) }, token).catch(
          () => undefined,
        );
      }
    },
    [token],
  );

  const value = useMemo<AppContextValue>(
    () => ({
      token,
      user,
      status,
      bootError,
      theme,
      setTheme,
      textScale,
      setTextScale,
      paceMode,
      setPaceMode,
      request,
      refreshUser,
      retryBoot,
      login,
      register,
      anonymousLogin,
      localLogin,
      localRegister,
      upgradeAccount,
      logout,
      deleteAccount,
      requestEmailVerification,
      confirmEmailVerification,
      showToast,
      online,
    }),
    [
      token,
      user,
      status,
      bootError,
      theme,
      setTheme,
      textScale,
      setTextScale,
      paceMode,
      setPaceMode,
      request,
      refreshUser,
      retryBoot,
      login,
      register,
      anonymousLogin,
      localLogin,
      localRegister,
      upgradeAccount,
      logout,
      deleteAccount,
      requestEmailVerification,
      confirmEmailVerification,
      showToast,
      online,
    ],
  );

  return (
    <AppContext.Provider value={value}>
      {children}
      {toast ? (
        <div className="pointer-events-none fixed bottom-24 left-1/2 z-[80] -translate-x-1/2 px-4">
          <div
            className={`animate-float-in rounded-full px-4 py-2.5 text-sm font-medium shadow-lift ${
              toast.tone === "error"
                ? "bg-danger text-white"
                : toast.tone === "success"
                  ? "bg-success text-white"
                  : "bg-ink text-surface"
            }`}
            role="status"
          >
            {toast.message}
          </div>
        </div>
      ) : null}
    </AppContext.Provider>
  );
}

export function useApp(): AppContextValue {
  const context = useContext(AppContext);
  if (!context) throw new Error("useApp must be used inside AppProvider");
  return context;
}
