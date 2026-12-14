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

import {
  apiAuthMe,
  apiLogout,
  apiSessionStatus,
  setUnauthorizedHandler,
} from "../lib/api";
import type { UserPublic } from "../types/api";

const TOKEN_STORAGE_KEY = "turnosmed-access-token";
const USER_STORAGE_KEY = "turnosmed-user";

export type DraftAutosaveCallback = () => Promise<boolean>;

interface AuthContextValue {
  token: string | null;
  user: UserPublic | null;
  bootstrapping: boolean;
  timeoutMinutes: number;
  warningMinutes: number;
  sessionNotice: string | null;
  clearSessionNotice: () => void;
  establishSession: (params: {
    accessToken: string;
    user: UserPublic;
    timeoutMinutes?: number | null;
    warningMinutes?: number | null;
  }) => void;
  keepSessionAlive: () => Promise<void>;
  logout: (reason?: string) => Promise<void>;
  registerDraftAutosave: (fn: DraftAutosaveCallback | null) => void;
  simulateDemoWarning: () => void;
  simulateDemoTimeout: () => Promise<void>;
}

interface SessionTimerContextValue {
  remainingSeconds: number | null;
  warningActive: boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);
const SessionTimerContext = createContext<SessionTimerContextValue>({
  remainingSeconds: null,
  warningActive: false,
});

