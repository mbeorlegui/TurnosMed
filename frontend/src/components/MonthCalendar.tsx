import { ChevronLeft, ChevronRight } from "lucide-react";

import { todayIsoDate } from "../lib/format";

export interface CalendarDayVisualInfo {
  occupied?: number;
  free?: number;
  hasSchedule?: boolean;
  blocked?: boolean;
  special?: boolean;
}

interface MonthCalendarProps {
  selectedDate: string;
  viewYear: number;
  viewMonth: number; // 1..12
  onChangeMonth: (year: number, month: number) => void;
  onSelectDate: (isoDate: string) => void;
  dayInfoMap: Record<string, CalendarDayVisualInfo>;
  mode?: "operational" | "public";
  minDate?: string;
  compact?: boolean;
  loading?: boolean;
  title?: string;
}

const MONTH_NAMES_ES = [
  "Enero",
  "Febrero",
  "Marzo",
  "Abril",
  "Mayo",
  "Junio",
  "Julio",
  "Agosto",
  "Septiembre",
  "Octubre",
  "Noviembre",
  "Diciembre",
];

const WEEKDAY_HEADERS = ["Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"];

function pad2(n: number): string {
  return String(n).padStart(2, "0");
}

export function buildIsoDate(year: number, month: number, day: number): string {
  return `${year}-${pad2(month)}-${pad2(day)}`;
}

export function parseIsoYearMonth(isoDate: string): { year: number; month: number } {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate);
  if (!m) {
    const now = new Date();
    return { year: now.getFullYear(), month: now.getMonth() + 1 };
  }
  return { year: Number(m[1]), month: Number(m[2]) };
}

