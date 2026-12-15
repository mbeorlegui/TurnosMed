import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { AlertCircle, CalendarClock, CheckCircle2, Clock, Trash2, X } from "lucide-react";

import {
  apiMedicoApplyGeneralSchedule,
  apiMedicoDeleteMyOverride,
  apiMedicoDeleteMySchedule,
  apiMedicoListMyOverrides,
  apiMedicoListMySchedules,
  apiMedicoUpsertMyOverrides,
  apiPublicSpecialties,
} from "../../lib/api";
import { addDaysIsoDate, isValidIsoDate } from "../../lib/format";
import type {
  AgendaExcepcionResponse,
  AgendaResponse,
  EspecialidadResponse,
} from "../../types/api";

const WEEKDAYS = [
  { id: 0, short: "Lu", full: "Lunes" },
  { id: 1, short: "Ma", full: "Martes" },
  { id: 2, short: "Mi", full: "Miércoles" },
  { id: 3, short: "Ju", full: "Jueves" },
  { id: 4, short: "Vi", full: "Viernes" },
  { id: 5, short: "Sá", full: "Sábado" },
  { id: 6, short: "Do", full: "Domingo" },
];

function trimSeconds(t: string | null | undefined): string {
  if (!t) return "—";
  return t.slice(0, 5);
}

function countApplicableDays(startIso: string, endIso: string, weekdaysOnly: boolean): number {
  if (!isValidIsoDate(startIso) || !isValidIsoDate(endIso) || endIso < startIso) return 0;
  const [sy, sm, sd] = startIso.split("-").map(Number);
  const [ey, em, ed] = endIso.split("-").map(Number);
  const cur = new Date(sy, sm - 1, sd);
  const end = new Date(ey, em - 1, ed);
  let count = 0;
  while (cur <= end && count <= 65) {
    const jsDay = cur.getDay(); // 0=Sun..6=Sat
    if (!weekdaysOnly || (jsDay !== 0 && jsDay !== 6)) {
      count += 1;
    }
    cur.setDate(cur.getDate() + 1);
  }
  return count;
}

interface DoctorSchedulePanelProps {
  token: string;
  selectedDate: string;
  onClose: () => void;
  onUpdated: () => void;
}