function readStoredToken(): string | null {
  try {
    return window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

function readStoredUser(): UserPublic | null {
  try {
    const raw = window.sessionStorage.getItem(USER_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as UserPublic) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(readStoredToken);
  const [user, setUser] = useState<UserPublic | null>(readStoredUser);
  const [bootstrapping, setBootstrapping] = useState<boolean>(
    () => Boolean(readStoredToken()) && !readStoredUser()
  );
  const [timeoutMinutes, setTimeoutMinutes] = useState(30);
  const [warningMinutes, setWarningMinutes] = useState(28);
  const [remainingSeconds, setRemainingSeconds] = useState<number | null>(null);
  const [warningActive, setWarningActive] = useState(false);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);

  const draftAutosaveRef = useRef<DraftAutosaveCallback | null>(null);
  const handlingTimeoutRef = useRef(false);

  const clearLocalAuth = useCallback((notice?: string) => {
    setToken(null);
    setUser(null);
    setRemainingSeconds(null);
    setWarningActive(false);
    if (notice) setSessionNotice(notice);
    try {
      window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
      window.sessionStorage.removeItem(USER_STORAGE_KEY);
    } catch {
      // Ignore
    }
  }, []);

  const establishSession = useCallback(
    (params: {
      accessToken: string;
      user: UserPublic;
      timeoutMinutes?: number | null;
      warningMinutes?: number | null;
    }) => {
      const tMin = params.timeoutMinutes ?? 30;
      const wMin = params.warningMinutes ?? Math.max(tMin - 2, 1);
      setToken(params.accessToken);
      setUser(params.user);
      setTimeoutMinutes(tMin);
      setWarningMinutes(wMin);
      setRemainingSeconds(tMin * 60);
      setWarningActive(false);
      setSessionNotice(null);
      handlingTimeoutRef.current = false;
      try {
        window.sessionStorage.setItem(TOKEN_STORAGE_KEY, params.accessToken);
        window.sessionStorage.setItem(USER_STORAGE_KEY, JSON.stringify(params.user));
      } catch {
        // Ignore
      }
    },
    []
  );

  const registerDraftAutosave = useCallback((fn: DraftAutosaveCallback | null) => {
    draftAutosaveRef.current = fn;
  }, []);

  const logout = useCallback(
    async (reason?: string) => {
      const currentToken = token;
      if (currentToken) {
        try {
          await apiLogout(currentToken);
        } catch {
          // Ignore errors when session already expired
        }
      }
      clearLocalAuth(
        reason ?? "Sesión cerrada correctamente. Si reingresás hoy no necesitarás repetir el 2FA."
      );
    },
    [token, clearLocalAuth]
  );

  const handleAutoTimeout = useCallback(async () => {
    if (handlingTimeoutRef.current) return;
    handlingTimeoutRef.current = true;

    let draftSaved = false;
    if (draftAutosaveRef.current) {
      try {
        draftSaved = await draftAutosaveRef.current();
      } catch {
        draftSaved = false;
      }
    }

    if (!draftSaved && token) {
      try {
        await apiLogout(token);
      } catch {
        // Already expired server-side
      }
    }

    clearLocalAuth(
      draftSaved
        ? "Tu sesión se cerró por inactividad (30 min). Tu evolución en curso se guardó automáticamente como BORRADOR_PENDIENTE (H-01); reingresá hoy sin repetir 2FA para retomarla."
        : "Tu sesión se cerró automáticamente tras 30 minutos de inactividad. Al reingresar hoy no necesitás repetir el código 2FA."
    );
    handlingTimeoutRef.current = false;
  }, [token, clearLocalAuth]);

  const keepSessionAlive = useCallback(async () => {
    if (!token) return;
    try {
      const me = await apiAuthMe(token);
      setUser(me);
      setRemainingSeconds(timeoutMinutes * 60);
      setWarningActive(false);
    } catch {
      await handleAutoTimeout();
    }
  }, [token, timeoutMinutes, handleAutoTimeout]);

  // Verify stored token on initial mount
  useEffect(() => {
    if (!token) {
      setBootstrapping(false);
      return;
    }
    let cancelled = false;
    apiAuthMe(token)
      .then((me) => {
        if (!cancelled) {
          setUser(me);
          setRemainingSeconds(timeoutMinutes * 60);
        }
      })
      .catch(() => {
        if (!cancelled) {
          clearLocalAuth("Tu sesión anterior expiró. Iniciá sesión nuevamente.");
        }
      })
      .finally(() => {
        if (!cancelled) setBootstrapping(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Wire global 401 handler
  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (token) {
        void handleAutoTimeout();
      }
    });
    return () => setUnauthorizedHandler(null);
  }, [token, handleAutoTimeout]);

  // Passive server poll every 20s (does NOT reset ultima_actividad) + 1s local tick
  useEffect(() => {
    if (!token) return;

    const syncStatus = async () => {
      try {
        const status = await apiSessionStatus(token);
        setTimeoutMinutes(status.timeout_minutes);
        setWarningMinutes(status.warning_minutes);
        setRemainingSeconds(status.remaining_seconds);
        setWarningActive(status.warning_active);
        if (status.remaining_seconds <= 0) {
          void handleAutoTimeout();
        }
      } catch {
        // 401 means session expired on server -> trigger H-01 timeout handler
        void handleAutoTimeout();
      }
    };

    void syncStatus();
    const pollId = window.setInterval(() => void syncStatus(), 20_000);
    const tickId = window.setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev === null) return null;
        const next = Math.max(0, prev - 1);
        const warningThreshold = Math.max(1, (timeoutMinutes - warningMinutes) * 60);
        if (next <= warningThreshold && next > 0) {
          setWarningActive(true);
        }
        if (next === 0) {
          void handleAutoTimeout();
        }
        return next;
      });
    }, 1000);

    return () => {
      window.clearInterval(pollId);
      window.clearInterval(tickId);
    };
  }, [token, timeoutMinutes, warningMinutes, handleAutoTimeout]);

  const clearSessionNotice = useCallback(() => setSessionNotice(null), []);
  const simulateDemoWarning = useCallback(() => {
    setRemainingSeconds(120);
    setWarningActive(true);
  }, []);

  const authValue = useMemo<AuthContextValue>(
    () => ({
      token,
      user,
      bootstrapping,
      timeoutMinutes,
      warningMinutes,
      sessionNotice,
      clearSessionNotice,
      establishSession,
      keepSessionAlive,
      logout,
      registerDraftAutosave,
      simulateDemoWarning,
      simulateDemoTimeout: handleAutoTimeout,
    }),
    [
      token,
      user,
      bootstrapping,
      timeoutMinutes,
      warningMinutes,
      sessionNotice,
      clearSessionNotice,
      establishSession,
      keepSessionAlive,
      logout,
      registerDraftAutosave,
      simulateDemoWarning,
      handleAutoTimeout,
    ]
  );

  const timerValue = useMemo<SessionTimerContextValue>(
    () => ({
      remainingSeconds,
      warningActive,
    }),
    [remainingSeconds, warningActive]
  );

  return (
    <AuthContext.Provider value={authValue}>
      <SessionTimerContext.Provider value={timerValue}>
        {children}
      </SessionTimerContext.Provider>
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth debe usarse dentro de AuthProvider");
  }
  return ctx;
}

export function useSessionTimer(): SessionTimerContextValue {
  return useContext(SessionTimerContext);
}