export function MonthCalendar({
  selectedDate,
  viewYear,
  viewMonth,
  onChangeMonth,
  onSelectDate,
  dayInfoMap,
  mode = "operational",
  minDate,
  compact = false,
  loading = false,
  title,
}: MonthCalendarProps) {
  const today = todayIsoDate();
  const daysInMonth = new Date(viewYear, viewMonth, 0).getDate();
  // Monday-first offset: JS getDay() returns 0=Sun..6=Sat -> convert to 0=Mon..6=Sun
  const firstJsDay = new Date(viewYear, viewMonth - 1, 1).getDay();
  const leadingBlanks = (firstJsDay + 6) % 7;

  const handlePrevMonth = () => {
    if (viewMonth === 1) {
      onChangeMonth(viewYear - 1, 12);
    } else {
      onChangeMonth(viewYear, viewMonth - 1);
    }
  };

  const handleNextMonth = () => {
    if (viewMonth === 12) {
      onChangeMonth(viewYear + 1, 1);
    } else {
      onChangeMonth(viewYear, viewMonth + 1);
    }
  };

  const handleJumpToday = () => {
    const parsed = parseIsoYearMonth(today);
    onChangeMonth(parsed.year, parsed.month);
    onSelectDate(today);
  };

  const cells: Array<{ day: number; iso: string } | null> = [];
  for (let i = 0; i < leadingBlanks; i += 1) {
    cells.push(null);
  }
  for (let day = 1; day <= daysInMonth; day += 1) {
    cells.push({ day, iso: buildIsoDate(viewYear, viewMonth, day) });
  }

  return (
    <div
      className={`rounded-xl border border-clinical-border bg-white dark:border-slate-800 dark:bg-slate-900/95 ${
        compact ? "p-2.5" : "p-3.5"
      }`}
    >
      {title && (
        <div className="mb-1.5 flex items-center justify-between">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
            {title}
          </span>
          {loading && (
            <span className="text-[10px] text-clinical-teal dark:text-teal-400">Actualizando...</span>
          )}
        </div>
      )}

      {/* Header: Month navigation */}
      <div className="flex items-center justify-between gap-1">
        <button
          type="button"
          onClick={handlePrevMonth}
          aria-label="Mes anterior"
          className="rounded-md p-1 text-slate-600 transition-colors hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
        >
          <ChevronLeft className="h-4 w-4" aria-hidden="true" />
        </button>

        <div className="flex items-center gap-1.5">
          <span
            className={`font-semibold capitalize text-slate-900 dark:text-slate-100 ${
              compact ? "text-xs" : "text-sm"
            }`}
          >
            {MONTH_NAMES_ES[viewMonth - 1]} {viewYear}
          </span>
          <button
            type="button"
            onClick={handleJumpToday}
            className="rounded border border-clinical-border px-1.5 py-0.5 text-[10px] font-semibold text-clinical-teal hover:bg-teal-50 dark:border-slate-700 dark:text-teal-300 dark:hover:bg-slate-800"
          >
            Hoy
          </button>
        </div>

        <button
          type="button"
          onClick={handleNextMonth}
          aria-label="Mes siguiente"
          className="rounded-md p-1 text-slate-600 transition-colors hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
        >
          <ChevronRight className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {/* Weekday headers */}
      <div className="mt-2 grid grid-cols-7 gap-0.5 text-center">
        {WEEKDAY_HEADERS.map((wd) => (
          <div
            key={wd}
            className="py-0.5 text-[10px] font-semibold uppercase text-slate-400 dark:text-slate-500"
          >
            {wd}
          </div>
        ))}
      </div>

      {/* Day cells */}
      <div className="mt-1 grid grid-cols-7 gap-1" role="grid" aria-label={`Calendario ${MONTH_NAMES_ES[viewMonth - 1]} ${viewYear}`}>
        {cells.map((cell, idx) => {
          if (!cell) {
            return <div key={`blank-${idx}`} aria-hidden="true" />;
          }

          const info = dayInfoMap[cell.iso];
          const occupied = info?.occupied ?? 0;
          const free = info?.free ?? 0;
          const blocked = Boolean(info?.blocked);
          const special = Boolean(info?.special);
          const isSelected = cell.iso === selectedDate;
          const isToday = cell.iso === today;
          const isDisabled = Boolean(minDate && cell.iso < minDate);

          let cellClasses =
            "border-transparent text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800";
          let statusParts: string[] = [];

          if (mode === "operational") {
            if (occupied > 0) statusParts.push(`${occupied} turno(s) ocupado(s)`);
            if (free > 0) statusParts.push(`${free} horario(s) libre(s)`);
            if (special) statusParts.push("horario especial");
            if (blocked) statusParts.push("con bloqueo de agenda");
            if (statusParts.length === 0) {
              statusParts = [info?.hasSchedule ? "sin horarios libres" : "sin agenda"];
            }

            if (isSelected) {
              cellClasses =
                "border-clinical-teal bg-clinical-teal font-bold text-white shadow-sm ring-2 ring-teal-400/50 dark:border-teal-500 dark:bg-teal-600 dark:text-white";
            } else if (blocked && free === 0) {
              cellClasses =
                "border-red-300/70 bg-red-50 font-semibold text-red-700 hover:bg-red-100 dark:border-red-800/80 dark:bg-red-950/50 dark:text-red-300 dark:hover:bg-red-950/80";
            } else if (occupied > 0) {
              cellClasses =
                "border-sky-300/80 bg-sky-100/90 font-semibold text-sky-900 hover:bg-sky-200/80 dark:border-sky-700/80 dark:bg-sky-950/75 dark:text-sky-100 dark:hover:bg-sky-900/80";
            } else if (free > 0) {
              cellClasses =
                "border-emerald-200 bg-emerald-50/90 font-medium text-emerald-800 hover:bg-emerald-100 dark:border-emerald-800/70 dark:bg-emerald-950/45 dark:text-emerald-200 dark:hover:bg-emerald-950/80";
            }
          } else {
            // Public mode: only anonymous free slots
            statusParts = free > 0 ? [`${free} horario(s) disponible(s)`] : ["sin horarios libres"];
            if (isDisabled) {
              cellClasses =
                "cursor-not-allowed border-transparent text-slate-300 dark:text-slate-700";
            } else if (isSelected) {
              cellClasses =
                "border-clinical-teal bg-clinical-teal font-bold text-white shadow-sm ring-2 ring-teal-400/50 dark:border-teal-500 dark:bg-teal-600";
            } else if (free > 0) {
              cellClasses =
                "border-emerald-300 bg-emerald-50 font-semibold text-emerald-900 hover:bg-emerald-100 dark:border-emerald-700/80 dark:bg-emerald-950/60 dark:text-emerald-200 dark:hover:bg-emerald-900/70";
            }
          }

          const tooltip = `${pad2(cell.day)}/${pad2(viewMonth)}/${viewYear}: ${statusParts.join(", ")}`;

          return (
            <button
              key={cell.iso}
              type="button"
              disabled={isDisabled}
              data-date={cell.iso}
              data-has-occupied={occupied > 0 ? "true" : "false"}
              data-has-free={free > 0 ? "true" : "false"}
              data-blocked={blocked ? "true" : "false"}
              data-special={special ? "true" : "false"}
              title={tooltip}
              aria-label={tooltip}
              aria-pressed={isSelected}
              onClick={() => onSelectDate(cell.iso)}
              className={`relative flex flex-col items-center justify-center rounded-lg border transition-colors ${
                compact ? "h-8 text-[11px]" : "h-9 text-xs"
              } ${cellClasses} ${
                isToday && !isSelected ? "ring-1 ring-clinical-teal/70 dark:ring-teal-400/70" : ""
              }`}
            >
              <span className="leading-none tabular-nums">{cell.day}</span>
              {/* Indicator dots */}
              {!isDisabled && (
                <span className="mt-0.5 flex h-1.5 items-center gap-0.5" aria-hidden="true">
                  {mode === "operational" && occupied > 0 && (
                    <span
                      className={`h-1 w-1 rounded-full ${
                        isSelected ? "bg-white" : "bg-sky-500 dark:bg-sky-400"
                      }`}
                    />
                  )}
                  {free > 0 && (
                    <span
                      className={`h-1 w-1 rounded-full ${
                        isSelected ? "bg-teal-200" : "bg-emerald-500 dark:bg-emerald-400"
                      }`}
                    />
                  )}
                  {mode === "operational" && special && (
                    <span
                      className={`h-1 w-1 rounded-full ${
                        isSelected ? "bg-amber-200" : "bg-amber-500 dark:bg-amber-400"
                      }`}
                    />
                  )}
                  {mode === "operational" && blocked && (
                    <span
                      className={`h-1 w-1 rounded-full ${
                        isSelected ? "bg-red-200" : "bg-red-500 dark:bg-red-400"
                      }`}
                    />
                  )}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Color legend */}
      <div
        className={`mt-2.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 border-t border-clinical-border pt-2 text-[10px] text-slate-500 dark:border-slate-800 dark:text-slate-400`}
      >
        {mode === "operational" ? (
          <>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-sky-500 dark:bg-sky-400" aria-hidden="true" />
              Turnos
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-emerald-500 dark:bg-emerald-400" aria-hidden="true" />
              Libres
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-amber-500 dark:bg-amber-400" aria-hidden="true" />
              Especial
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-red-500 dark:bg-red-400" aria-hidden="true" />
              Bloqueo
            </span>
          </>
        ) : (
          <>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-emerald-500 dark:bg-emerald-400" aria-hidden="true" />
              Con turnos libres
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-slate-300 dark:bg-slate-700" aria-hidden="true" />
              Sin cupo
            </span>
          </>
        )}
      </div>
    </div>
  );
}
