import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { parseIsoYearMonth } from "../components/MonthCalendar";
import { useAuth } from "./AuthContext";
import { apiSchedulingCalendarSummary } from "../lib/api";
import { todayIsoDate } from "../lib/format";
import type { CalendarDaySummary } from "../types/api";

interface AgendaCalendarContextValue {
  selectedDate: string;
  setSelectedDate: (isoDate: string) => void;
  selectedProfId: string;
  setSelectedProfId: (profId: string) => void;
  viewYear: number;
  viewMonth: number;
  setViewYearMonth: (year: number, month: number) => void;
  daySummaries: Record<string, CalendarDaySummary>;
  loadingMonth: boolean;
  refreshCalendar: () => void;
}

const AgendaCalendarContext = createContext<AgendaCalendarContextValue | null>(null);

export function AgendaCalendarProvider({ children }: { children: ReactNode }) {
  const { token, user } = useAuth();
  const initialDate = todayIsoDate();
  const initialYM = parseIsoYearMonth(initialDate);

  const [selectedDate, setSelectedDateState] = useState<string>(initialDate);
  const [selectedProfId, setSelectedProfId] = useState<string>("");
  const [viewYear, setViewYear] = useState<number>(initialYM.year);
  const [viewMonth, setViewMonth] = useState<number>(initialYM.month);
  const [daySummaries, setDaySummaries] = useState<Record<string, CalendarDaySummary>>({});
  const [loadingMonth, setLoadingMonth] = useState<boolean>(false);
  const [reloadTick, setReloadTick] = useState<number>(0);

  const setSelectedDate = useCallback((isoDate: string) => {
    setSelectedDateState(isoDate);
    if (/^\d{4}-\d{2}-\d{2}$/.test(isoDate)) {
      const parsed = parseIsoYearMonth(isoDate);
      setViewYear(parsed.year);
      setViewMonth(parsed.month);
    }
  }, []);

  const setViewYearMonth = useCallback((year: number, month: number) => {
    setViewYear(year);
    setViewMonth(month);
  }, []);

  const refreshCalendar = useCallback(() => {
    setReloadTick((t) => t + 1);
  }, []);

  // Only RECEPCIONISTA and MEDICO can load scheduling calendar summary (CA-03: ADMIN -> 403)
  const canLoadOperationalCalendar = Boolean(
    token && user && (user.rol === "MEDICO" || user.rol === "RECEPCIONISTA")
  );
  const effectiveProfId =
    user?.rol === "MEDICO" ? user.id_usuario : selectedProfId || undefined;

  useEffect(() => {
    if (!canLoadOperationalCalendar || !token) {
      setDaySummaries({});
      return;
    }

    let cancelled = false;
    setLoadingMonth(true);
    apiSchedulingCalendarSummary(token, {
      year: viewYear,
      month: viewMonth,
      id_profesional: effectiveProfId,
    })
      .then((res) => {
        if (cancelled) return;
        const map: Record<string, CalendarDaySummary> = {};
        for (const day of res.days) {
          map[day.fecha] = day;
        }
        setDaySummaries(map);
      })
      .catch(() => {
        if (!cancelled) {
          setDaySummaries({});
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoadingMonth(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [canLoadOperationalCalendar, token, viewYear, viewMonth, effectiveProfId, reloadTick]);

  const value = useMemo<AgendaCalendarContextValue>(
    () => ({
      selectedDate,
      setSelectedDate,
      selectedProfId,
      setSelectedProfId,
      viewYear,
      viewMonth,
      setViewYearMonth,
      daySummaries,
      loadingMonth,
      refreshCalendar,
    }),
    [
      selectedDate,
      setSelectedDate,
      selectedProfId,
      viewYear,
      viewMonth,
      setViewYearMonth,
      daySummaries,
      loadingMonth,
      refreshCalendar,
    ]
  );

  return (
    <AgendaCalendarContext.Provider value={value}>
      {children}
    </AgendaCalendarContext.Provider>
  );
}

export function useOptionalAgendaCalendar(): AgendaCalendarContextValue | null {
  return useContext(AgendaCalendarContext);
}