export function DoctorSchedulePanel({
  token,
  selectedDate,
  onClose,
  onUpdated,
}: DoctorSchedulePanelProps) {
  const [tab, setTab] = useState<"GENERAL" | "OVERRIDE">("GENERAL");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [specialties, setSpecialties] = useState<EspecialidadResponse[]>([]);
  const [schedules, setSchedules] = useState<AgendaResponse[]>([]);
  const [overrides, setOverrides] = useState<AgendaExcepcionResponse[]>([]);

  // Tab 1: General weekly schedule form
  const [generalForm, setGeneralForm] = useState({
    id_especialidad: "",
    dias_semana: [0, 1, 2, 3, 4] as number[],
    hora_inicio: "09:00",
    hora_fin: "13:00",
    duracion_minutos: 30,
    reemplazar_existentes: true,
  });

  // Tab 2: Date-specific override form (single day or extended to subsequent days)
  const [overrideForm, setOverrideForm] = useState({
    fecha_inicio: selectedDate,
    extender: false,
    fecha_fin: addDaysIsoDate(selectedDate, 4),
    solo_dias_laborables: false,
    no_atiende: false,
    id_especialidad: "",
    hora_inicio: "14:00",
    hora_fin: "18:00",
    duracion_minutos: 30,
    motivo: "",
  });

  useEffect(() => {
    setOverrideForm((prev) => ({
      ...prev,
      fecha_inicio: selectedDate,
      fecha_fin: prev.fecha_fin < selectedDate ? addDaysIsoDate(selectedDate, 4) : prev.fecha_fin,
    }));
  }, [selectedDate]);

  const loadScheduleData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sp, sc, ov] = await Promise.all([
        apiPublicSpecialties(),
        apiMedicoListMySchedules(token),
        apiMedicoListMyOverrides(token),
      ]);
      setSpecialties(sp);
      setSchedules(sc);
      setOverrides(ov);

      const defaultEsp = sc[0]?.id_especialidad || sp[0]?.id_especialidad || "";
      const defaultDur = sc[0]?.duracion_minutos || 30;
      const defaultDays = sc.length > 0 ? Array.from(new Set(sc.map((s) => s.dia_semana))).sort() : [0, 1, 2, 3, 4];

      setGeneralForm((prev) => ({
        ...prev,
        id_especialidad: prev.id_especialidad || defaultEsp,
        dias_semana: prev.id_especialidad ? prev.dias_semana : defaultDays,
        hora_inicio: prev.id_especialidad ? prev.hora_inicio : trimSeconds(sc[0]?.hora_inicio || "09:00"),
        hora_fin: prev.id_especialidad ? prev.hora_fin : trimSeconds(sc[0]?.hora_fin || "13:00"),
        duracion_minutos: prev.id_especialidad ? prev.duracion_minutos : defaultDur,
      }));
      setOverrideForm((prev) => ({
        ...prev,
        id_especialidad: prev.id_especialidad || defaultEsp,
        duracion_minutos: prev.id_especialidad ? prev.duracion_minutos : defaultDur,
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron cargar tus horarios.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadScheduleData();
  }, [loadScheduleData]);

  const toggleWeekday = (dayId: number) => {
    setGeneralForm((prev) => {
      const exists = prev.dias_semana.includes(dayId);
      const next = exists
        ? prev.dias_semana.filter((d) => d !== dayId)
        : [...prev.dias_semana, dayId].sort((a, b) => a - b);
      return { ...prev, dias_semana: next };
    });
  };

  const handleSaveGeneral = async (e: FormEvent) => {
    e.preventDefault();
    if (!generalForm.id_especialidad) {
      setError("Seleccioná una especialidad.");
      return;
    }
    if (generalForm.dias_semana.length === 0) {
      setError("Seleccioná al menos un día de la semana.");
      return;
    }
    if (generalForm.hora_fin <= generalForm.hora_inicio) {
      setError("La hora de fin debe ser posterior a la hora de inicio.");
      return;
    }

    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const updated = await apiMedicoApplyGeneralSchedule(token, {
        id_especialidad: generalForm.id_especialidad,
        dias_semana: generalForm.dias_semana,
        hora_inicio: `${generalForm.hora_inicio}:00`,
        hora_fin: `${generalForm.hora_fin}:00`,
        duracion_minutos: Number(generalForm.duracion_minutos) || 30,
        reemplazar_existentes: generalForm.reemplazar_existentes,
      });
      setSchedules(updated);
      setSuccess(
        `Horario general guardado (${generalForm.dias_semana.length} día(s) · ${generalForm.hora_inicio}–${generalForm.hora_fin}). Los turnos disponibles ya reflejan esta configuración.`
      );
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo guardar el horario general.");
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteSchedule = async (agendaId: string) => {
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      await apiMedicoDeleteMySchedule(token, agendaId);
      setSchedules((prev) => prev.filter((s) => s.id_agenda !== agendaId));
      setSuccess("Franja semanal eliminada.");
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo eliminar la franja.");
    } finally {
      setSaving(false);
    }
  };

  const applicableDaysPreview = useMemo(() => {
    if (!overrideForm.extender) return 1;
    return countApplicableDays(
      overrideForm.fecha_inicio,
      overrideForm.fecha_fin,
      overrideForm.solo_dias_laborables
    );
  }, [
    overrideForm.extender,
    overrideForm.fecha_inicio,
    overrideForm.fecha_fin,
    overrideForm.solo_dias_laborables,
  ]);

  const handleSaveOverride = async (e: FormEvent) => {
    e.preventDefault();
    if (!overrideForm.no_atiende) {
      if (!overrideForm.id_especialidad) {
        setError("Seleccioná una especialidad para el horario especial.");
        return;
      }
      if (overrideForm.hora_fin <= overrideForm.hora_inicio) {
        setError("La hora de fin debe ser posterior a la hora de inicio.");
        return;
      }
    }
    const targetEnd = overrideForm.extender ? overrideForm.fecha_fin : overrideForm.fecha_inicio;
    if (targetEnd < overrideForm.fecha_inicio) {
      setError("La fecha límite de extensión debe ser igual o posterior a la fecha inicial.");
      return;
    }

    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const created = await apiMedicoUpsertMyOverrides(token, {
        fecha_inicio: overrideForm.fecha_inicio,
        fecha_fin: targetEnd,
        solo_dias_laborables: overrideForm.extender ? overrideForm.solo_dias_laborables : false,
        no_atiende: overrideForm.no_atiende,
        id_especialidad: overrideForm.no_atiende ? null : overrideForm.id_especialidad,
        hora_inicio: overrideForm.no_atiende ? null : `${overrideForm.hora_inicio}:00`,
        hora_fin: overrideForm.no_atiende ? null : `${overrideForm.hora_fin}:00`,
        duracion_minutos: Number(overrideForm.duracion_minutos) || 30,
        motivo: overrideForm.motivo.trim() || null,
      });
      await loadScheduleData();
      setSuccess(
        overrideForm.no_atiende
          ? `Configurado sin atención para ${created.length} día(s).`
          : `Horario especial (${overrideForm.hora_inicio}–${overrideForm.hora_fin}) aplicado a ${created.length} día(s).`
      );
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo guardar el horario especial.");
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteOverride = async (overrideId: string) => {
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      await apiMedicoDeleteMyOverride(token, overrideId);
      setOverrides((prev) => prev.filter((o) => o.id_excepcion !== overrideId));
      setSuccess("Excepción quitada: ese día volvió a usar tu horario general semanal.");
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo eliminar la excepción.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section
      data-testid="doctor-schedule-panel"
      className="rounded-xl border border-clinical-teal/40 bg-white p-5 shadow-sm dark:border-teal-800 dark:bg-slate-900"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-clinical-border pb-3 dark:border-slate-800">
        <div className="flex items-center gap-2">
          <CalendarClock className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
            Configurar Mi Horario de Atención
          </h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Cerrar panel de horarios"
          className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:hover:bg-slate-800 dark:hover:text-slate-200"
        >
          <X className="h-3.5 w-3.5" aria-hidden="true" />
          Cerrar
        </button>
      </div>

      {/* Tabs */}
      <div className="mt-3 flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => {
            setTab("GENERAL");
            setError(null);
            setSuccess(null);
          }}
          className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
            tab === "GENERAL"
              ? "bg-clinical-teal text-white dark:bg-teal-700"
              : "border border-clinical-border bg-slate-50 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300"
          }`}
        >
          Horario General (Semanal)
        </button>
        <button
          type="button"
          onClick={() => {
            setTab("OVERRIDE");
            setError(null);
            setSuccess(null);
          }}
          className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
            tab === "OVERRIDE"
              ? "bg-clinical-teal text-white dark:bg-teal-700"
              : "border border-clinical-border bg-slate-50 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300"
          }`}
        >
          Horario Especial por Día ({selectedDate})
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-clinical-danger-soft px-3 py-2 text-xs text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div
          role="status"
          className="mt-3 flex items-start gap-2 rounded-lg border border-teal-200 bg-teal-50 px-3 py-2 text-xs text-teal-900 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-200"
        >
          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{success}</span>
        </div>
      )}

      {loading ? (
        <p className="mt-4 text-xs text-slate-500">Cargando configuración de horarios...</p>
      ) : tab === "GENERAL" ? (
        <div className="mt-4 space-y-4">
          <form onSubmit={(e) => void handleSaveGeneral(e)} className="space-y-3">
            <div>
              <span className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Días de atención habituales *
              </span>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {WEEKDAYS.map((wd) => {
                  const active = generalForm.dias_semana.includes(wd.id);
                  return (
                    <button
                      key={wd.id}
                      type="button"
                      aria-pressed={active}
                      onClick={() => toggleWeekday(wd.id)}
                      className={`rounded-md border px-2.5 py-1 text-xs font-semibold transition-colors ${
                        active
                          ? "border-clinical-teal bg-clinical-teal text-white dark:border-teal-600 dark:bg-teal-700"
                          : "border-clinical-border bg-white text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300"
                      }`}
                    >
                      {wd.full}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label
                  htmlFor="gen-esp"
                  className="block text-xs font-semibold text-slate-600 dark:text-slate-300"
                >
                  Especialidad *
                </label>
                <select
                  id="gen-esp"
                  required
                  value={generalForm.id_especialidad}
                  onChange={(e) => setGeneralForm((f) => ({ ...f, id_especialidad: e.target.value }))}
                  className="mt-1 w-full rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                >
                  {specialties.map((esp) => (
                    <option key={esp.id_especialidad} value={esp.id_especialidad}>
                      {esp.nombre}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label
                  htmlFor="gen-start"
                  className="block text-xs font-semibold text-slate-600 dark:text-slate-300"
                >
                  Desde *
                </label>
                <input
                  id="gen-start"
                  type="time"
                  required
                  value={generalForm.hora_inicio}
                  onChange={(e) => setGeneralForm((f) => ({ ...f, hora_inicio: e.target.value }))}
                  className="mt-1 w-full rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <div>
                <label
                  htmlFor="gen-end"
                  className="block text-xs font-semibold text-slate-600 dark:text-slate-300"
                >
                  Hasta *
                </label>
                <input
                  id="gen-end"
                  type="time"
                  required
                  value={generalForm.hora_fin}
                  onChange={(e) => setGeneralForm((f) => ({ ...f, hora_fin: e.target.value }))}
                  className="mt-1 w-full rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <div>
                <label
                  htmlFor="gen-dur"
                  className="block text-xs font-semibold text-slate-600 dark:text-slate-300"
                >
                  Duración turno (min) *
                </label>
                <select
                  id="gen-dur"
                  value={generalForm.duracion_minutos}
                  onChange={(e) =>
                    setGeneralForm((f) => ({ ...f, duracion_minutos: Number(e.target.value) }))
                  }
                  className="mt-1 w-full rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
                >
                  {[15, 20, 30, 45, 60].map((m) => (
                    <option key={m} value={m}>
                      {m} minutos
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
                <input
                  type="checkbox"
                  checked={generalForm.reemplazar_existentes}
                  onChange={(e) =>
                    setGeneralForm((f) => ({ ...f, reemplazar_existentes: e.target.checked }))
                  }
                  className="rounded border-slate-300 text-clinical-teal focus:ring-clinical-teal"
                />
                Reemplazar mis franjas semanales actuales (desmarcar para sumar un segundo turno, ej. tarde)
              </label>

              <button
                type="submit"
                disabled={saving}
                className="rounded-lg bg-clinical-teal px-4 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-700 dark:hover:bg-teal-600"
              >
                {saving ? "Guardando..." : "Guardar horario general"}
              </button>
            </div>
          </form>

          {/* Current weekly schedule summary */}
          <div className="border-t border-clinical-border pt-3 dark:border-slate-800">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Franjas semanales activas ({schedules.length})
            </h3>
            {schedules.length === 0 ? (
              <p className="mt-1.5 text-xs text-slate-500">
                Todavía no tenés franjas semanales configuradas.
              </p>
            ) : (
              <ul className="mt-2 grid gap-1.5 sm:grid-cols-2 lg:grid-cols-3">
                {schedules.map((sc) => {
                  const wd = WEEKDAYS.find((w) => w.id === sc.dia_semana)?.full ?? `Día ${sc.dia_semana}`;
                  return (
                    <li
                      key={sc.id_agenda}
                      className="flex items-center justify-between gap-2 rounded-lg border border-clinical-border bg-slate-50/70 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-950/60"
                    >
                      <div className="min-w-0">
                        <div className="font-semibold text-slate-900 dark:text-slate-100">
                          {wd} · {trimSeconds(sc.hora_inicio)}–{trimSeconds(sc.hora_fin)}
                        </div>
                        <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                          {sc.especialidad_nombre} · {sc.duracion_minutos} min
                        </div>
                      </div>
                      <button
                        type="button"
                        disabled={saving}
                        aria-label={`Eliminar franja de ${wd}`}
                        onClick={() => void handleDeleteSchedule(sc.id_agenda)}
                        className="rounded p-1 text-slate-400 hover:bg-red-50 hover:text-clinical-danger dark:hover:bg-red-950/50 dark:hover:text-red-300"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </div>
      ) : (
        <div className="mt-4 space-y-4">
          <form onSubmit={(e) => void handleSaveOverride(e)} className="space-y-3">
            <div className="flex flex-wrap items-center gap-4">
              <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 dark:text-slate-200">
                <input
                  type="radio"
                  name="override-mode"
                  checked={!overrideForm.no_atiende}
                  onChange={() => setOverrideForm((f) => ({ ...f, no_atiende: false }))}
                />
                Horario especial para esta fecha
              </label>
              <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 dark:text-slate-200">
                <input
                  type="radio"
                  name="override-mode"
                  checked={overrideForm.no_atiende}
                  onChange={() => setOverrideForm((f) => ({ ...f, no_atiende: true }))}
                />
                No atiende en esta fecha
              </label>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label
                  htmlFor="ov-start-date"
                  className="block text-xs font-semibold text-slate-600 dark:text-slate-300"
                >
                  Fecha seleccionada *
                </label>
                <input
                  id="ov-start-date"
                  type="date"
                  required
                  value={overrideForm.fecha_inicio}
                  onChange={(e) =>
                    setOverrideForm((f) => ({
                      ...f,
                      fecha_inicio: e.target.value,
                      fecha_fin: f.fecha_fin < e.target.value ? e.target.value : f.fecha_fin,
                    }))
                  }
                  className="mt-1 w-full rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
                />
              </div>

              {!overrideForm.no_atiende && (
                <>
                  <div>
                    <label
                      htmlFor="ov-esp"
                      className="block text-xs font-semibold text-slate-600 dark:text-slate-300"
                    >
                      Especialidad *
                    </label>
                    <select
                      id="ov-esp"
                      required
                      value={overrideForm.id_especialidad}
                      onChange={(e) => setOverrideForm((f) => ({ ...f, id_especialidad: e.target.value }))}
                      className="mt-1 w-full rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                    >
                      {specialties.map((esp) => (
                        <option key={esp.id_especialidad} value={esp.id_especialidad}>
                          {esp.nombre}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label
                      htmlFor="ov-start-time"
                      className="block text-xs font-semibold text-slate-600 dark:text-slate-300"
                    >
                      Desde *
                    </label>
                    <input
                      id="ov-start-time"
                      type="time"
                      required
                      value={overrideForm.hora_inicio}
                      onChange={(e) => setOverrideForm((f) => ({ ...f, hora_inicio: e.target.value }))}
                      className="mt-1 w-full rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="ov-end-time"
                      className="block text-xs font-semibold text-slate-600 dark:text-slate-300"
                    >
                      Hasta *
                    </label>
                    <input
                      id="ov-end-time"
                      type="time"
                      required
                      value={overrideForm.hora_fin}
                      onChange={(e) => setOverrideForm((f) => ({ ...f, hora_fin: e.target.value }))}
                      className="mt-1 w-full rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>
                </>
              )}
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {!overrideForm.no_atiende && (
                <div>
                  <label
                    htmlFor="ov-dur"
                    className="block text-xs font-semibold text-slate-600 dark:text-slate-300"
                  >
                    Duración turno (min)
                  </label>
                  <select
                    id="ov-dur"
                    value={overrideForm.duracion_minutos}
                    onChange={(e) =>
                      setOverrideForm((f) => ({ ...f, duracion_minutos: Number(e.target.value) }))
                    }
                    className="mt-1 w-full rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
                  >
                    {[15, 20, 30, 45, 60].map((m) => (
                      <option key={m} value={m}>
                        {m} minutos
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className={overrideForm.no_atiende ? "sm:col-span-2 lg:col-span-3" : "sm:col-span-2"}>
                <label
                  htmlFor="ov-motivo"
                  className="block text-xs font-semibold text-slate-600 dark:text-slate-300"
                >
                  Motivo / nota (opcional)
                </label>
                <input
                  id="ov-motivo"
                  type="text"
                  maxLength={255}
                  placeholder="Ej. Consultorio vespertino especial / Guardia externa"
                  value={overrideForm.motivo}
                  onChange={(e) => setOverrideForm((f) => ({ ...f, motivo: e.target.value }))}
                  className="mt-1 w-full rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
            </div>

            {/* Extend to subsequent days */}
            <div className="rounded-lg border border-amber-200/80 bg-amber-50/50 p-3 dark:border-amber-800/60 dark:bg-amber-950/25">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-800 dark:text-slate-100">
                  <input
                    type="checkbox"
                    checked={overrideForm.extender}
                    onChange={(e) =>
                      setOverrideForm((f) => ({
                        ...f,
                        extender: e.target.checked,
                        fecha_fin:
                          f.fecha_fin <= f.fecha_inicio
                            ? addDaysIsoDate(f.fecha_inicio, 4)
                            : f.fecha_fin,
                      }))
                    }
                    className="rounded border-amber-400 text-clinical-teal focus:ring-clinical-teal"
                  />
                  Extender esta modificación a días siguientes
                </label>
                <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-semibold tabular-nums text-amber-900 dark:bg-amber-900/60 dark:text-amber-200">
                  Aplica a {applicableDaysPreview} día{applicableDaysPreview === 1 ? "" : "s"}
                </span>
              </div>

              {overrideForm.extender && (
                <div className="mt-2.5 flex flex-wrap items-center gap-4">
                  <div className="flex items-center gap-2">
                    <label
                      htmlFor="ov-end-date"
                      className="text-xs font-semibold text-slate-600 dark:text-slate-300"
                    >
                      Hasta fecha *
                    </label>
                    <input
                      id="ov-end-date"
                      type="date"
                      required
                      min={overrideForm.fecha_inicio}
                      max={addDaysIsoDate(overrideForm.fecha_inicio, 60)}
                      value={overrideForm.fecha_fin}
                      onChange={(e) => setOverrideForm((f) => ({ ...f, fecha_fin: e.target.value }))}
                      className="rounded-md border border-clinical-border bg-white px-2.5 py-1 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>
                  <label className="inline-flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300">
                    <input
                      type="checkbox"
                      checked={overrideForm.solo_dias_laborables}
                      onChange={(e) =>
                        setOverrideForm((f) => ({ ...f, solo_dias_laborables: e.target.checked }))
                      }
                      className="rounded border-slate-300 text-clinical-teal focus:ring-clinical-teal"
                    />
                    Solo días laborables (Lun–Vie)
                  </label>
                </div>
              )}
            </div>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={saving}
                className="rounded-lg bg-clinical-teal px-4 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-700 dark:hover:bg-teal-600"
              >
                {saving ? "Aplicando..." : "Guardar horario especial"}
              </button>
            </div>
          </form>

          {/* Existing date overrides */}
          <div className="border-t border-clinical-border pt-3 dark:border-slate-800">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Días con horario especial configurados ({overrides.length})
            </h3>
            {overrides.length === 0 ? (
              <p className="mt-1.5 text-xs text-slate-500">
                No tenés excepciones por fecha. Todos los días usan tu horario general semanal.
              </p>
            ) : (
              <ul className="mt-2 grid gap-1.5 sm:grid-cols-2 lg:grid-cols-3">
                {overrides.map((ov) => (
                  <li
                    key={ov.id_excepcion}
                    className="flex items-center justify-between gap-2 rounded-lg border border-amber-200/80 bg-amber-50/40 px-3 py-2 text-xs dark:border-amber-800/60 dark:bg-amber-950/20"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 font-semibold text-slate-900 dark:text-slate-100">
                        <Clock className="h-3 w-3 text-amber-600 dark:text-amber-400" aria-hidden="true" />
                        <span className="tabular-nums">{ov.fecha}</span>
                        <span>
                          {ov.no_atiende
                            ? "· Sin atención"
                            : `· ${trimSeconds(ov.hora_inicio)}–${trimSeconds(ov.hora_fin)}`}
                        </span>
                      </div>
                      <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                        {ov.no_atiende
                          ? ov.motivo || "Día marcado sin atención"
                          : `${ov.especialidad_nombre ?? "Consulta"} (${ov.duracion_minutos}m)${ov.motivo ? ` · ${ov.motivo}` : ""}`}
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={saving}
                      aria-label={`Quitar horario especial del ${ov.fecha}`}
                      onClick={() => void handleDeleteOverride(ov.id_excepcion)}
                      className="rounded p-1 text-slate-400 hover:bg-red-50 hover:text-clinical-danger dark:hover:bg-red-950/50 dark:hover:text-red-300"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
