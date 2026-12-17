import {
  Suspense,
  lazy,
  startTransition,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  AlertTriangle,
  CalendarClock,
  CalendarDays,
  CalendarOff,
  CalendarPlus,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Clock,
  Paperclip,
  Plus,
  RefreshCw,
  Stethoscope,
  UserCheck,
} from "lucide-react";

import {
  MonthCalendar,
  parseIsoYearMonth,
  type CalendarDayVisualInfo,
} from "../../components/MonthCalendar";
import { PanelSkeleton, TableSkeleton } from "../../components/Skeleton";
import { TurnoStatusPill } from "../../components/StatusPill";
import { useOptionalAgendaCalendar } from "../../context/AgendaCalendarContext";
import { useAuth } from "../../context/AuthContext";
import {
  apiCancelProfessionalDay,
  apiCreateInternalAppointment,
  apiGetWaitingRoom,
  apiListAppointments,
  apiListPatients,
  apiPublicAvailability,
  apiPublicProfessionals,
  apiSchedulingCalendarSummary,
  apiTransitionAppointment,
  apiWaitingRoomAction,
} from "../../lib/api";
import { addDaysIsoDate, formatTimeAR, todayIsoDate } from "../../lib/format";
import type {
  CalendarDaySummary,
  CancelDayResponse,
  PacienteResponse,
  ProfesionalPublicResponse,
  SlotDisponibleResponse,
  TurnoResponse,
  WaitingRoomResponse,
} from "../../types/api";
const AdminAttachmentsDrawer = lazy(() =>
  import("./AdminAttachmentsDrawer").then((m) => ({
    default: m.AdminAttachmentsDrawer,
  }))
);
const DoctorSchedulePanel = lazy(() =>
  import("./DoctorSchedulePanel").then((m) => ({
    default: m.DoctorSchedulePanel,
  }))
);

interface ReceptionAgendaViewProps {
  doctorOnlyMode?: boolean;
  refreshSignal?: number;
}

function useIsDesktopMd(): boolean | null {
  const [isDesktop, setIsDesktop] = useState<boolean | null>(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return null;
    }
    return window.matchMedia("(min-width: 768px)").matches;
  });

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }
    const mq = window.matchMedia("(min-width: 768px)");
    const onChange = (ev: MediaQueryListEvent) => setIsDesktop(ev.matches);
    setIsDesktop(mq.matches);
    if (typeof mq.addEventListener === "function") {
      mq.addEventListener("change", onChange);
      return () => mq.removeEventListener("change", onChange);
    }
    return undefined;
  }, []);

  return isDesktop;
}

const arTimeInputFormatter = new Intl.DateTimeFormat("es-AR", {
  timeZone: "America/Argentina/Buenos_Aires",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

function formatTimeForArInput(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return arTimeInputFormatter.format(d);
}

function formatIsoDateDisplay(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (!m) return iso;
  return `${m[3]}/${m[2]}/${m[1]}`;
}

type DailyTimelineItem =
  | { kind: "OCCUPIED"; key: string; sortTs: number; turno: TurnoResponse }
  | { kind: "FREE"; key: string; sortTs: number; slot: SlotDisponibleResponse };

export function ReceptionAgendaView({
  doctorOnlyMode = false,
  refreshSignal = 0,
}: ReceptionAgendaViewProps) {
  const { token, user } = useAuth();
  const agendaCal = useOptionalAgendaCalendar();
  const navigate = useNavigate();
  const isDesktopMd = useIsDesktopMd();

  const [localDate, setLocalDate] = useState(todayIsoDate);
  const [localProfId, setLocalProfId] = useState<string>(
    doctorOnlyMode && user ? user.id_usuario : ""
  );
  const initialYM = parseIsoYearMonth(todayIsoDate());
  const [localViewYear, setLocalViewYear] = useState(initialYM.year);
  const [localViewMonth, setLocalViewMonth] = useState(initialYM.month);
  const [localDaySummaries, setLocalDaySummaries] = useState<Record<string, CalendarDaySummary>>({});
  const [localLoadingMonth, setLocalLoadingMonth] = useState(false);

  const selectedDate = agendaCal ? agendaCal.selectedDate : localDate;
  const setSelectedDate = useCallback(
    (iso: string) => {
      if (agendaCal) {
        agendaCal.setSelectedDate(iso);
      } else {
        setLocalDate(iso);
        const parsed = parseIsoYearMonth(iso);
        setLocalViewYear(parsed.year);
        setLocalViewMonth(parsed.month);
      }
    },
    [agendaCal]
  );

  const selectedProfId = doctorOnlyMode && user
    ? user.id_usuario
    : agendaCal
      ? agendaCal.selectedProfId
      : localProfId;
  const setSelectedProfId = useCallback(
    (profId: string) => {
      if (agendaCal) {
        agendaCal.setSelectedProfId(profId);
      } else {
        setLocalProfId(profId);
      }
    },
    [agendaCal]
  );

  const viewYear = agendaCal ? agendaCal.viewYear : localViewYear;
  const viewMonth = agendaCal ? agendaCal.viewMonth : localViewMonth;
  const setViewYearMonth = useCallback(
    (y: number, m: number) => {
      if (agendaCal) {
        agendaCal.setViewYearMonth(y, m);
      } else {
        setLocalViewYear(y);
        setLocalViewMonth(m);
      }
    },
    [agendaCal]
  );

  const [datePopoverOpen, setDatePopoverOpen] = useState(false);
  const datePopoverRef = useRef<HTMLDivElement | null>(null);
  const [slotFilter, setSlotFilter] = useState<"ALL" | "OCCUPIED" | "FREE">("ALL");

  const [professionals, setProfessionals] = useState<ProfesionalPublicResponse[]>([]);
  const [patients, setPatients] = useState<PacienteResponse[]>([]);
  const [appointments, setAppointments] = useState<TurnoResponse[]>([]);
  const [allDayFreeSlots, setAllDayFreeSlots] = useState<SlotDisponibleResponse[]>([]);
  const [waitingRoom, setWaitingRoom] = useState<WaitingRoomResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Inline creation panels (Turno / Sobreturno RN-01 / Cancelar Jornada H-03 / Mi Horario MEDICO)
  const [activePanel, setActivePanel] = useState<"NONE" | "TURNO" | "SOBRETURNO" | "CANCEL_DAY" | "SCHEDULE">("NONE");
  const [newTurno, setNewTurno] = useState({
    id_paciente: "",
    id_profesional: doctorOnlyMode && user ? user.id_usuario : "",
    id_especialidad: "",
    hora: "10:00",
    duracion_minutos: 30,
    observaciones: "",
  });
  const [cancelDayForm, setCancelDayForm] = useState({
    id_profesional: doctorOnlyMode && user ? user.id_usuario : "",
    fecha: todayIsoDate(),
    motivo: "Ausencia imprevista del profesional",
  });
  const [cancelDayResult, setCancelDayResult] = useState<CancelDayResponse | null>(null);
  const [submittingPanel, setSubmittingPanel] = useState(false);

  const [attContext, setAttContext] = useState<{
    patientId: string;
    patientName: string;
    turnoId?: string;
  } | null>(null);

  const isMedico = user?.rol === "MEDICO";
  const canReadHce = isMedico || Boolean(user?.permiso_hce_especial);

  // Close date popover on outside click or Escape
  useEffect(() => {
    if (!datePopoverOpen) return;
    const onMouseDown = (ev: MouseEvent) => {
      if (datePopoverRef.current && !datePopoverRef.current.contains(ev.target as Node)) {
        setDatePopoverOpen(false);
      }
    };
    const onKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") setDatePopoverOpen(false);
    };
    document.addEventListener("mousedown", onMouseDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onMouseDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [datePopoverOpen]);

  // Fallback month summary loader when rendered standalone (without AgendaCalendarProvider)
  useEffect(() => {
    if (agendaCal || !token) return;
    let cancelled = false;
    setLocalLoadingMonth(true);
    const profFilter = doctorOnlyMode && user ? user.id_usuario : selectedProfId || undefined;
    apiSchedulingCalendarSummary(token, {
      year: viewYear,
      month: viewMonth,
      id_profesional: profFilter,
    })
      .then((res) => {
        if (cancelled) return;
        const map: Record<string, CalendarDaySummary> = {};
        for (const d of res.days) map[d.fecha] = d;
        setLocalDaySummaries(map);
      })
      .catch(() => {
        if (!cancelled) setLocalDaySummaries({});
      })
      .finally(() => {
        if (!cancelled) setLocalLoadingMonth(false);
      });
    return () => {
      cancelled = true;
    };
  }, [agendaCal, token, viewYear, viewMonth, doctorOnlyMode, user, selectedProfId, refreshSignal]);

  const daySummaries = agendaCal ? agendaCal.daySummaries : localDaySummaries;
  const loadingMonth = agendaCal ? agendaCal.loadingMonth : localLoadingMonth;

  const calendarInfoMap = useMemo<Record<string, CalendarDayVisualInfo>>(() => {
    const out: Record<string, CalendarDayVisualInfo> = {};
    for (const [iso, d] of Object.entries(daySummaries)) {
      out[iso] = {
        occupied: d.turnos_ocupados,
        free: d.slots_libres,
        hasSchedule: d.tiene_agenda,
        blocked: d.bloqueado,
        special: Boolean(d.horario_especial),
      };
    }
    return out;
  }, [daySummaries]);

  const selectedDayInfo = daySummaries[selectedDate];

  const freeSlots = useMemo(() => {
    if (doctorOnlyMode && user) {
      return allDayFreeSlots.filter((s) => s.id_profesional === user.id_usuario);
    }
    if (selectedProfId) {
      return allDayFreeSlots.filter((s) => s.id_profesional === selectedProfId);
    }
    return allDayFreeSlots;
  }, [allDayFreeSlots, doctorOnlyMode, user, selectedProfId]);

  const freeCountByProf = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const s of allDayFreeSlots) {
      counts[s.id_profesional] = (counts[s.id_profesional] ?? 0) + 1;
    }
    return counts;
  }, [allDayFreeSlots]);

  const loadData = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    const profFilter = doctorOnlyMode && user ? user.id_usuario : selectedProfId || undefined;
    try {
      const [profs, appts, wr, avail] = await Promise.all([
        apiPublicProfessionals(),
        apiListAppointments(token, { fecha: selectedDate, id_profesional: profFilter }),
        apiGetWaitingRoom(token, { fecha: selectedDate, id_profesional: profFilter }),
        apiPublicAvailability({
          fecha_desde: selectedDate,
          fecha_hasta: selectedDate,
          id_profesional: doctorOnlyMode && user ? user.id_usuario : undefined,
          max_slots: 180,
        }).catch(() => [] as SlotDisponibleResponse[]),
      ]);
      const safeSlots = Array.isArray(avail) ? avail : [];
      startTransition(() => {
        setProfessionals(profs);
        setAppointments(appts);
        setWaitingRoom(wr);
        setAllDayFreeSlots(safeSlots);
      });

      if (!doctorOnlyMode && profs.length > 0) {
        const preferredProf = selectedProfId
          ? profs.find((p) => p.id_usuario === selectedProfId) ?? profs[0]
          : profs[0];
        setNewTurno((prev) =>
          prev.id_profesional && !selectedProfId
            ? prev
            : {
                ...prev,
                id_profesional: preferredProf.id_usuario,
                id_especialidad: preferredProf.especialidades[0]?.id_especialidad ?? "",
              }
        );
        setCancelDayForm((prev) =>
          prev.id_profesional && !selectedProfId ? prev : { ...prev, id_profesional: preferredProf.id_usuario }
        );
      } else if (doctorOnlyMode && user) {
        const selfProf = profs.find((p) => p.id_usuario === user.id_usuario);
        setNewTurno((prev) => ({
          ...prev,
          id_profesional: user.id_usuario,
          id_especialidad: prev.id_especialidad || selfProf?.especialidades[0]?.id_especialidad || "",
        }));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo sincronizar la agenda del día.");
    } finally {
      setLoading(false);
    }
  }, [token, selectedDate, selectedProfId, doctorOnlyMode, user]);

  useEffect(() => {
    void loadData();
  }, [loadData, refreshSignal]);

  // Load the 100-patient dropdown list asynchronously without blocking Agenda/WaitingRoom render
  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    apiListPatients(token, { limit: 100 })
      .then((pats) => {
        if (!cancelled) {
          startTransition(() => setPatients(pats));
        }
      })
      .catch(() => {
        // Non-blocking: agenda remains usable if patient list fails
      });
    return () => {
      cancelled = true;
    };
  }, [token, refreshSignal]);

  const handleWaitingAction = async (
    turnoId: string,
    action: "check-in" | "call" | "no-show" | "finish"
  ) => {
    if (!token) return;
    setBusyId(turnoId);
    setError(null);
    setSuccessMsg(null);
    try {
      await apiWaitingRoomAction(token, turnoId, action);
      await loadData();
      agendaCal?.refreshCalendar();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo actualizar el estado del turno.");
    } finally {
      setBusyId(null);
    }
  };

  const handleQuickTransition = async (turnoId: string, estado: "CONFIRMADO" | "CANCELADO") => {
    if (!token) return;
    setBusyId(turnoId);
    setError(null);
    setSuccessMsg(null);
    try {
      await apiTransitionAppointment(token, turnoId, estado);
      await loadData();
      agendaCal?.refreshCalendar();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cambiar el estado del turno.");
    } finally {
      setBusyId(null);
    }
  };

  const handleCreateAppointment = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    if (!newTurno.id_paciente || !newTurno.id_profesional) {
      setError("Seleccioná un paciente y un profesional para asignar el turno.");
      return;
    }

    setSubmittingPanel(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const isoStart = `${selectedDate}T${newTurno.hora}:00-03:00`;
      const created = await apiCreateInternalAppointment(token, {
        id_paciente: newTurno.id_paciente,
        id_profesional: newTurno.id_profesional,
        id_especialidad: newTurno.id_especialidad || null,
        fecha_hora_inicio: isoStart,
        duracion_minutos: Number(newTurno.duracion_minutos) || 30,
        es_sobreturno: activePanel === "SOBRETURNO",
        estado_inicial: "RESERVADO",
        observaciones: newTurno.observaciones.trim() || null,
      });
      setSuccessMsg(
        created.es_sobreturno
          ? `Sobreturno (RN-01) registrado para ${created.paciente_nombre} a las ${formatTimeAR(created.fecha_hora_inicio)}.`
          : `Turno registrado para ${created.paciente_nombre} a las ${formatTimeAR(created.fecha_hora_inicio)}.`
      );
      setActivePanel("NONE");
      setNewTurno((prev) => ({ ...prev, observaciones: "" }));
      await loadData();
      agendaCal?.refreshCalendar();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo crear el turno.");
    } finally {
      setSubmittingPanel(false);
    }
  };

  const handleCancelDay = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !cancelDayForm.id_profesional) return;
    setSubmittingPanel(true);
    setError(null);
    setCancelDayResult(null);
    try {
      const res = await apiCancelProfessionalDay(token, cancelDayForm);
      setCancelDayResult(res);
      setSuccessMsg(
        `Jornada cancelada (H-03): ${res.turnos_afectados} turno(s) pasados a REPROGRAMACION_PENDIENTE con aviso prioritario a WhatsApp.`
      );
      setActivePanel("NONE");
      await loadData();
      agendaCal?.refreshCalendar();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cancelar la jornada.");
    } finally {
      setSubmittingPanel(false);
    }
  };

  const handlePickFreeSlot = (slot: SlotDisponibleResponse) => {
    const slotTime = formatTimeForArInput(slot.fecha_hora_inicio);
    setNewTurno((prev) => ({
      ...prev,
      id_profesional: slot.id_profesional,
      id_especialidad: slot.id_especialidad,
      hora: /^\d{2}:\d{2}$/.test(slotTime) ? slotTime : prev.hora,
      duracion_minutos: slot.duracion_minutos,
    }));
    setActivePanel("TURNO");
    setError(null);
    setSuccessMsg(null);
  };

  const timelineItems = useMemo<DailyTimelineItem[]>(() => {
    const items: DailyTimelineItem[] = [];
    if (slotFilter !== "FREE") {
      for (const turno of appointments) {
        items.push({
          kind: "OCCUPIED",
          key: `occ-${turno.id_turno}`,
          sortTs: new Date(turno.fecha_hora_inicio).getTime(),
          turno,
        });
      }
    }
    if (slotFilter !== "OCCUPIED") {
      for (const slot of freeSlots) {
        items.push({
          kind: "FREE",
          key: `free-${slot.id_profesional}-${slot.fecha_hora_inicio}`,
          sortTs: new Date(slot.fecha_hora_inicio).getTime(),
          slot,
        });
      }
    }
    items.sort((a, b) => {
      if (a.sortTs !== b.sortTs) return a.sortTs - b.sortTs;
      if (a.kind !== b.kind) return a.kind === "OCCUPIED" ? -1 : 1;
      const nameA = a.kind === "OCCUPIED" ? a.turno.profesional_nombre : a.slot.profesional_nombre;
      const nameB = b.kind === "OCCUPIED" ? b.turno.profesional_nombre : b.slot.profesional_nombre;
      return nameA.localeCompare(nameB);
    });
    return items;
  }, [appointments, freeSlots, slotFilter]);

  const openHce = (patientId: string) => {
    navigate(isMedico ? `/medico/hce/${patientId}` : `/recepcion/hce/${patientId}`);
  };

  const selectedProfObj = professionals.find((p) => p.id_usuario === newTurno.id_profesional);

  return (
    <div className="mx-auto max-w-[1400px] space-y-5 p-4 sm:p-6">
      {/* Header & Global Operational Actions (Design.md §9.1 / §9.2) */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-clinical-border pb-4 dark:border-slate-800">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-50">
            {doctorOnlyMode ? "Mi Agenda y Sala de Espera" : "Agenda del Día y Control de Turnos"}
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            {doctorOnlyMode
              ? "Turnos programados, pacientes esperando en sala y acceso directo a la Historia Clínica."
              : "Control en vivo de turnos multicanal, sobreturnos exclusivos (RN-01) y Sala de Espera."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setActivePanel((p) => (p === "TURNO" ? "NONE" : "TURNO"))}
            className="inline-flex items-center gap-1.5 rounded-lg bg-clinical-teal px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-700 dark:hover:bg-teal-600"
          >
            <CalendarPlus className="h-3.5 w-3.5" aria-hidden="true" />
            + Turno
          </button>
          <button
            type="button"
            onClick={() => setActivePanel((p) => (p === "SOBRETURNO" ? "NONE" : "SOBRETURNO"))}
            className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-clinical-amber-soft px-3.5 py-2 text-xs font-semibold text-clinical-amber hover:bg-amber-100 dark:border-amber-700 dark:bg-amber-950/60 dark:text-amber-200 dark:hover:bg-amber-950"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            + Sobreturno (RN-01)
          </button>
          <button
            type="button"
            onClick={() => {
              setCancelDayForm((f) => ({ ...f, fecha: selectedDate }));
              setActivePanel((p) => (p === "CANCEL_DAY" ? "NONE" : "CANCEL_DAY"));
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-clinical-danger-soft px-3.5 py-2 text-xs font-semibold text-clinical-danger hover:bg-red-100 dark:border-red-800 dark:bg-red-950/50 dark:text-red-200 dark:hover:bg-red-950"
          >
            <CalendarOff className="h-3.5 w-3.5" aria-hidden="true" />
            Cancelar Jornada (H-03)
          </button>
          {doctorOnlyMode && isMedico && (
            <button
              type="button"
              onClick={() => setActivePanel((p) => (p === "SCHEDULE" ? "NONE" : "SCHEDULE"))}
              className="inline-flex items-center gap-1.5 rounded-lg border border-sky-300 bg-sky-50 px-3.5 py-2 text-xs font-semibold text-sky-900 hover:bg-sky-100 dark:border-sky-700 dark:bg-sky-950/60 dark:text-sky-200 dark:hover:bg-sky-950"
            >
              <CalendarClock className="h-3.5 w-3.5" aria-hidden="true" />
              Mi Horario
            </button>
          )}
        </div>
      </div>

      {/* Filters bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative flex items-center gap-1.5" ref={datePopoverRef}>
            <span className="text-xs font-semibold text-slate-600 dark:text-slate-300">
              Fecha
            </span>
            <button
              type="button"
              aria-label="Día anterior"
              onClick={() => setSelectedDate(addDaysIsoDate(selectedDate, -1))}
              className="rounded-lg border border-clinical-border bg-white p-1.5 text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              id="agenda-date"
              type="button"
              aria-haspopup="dialog"
              aria-expanded={datePopoverOpen}
              aria-label={`Fecha ${formatIsoDateDisplay(selectedDate)}`}
              onClick={() => setDatePopoverOpen((o) => !o)}
              className="inline-flex items-center gap-2 rounded-lg border border-clinical-border bg-white px-3 py-1.5 text-sm font-medium tabular-nums text-slate-900 transition-colors hover:border-clinical-teal dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:border-teal-500"
            >
              <span>{formatIsoDateDisplay(selectedDate)}</span>
              {selectedDayInfo && (
                <span className="inline-flex items-center gap-1" aria-hidden="true">
                  {selectedDayInfo.turnos_ocupados > 0 && (
                    <span className="h-2 w-2 rounded-full bg-sky-500 dark:bg-sky-400" title="Con turnos ocupados" />
                  )}
                  {selectedDayInfo.slots_libres > 0 && (
                    <span className="h-2 w-2 rounded-full bg-emerald-500 dark:bg-emerald-400" title="Con horarios libres" />
                  )}
                  {selectedDayInfo.bloqueado && (
                    <span className="h-2 w-2 rounded-full bg-red-500 dark:bg-red-400" title="Día con bloqueo" />
                  )}
                </span>
              )}
              <CalendarDays className="h-4 w-4 text-slate-500 dark:text-slate-400" aria-hidden="true" />
            </button>
            <button
              type="button"
              aria-label="Día siguiente"
              onClick={() => setSelectedDate(addDaysIsoDate(selectedDate, 1))}
              className="rounded-lg border border-clinical-border bg-white p-1.5 text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </button>
            {selectedDate !== todayIsoDate() && (
              <button
                type="button"
                onClick={() => setSelectedDate(todayIsoDate())}
                className="rounded-lg border border-clinical-teal/40 bg-teal-50 px-2.5 py-1.5 text-xs font-semibold text-clinical-teal hover:bg-teal-100 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-300"
              >
                Hoy
              </button>
            )}

            {datePopoverOpen && (
              <div
                role="dialog"
                aria-label="Selector de fecha con días marcados"
                data-testid="agenda-date-popover"
                className="absolute left-0 top-full z-40 mt-2 w-72 shadow-xl"
              >
                <MonthCalendar
                  mode="operational"
                  selectedDate={selectedDate}
                  viewYear={viewYear}
                  viewMonth={viewMonth}
                  onChangeMonth={setViewYearMonth}
                  onSelectDate={(iso) => {
                    setSelectedDate(iso);
                    setDatePopoverOpen(false);
                  }}
                  dayInfoMap={calendarInfoMap}
                  loading={loadingMonth}
                />
              </div>
            )}
          </div>

          {!doctorOnlyMode && (
            <div className="flex items-center gap-2">
              <label htmlFor="agenda-prof" className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                Profesional
              </label>
              <select
                id="agenda-prof"
                value={selectedProfId}
                onChange={(e) => setSelectedProfId(e.target.value)}
                className="rounded-lg border border-clinical-border bg-white px-3 py-1.5 text-sm text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
              >
                <option value="">Todos los Médicos</option>
                {professionals.map((p) => (
                  <option key={p.id_usuario} value={p.id_usuario}>
                    {p.nombre_completo} ({p.numero_matricula})
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={() => {
            void loadData();
            agendaCal?.refreshCalendar();
          }}
          className="inline-flex items-center gap-1.5 rounded-lg border border-clinical-border bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
          Sincronizar
        </button>
      </div>

      {/* Receptionist quick doctor selector pills (shows availability per doctor on selectedDate) */}
      {!doctorOnlyMode && professionals.length > 0 && (
        <div
          data-testid="reception-doctor-pills"
          className="flex flex-wrap items-center gap-2 rounded-xl border border-clinical-border bg-white/80 px-3.5 py-2.5 dark:border-slate-800 dark:bg-slate-900/70"
        >
          <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
            Ver agenda de:
          </span>
          <button
            type="button"
            aria-pressed={selectedProfId === ""}
            onClick={() => setSelectedProfId("")}
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
              selectedProfId === ""
                ? "border-clinical-teal bg-clinical-teal text-white dark:border-teal-600 dark:bg-teal-700"
                : "border-clinical-border bg-white text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:bg-slate-800"
            }`}
          >
            <span>Todos los Médicos</span>
            <span
              className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums ${
                selectedProfId === ""
                  ? "bg-white/20 text-white"
                  : "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200"
              }`}
            >
              {allDayFreeSlots.length} libres
            </span>
          </button>

          {professionals.map((prof) => {
            const count = freeCountByProf[prof.id_usuario] ?? 0;
            const isActive = selectedProfId === prof.id_usuario;
            const espLabel = prof.especialidades[0]?.nombre;
            return (
              <button
                key={prof.id_usuario}
                type="button"
                aria-pressed={isActive}
                onClick={() => setSelectedProfId(prof.id_usuario)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
                  isActive
                    ? "border-clinical-teal bg-clinical-teal text-white dark:border-teal-600 dark:bg-teal-700"
                    : "border-clinical-border bg-white text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:bg-slate-800"
                }`}
              >
                <span>{prof.nombre_completo}</span>
                {espLabel && (
                  <span className={`text-[10px] font-normal ${isActive ? "text-teal-100" : "text-slate-500 dark:text-slate-400"}`}>
                    ({espLabel})
                  </span>
                )}
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums ${
                    isActive
                      ? "bg-white/20 text-white"
                      : count > 0
                        ? "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200"
                        : "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400"
                  }`}
                >
                  {count > 0 ? `${count} libres` : "Sin turnos hoy"}
                </span>
              </button>
            );
          })}
        </div>
      )}

      {/* Doctor Schedule Self-Service Panel (General Weekly + Per-Date Overrides) */}
      {activePanel === "SCHEDULE" && doctorOnlyMode && isMedico && token && (
        <Suspense fallback={<PanelSkeleton lines={5} />}>
          <DoctorSchedulePanel
            token={token}
            selectedDate={selectedDate}
            onClose={() => setActivePanel("NONE")}
            onUpdated={() => {
              void loadData();
              agendaCal?.refreshCalendar();
            }}
          />
        </Suspense>
      )}

      {/* Feedback alerts */}
      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-clinical-danger-soft px-4 py-3 text-sm text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-lg border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-900 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-200"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{successMsg}</span>
        </div>
      )}

      {cancelDayResult && cancelDayResult.notificaciones_prioritarias.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-clinical-amber-soft p-4 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
          <div className="font-semibold">
            Notificaciones prioritarias H-03 generadas ({cancelDayResult.turnos_afectados} pacientes):
          </div>
          <ul className="mt-2 space-y-1">
            {cancelDayResult.notificaciones_prioritarias.map((n) => (
              <li key={n.id_turno}>
                <span className="font-semibold">{n.paciente_nombre}</span> ({n.telefono_whatsapp}):{" "}
                {n.mensaje_whatsapp_enviado}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Inline Turno / Sobreturno Form */}
      {(activePanel === "TURNO" || activePanel === "SOBRETURNO") && (
        <form
          onSubmit={(e) => void handleCreateAppointment(e)}
          className={`rounded-xl border bg-white p-5 shadow-sm dark:bg-slate-900 ${
            activePanel === "SOBRETURNO"
              ? "border-amber-300 dark:border-amber-700"
              : "border-clinical-teal/40 dark:border-teal-800"
          }`}
        >
          <div className="flex items-center justify-between border-b border-clinical-border pb-3 dark:border-slate-800">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
              {activePanel === "SOBRETURNO"
                ? "Asignar Sobreturno Exclusivo (RN-01 — permite solapamiento controlado)"
                : "Asignar Turno Programado"}
            </h2>
            <button
              type="button"
              onClick={() => setActivePanel("NONE")}
              className="text-xs font-medium text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            >
              Cerrar
            </button>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Paciente *
              </label>
              <select
                required
                value={newTurno.id_paciente}
                onChange={(e) => setNewTurno((f) => ({ ...f, id_paciente: e.target.value }))}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="">Seleccionar paciente...</option>
                {patients.map((p) => (
                  <option key={p.id_paciente} value={p.id_paciente}>
                    {p.nombre_completo} (DNI {p.dni})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Profesional *
              </label>
              <select
                required
                disabled={doctorOnlyMode}
                value={newTurno.id_profesional}
                onChange={(e) => {
                  const prof = professionals.find((p) => p.id_usuario === e.target.value);
                  setNewTurno((f) => ({
                    ...f,
                    id_profesional: e.target.value,
                    id_especialidad: prof?.especialidades[0]?.id_especialidad ?? "",
                  }));
                }}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm disabled:opacity-70 dark:border-slate-700 dark:bg-slate-950"
              >
                {professionals.map((p) => (
                  <option key={p.id_usuario} value={p.id_usuario}>
                    {p.nombre_completo}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Especialidad
              </label>
              <select
                value={newTurno.id_especialidad}
                onChange={(e) => setNewTurno((f) => ({ ...f, id_especialidad: e.target.value }))}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                {(selectedProfObj?.especialidades ?? []).map((esp) => (
                  <option key={esp.id_especialidad} value={esp.id_especialidad}>
                    {esp.nombre}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Hora ({selectedDate}) *
              </label>
              <input
                type="time"
                required
                value={newTurno.hora}
                onChange={(e) => setNewTurno((f) => ({ ...f, hora: e.target.value }))}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm tabular-nums dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
          </div>

          <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
            <input
              type="text"
              placeholder="Observaciones operativas (opcional)"
              value={newTurno.observaciones}
              onChange={(e) => setNewTurno((f) => ({ ...f, observaciones: e.target.value }))}
              className="flex-1 min-w-[240px] rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setActivePanel("NONE")}
                className="rounded-md border border-clinical-border px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200"
              >
                Cancelar
              </button>
              <button
                type="submit"
                disabled={submittingPanel}
                className="rounded-md bg-clinical-teal px-4 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-700"
              >
                {submittingPanel
                  ? "Registrando..."
                  : activePanel === "SOBRETURNO"
                    ? "Confirmar Sobreturno"
                    : "Confirmar Turno"}
              </button>
            </div>
          </div>
        </form>
      )}

      {/* Inline Cancel Day H-03 Form */}
      {activePanel === "CANCEL_DAY" && (
        <form
          onSubmit={(e) => void handleCancelDay(e)}
          className="rounded-xl border border-red-300 bg-clinical-danger-soft/60 p-5 dark:border-red-800 dark:bg-red-950/30"
        >
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-clinical-danger dark:text-red-300" aria-hidden="true" />
            <div className="flex-1">
              <h2 className="text-sm font-bold text-clinical-danger dark:text-red-200">
                Cancelar Jornada por Imprevisto (H-03)
              </h2>
              <p className="mt-1 text-xs text-slate-700 dark:text-slate-300">
                Bloquea toda la jornada del profesional, pasa los turnos activos a{" "}
                <strong>REPROGRAMACION_PENDIENTE</strong> y genera tickets prioritarios con aviso WhatsApp.
              </p>

              <div className="mt-4 grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-200">
                    Profesional
                  </label>
                  <select
                    required
                    disabled={doctorOnlyMode}
                    value={cancelDayForm.id_profesional}
                    onChange={(e) =>
                      setCancelDayForm((f) => ({ ...f, id_profesional: e.target.value }))
                    }
                    className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  >
                    {professionals.map((p) => (
                      <option key={p.id_usuario} value={p.id_usuario}>
                        {p.nombre_completo}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-200">
                    Fecha afectada
                  </label>
                  <input
                    type="date"
                    required
                    value={cancelDayForm.fecha}
                    onChange={(e) => setCancelDayForm((f) => ({ ...f, fecha: e.target.value }))}
                    className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm tabular-nums dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-200">
                    Motivo del imprevisto
                  </label>
                  <input
                    type="text"
                    required
                    minLength={4}
                    value={cancelDayForm.motivo}
                    onChange={(e) => setCancelDayForm((f) => ({ ...f, motivo: e.target.value }))}
                    className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
              </div>

              <div className="mt-4 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setActivePanel("NONE")}
                  className="rounded-md border border-clinical-border bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                >
                  Descartar
                </button>
                <button
                  type="submit"
                  disabled={submittingPanel}
                  className="rounded-md bg-clinical-danger px-4 py-1.5 text-xs font-semibold text-white hover:bg-red-800 disabled:opacity-60"
                >
                  {submittingPanel ? "Ejecutando H-03..." : "Confirmar Cancelación de Jornada"}
                </button>
              </div>
            </div>
          </div>
        </form>
      )}

      {/* Main Split: Appointments Table + Live Waiting Room */}
      <div className="grid gap-5 xl:grid-cols-12">
        {/* Appointments Table (Unified Occupied + Free Slots) */}
        <section className="min-h-[70vh] overflow-hidden rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900 xl:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-clinical-border px-4 py-3 dark:border-slate-800">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                Turnos del {selectedDate}
              </h2>
              <span className="rounded-full bg-sky-100 px-2 py-0.5 text-[11px] font-semibold tabular-nums text-sky-900 dark:bg-sky-950 dark:text-sky-200">
                {appointments.length} ocupado{appointments.length === 1 ? "" : "s"}
              </span>
              <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold tabular-nums text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">
                {freeSlots.length} libre{freeSlots.length === 1 ? "" : "s"}
              </span>
            </div>

            <div
              role="group"
              aria-label="Filtrar franjas del día"
              className="inline-flex rounded-lg border border-clinical-border bg-slate-50 p-0.5 text-xs dark:border-slate-700 dark:bg-slate-950"
            >
              {(
                [
                  { id: "ALL", label: "Todos" },
                  { id: "OCCUPIED", label: "Ocupados" },
                  { id: "FREE", label: "Libres" },
                ] as const
              ).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  aria-pressed={slotFilter === opt.id}
                  onClick={() => setSlotFilter(opt.id)}
                  className={`rounded-md px-2.5 py-1 text-xs font-semibold transition-colors ${
                    slotFilter === opt.id
                      ? "bg-clinical-teal text-white shadow-sm dark:bg-teal-700"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          {loading ? (
            <TableSkeleton rows={6} cols={5} />
          ) : timelineItems.length === 0 ? (
            <div className="p-10 text-center">
              <Clock className="mx-auto h-7 w-7 text-slate-400" aria-hidden="true" />
              <p className="mt-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
                {slotFilter === "FREE"
                  ? "Sin horarios libres disponibles para esta fecha"
                  : slotFilter === "OCCUPIED"
                    ? "Sin turnos ocupados para esta fecha y filtro"
                    : "Sin turnos ni horarios disponibles para esta fecha y filtro"}
              </p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Elegí un día resaltado en el calendario o asigná un sobreturno desde los botones superiores.
              </p>
            </div>
          ) : (
            <>
              {/* Mobile Cards (< md) so Estado & Acción Operativa never overflow on 375px viewports */}
              {isDesktopMd !== true && (
              <div className="divide-y divide-clinical-border dark:divide-slate-800 md:hidden">
                {timelineItems.map((item, idx) => {
                  if (item.kind === "FREE") {
                    const s = item.slot;
                    return (
                      <article
                        key={item.key}
                        className={`space-y-2 bg-emerald-50/40 p-4 dark:bg-emerald-950/20 ${idx >= 4 ? "cv-auto-card" : ""}`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-mono text-sm font-bold tabular-nums text-emerald-900 dark:text-emerald-200">
                            {formatTimeAR(s.fecha_hora_inicio)}
                          </span>
                          <span className="inline-flex items-center rounded-full border border-emerald-300 bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                            Libre
                          </span>
                        </div>
                        <div className="text-xs font-medium text-emerald-800 dark:text-emerald-200">
                          Horario disponible · {s.profesional_nombre} ({s.especialidad} · {s.duracion_minutos} min)
                        </div>
                        <div className="pt-0.5">
                          <button
                            type="button"
                            onClick={() => handlePickFreeSlot(s)}
                            className="inline-flex items-center gap-1 rounded-md border border-emerald-400 bg-white px-2.5 py-1 text-xs font-semibold text-emerald-800 hover:bg-emerald-50 dark:border-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-200 dark:hover:bg-emerald-900/60"
                          >
                            <CalendarPlus className="h-3 w-3" aria-hidden="true" />
                            + Asignar
                          </button>
                        </div>
                      </article>
                    );
                  }

                  const t = item.turno;
                  const isBusy = busyId === t.id_turno;
                  return (
                    <article
                      key={item.key}
                      className={`space-y-2.5 p-4 ${idx >= 4 ? "cv-auto-card" : ""}`}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-sm font-bold tabular-nums text-slate-900 dark:text-slate-100">
                            {formatTimeAR(t.fecha_hora_inicio)}
                          </span>
                          {t.es_sobreturno && (
                            <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-amber-900 dark:bg-amber-950 dark:text-amber-300">
                              Sobreturno
                            </span>
                          )}
                        </div>
                        <TurnoStatusPill estado={t.estado} />
                      </div>

                      <div>
                        <div className="text-sm font-medium text-slate-900 dark:text-slate-100">
                          {t.paciente_nombre}
                        </div>
                        <div className="font-mono text-xs tabular-nums text-slate-500 dark:text-slate-400">
                          DNI {t.paciente_dni}
                        </div>
                        <div className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">
                          {t.profesional_nombre} · {t.especialidad_nombre ?? "Consulta"} ({t.canal_origen})
                        </div>
                      </div>

                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {(t.estado === "RESERVADO" || t.estado === "CONFIRMADO") && (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => void handleWaitingAction(t.id_turno, "check-in")}
                            className="rounded-md bg-clinical-teal px-2.5 py-1 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-700"
                          >
                            Marcar Llegada
                          </button>
                        )}
                        {t.estado === "RESERVADO" && (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => void handleQuickTransition(t.id_turno, "CONFIRMADO")}
                            className="rounded-md border border-clinical-border px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                          >
                            Confirmar
                          </button>
                        )}
                        {t.estado === "EN_SALA_DE_ESPERA" && (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => void handleWaitingAction(t.id_turno, "call")}
                            className="rounded-md bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                          >
                            Pasar a Atención
                          </button>
                        )}
                        {t.estado === "EN_ATENCION" && isMedico && (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => void handleWaitingAction(t.id_turno, "finish")}
                            className="rounded-md bg-emerald-700 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
                          >
                            Finalizar
                          </button>
                        )}
                        {canReadHce && (
                          <button
                            type="button"
                            onClick={() => openHce(t.id_paciente)}
                            className="inline-flex items-center gap-1 rounded-md border border-clinical-teal/40 bg-teal-50 px-2 py-1 text-xs font-semibold text-clinical-teal hover:bg-teal-100 dark:border-teal-800 dark:bg-teal-950/50 dark:text-teal-300"
                          >
                            <ClipboardList className="h-3 w-3" aria-hidden="true" />
                            HCE
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() =>
                            setAttContext({
                              patientId: t.id_paciente,
                              patientName: t.paciente_nombre,
                              turnoId: t.id_turno,
                            })
                          }
                          title="Ver adjuntos administrativos"
                          className="inline-flex items-center gap-1 rounded-md border border-clinical-border px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                        >
                          <Paperclip className="h-3 w-3" aria-hidden="true" />
                          Orden
                        </button>
                        {(t.estado === "RESERVADO" ||
                          t.estado === "CONFIRMADO" ||
                          t.estado === "EN_SALA_DE_ESPERA") && (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => void handleWaitingAction(t.id_turno, "no-show")}
                            className="rounded-md border border-clinical-border px-2 py-1 text-xs font-medium text-slate-500 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-400 dark:hover:bg-slate-800"
                          >
                            Ausente
                          </button>
                        )}
                      </div>
                    </article>
                  );
                })}
              </div>
              )}

              {/* Desktop Table (>= md) */}
              {isDesktopMd !== false && (
              <div className="hidden overflow-x-auto md:block">
                <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-clinical-border bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                    <th className="px-3.5 py-2.5">Hora</th>
                    <th className="px-3.5 py-2.5">Paciente / DNI</th>
                    <th className="px-3.5 py-2.5">Médico / Canal</th>
                    <th className="px-3.5 py-2.5">Estado</th>
                    <th className="px-3.5 py-2.5 text-right">Acción Operativa</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-clinical-border dark:divide-slate-800">
                  {timelineItems.map((item, idx) => {
                    if (item.kind === "FREE") {
                      const s = item.slot;
                      return (
                        <tr
                          key={item.key}
                          className={`bg-emerald-50/40 hover:bg-emerald-50/80 dark:bg-emerald-950/20 dark:hover:bg-emerald-950/35 ${idx >= 8 ? "cv-auto-row" : ""}`}
                        >
                          <td className="px-3.5 py-2.5 align-middle">
                            <div className="font-mono text-sm font-bold tabular-nums text-emerald-900 dark:text-emerald-200">
                              {formatTimeAR(s.fecha_hora_inicio)}
                            </div>
                          </td>
                          <td className="px-3.5 py-2.5 align-middle">
                            <div className="text-xs font-medium text-emerald-800 dark:text-emerald-300">
                              Horario disponible
                            </div>
                          </td>
                          <td className="px-3.5 py-2.5 align-middle">
                            <div className="text-xs font-medium text-slate-800 dark:text-slate-200">
                              {s.profesional_nombre}
                            </div>
                            <div className="text-xs text-slate-500 dark:text-slate-400">
                              {s.especialidad} · {s.duracion_minutos} min
                            </div>
                          </td>
                          <td className="px-3.5 py-2.5 align-middle">
                            <span className="inline-flex items-center rounded-full border border-emerald-300 bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                              Libre
                            </span>
                          </td>
                          <td className="px-3.5 py-2.5 text-right align-middle">
                            <button
                              type="button"
                              onClick={() => handlePickFreeSlot(s)}
                              className="inline-flex items-center gap-1 rounded-md border border-emerald-400 bg-white px-2.5 py-1 text-xs font-semibold text-emerald-800 transition-colors hover:bg-emerald-50 dark:border-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-200 dark:hover:bg-emerald-900/60"
                            >
                              <CalendarPlus className="h-3 w-3" aria-hidden="true" />
                              + Asignar
                            </button>
                          </td>
                        </tr>
                      );
                    }

                    const t = item.turno;
                    const isBusy = busyId === t.id_turno;
                    return (
                      <tr
                        key={item.key}
                        className={`hover:bg-slate-50/70 dark:hover:bg-slate-800/40 ${idx >= 8 ? "cv-auto-row" : ""}`}
                      >
                        <td className="px-3.5 py-3 align-top">
                          <div className="font-mono text-sm font-bold tabular-nums text-slate-900 dark:text-slate-100">
                            {formatTimeAR(t.fecha_hora_inicio)}
                          </div>
                          {t.es_sobreturno && (
                            <span className="mt-1 inline-block rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-amber-900 dark:bg-amber-950 dark:text-amber-300">
                              Sobreturno
                            </span>
                          )}
                        </td>
                        <td className="px-3.5 py-3 align-top">
                          <div className="font-medium text-slate-900 dark:text-slate-100">
                            {t.paciente_nombre}
                          </div>
                          <div className="font-mono text-xs tabular-nums text-slate-500 dark:text-slate-400">
                            DNI {t.paciente_dni}
                          </div>
                        </td>
                        <td className="px-3.5 py-3 align-top">
                          <div className="text-xs font-medium text-slate-800 dark:text-slate-200">
                            {t.profesional_nombre}
                          </div>
                          <div className="text-xs text-slate-500 dark:text-slate-400">
                            {t.especialidad_nombre ?? "Consulta"} · {t.canal_origen}
                          </div>
                        </td>
                        <td className="px-3.5 py-3 align-top">
                          <TurnoStatusPill estado={t.estado} />
                        </td>
                        <td className="px-3.5 py-3 align-top">
                          <div className="flex flex-wrap justify-end gap-1.5">
                            {(t.estado === "RESERVADO" || t.estado === "CONFIRMADO") && (
                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() => void handleWaitingAction(t.id_turno, "check-in")}
                                className="rounded-md bg-clinical-teal px-2.5 py-1 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-700"
                              >
                                Marcar Llegada
                              </button>
                            )}
                            {t.estado === "RESERVADO" && (
                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() => void handleQuickTransition(t.id_turno, "CONFIRMADO")}
                                className="rounded-md border border-clinical-border px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                              >
                                Confirmar
                              </button>
                            )}
                            {t.estado === "EN_SALA_DE_ESPERA" && (
                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() => void handleWaitingAction(t.id_turno, "call")}
                                className="rounded-md bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                              >
                                Pasar a Atención
                              </button>
                            )}
                            {t.estado === "EN_ATENCION" && isMedico && (
                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() => void handleWaitingAction(t.id_turno, "finish")}
                                className="rounded-md bg-emerald-700 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
                              >
                                Finalizar
                              </button>
                            )}
                            {canReadHce && (
                              <button
                                type="button"
                                onClick={() => openHce(t.id_paciente)}
                                className="inline-flex items-center gap-1 rounded-md border border-clinical-teal/40 bg-teal-50 px-2 py-1 text-xs font-semibold text-clinical-teal hover:bg-teal-100 dark:border-teal-800 dark:bg-teal-950/50 dark:text-teal-300"
                              >
                                <ClipboardList className="h-3 w-3" aria-hidden="true" />
                                HCE
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() =>
                                setAttContext({
                                  patientId: t.id_paciente,
                                  patientName: t.paciente_nombre,
                                  turnoId: t.id_turno,
                                })
                              }
                              title="Ver adjuntos administrativos"
                              className="inline-flex items-center gap-1 rounded-md border border-clinical-border px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                            >
                              <Paperclip className="h-3 w-3" aria-hidden="true" />
                              Orden
                            </button>
                            {(t.estado === "RESERVADO" ||
                              t.estado === "CONFIRMADO" ||
                              t.estado === "EN_SALA_DE_ESPERA") && (
                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() => void handleWaitingAction(t.id_turno, "no-show")}
                                className="rounded-md border border-clinical-border px-2 py-1 text-xs font-medium text-slate-500 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-400 dark:hover:bg-slate-800"
                              >
                                Ausente
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              </div>
              )}
            </>
          )}
        </section>

        {/* Live Waiting Room Side Panel (RF-05) */}
        <aside className="space-y-4 xl:col-span-4">
          <section className="contain-panel rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-clinical-border px-4 py-3 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <UserCheck className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Sala de Espera en Vivo
                </h2>
              </div>
              <span className="rounded-full bg-sky-100 px-2 py-0.5 text-xs font-bold tabular-nums text-sky-900 dark:bg-sky-950 dark:text-sky-200">
                {waitingRoom?.en_sala_de_espera.length ?? 0} esperando
              </span>
            </div>

            {loading || !waitingRoom ? (
              <PanelSkeleton lines={4} />
            ) : (
              <div className="divide-y divide-clinical-border dark:divide-slate-800">
                {/* Currently in Consultation */}
                <div className="p-4">
                  <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-indigo-700 dark:text-indigo-300">
                    <Stethoscope className="h-3.5 w-3.5" aria-hidden="true" />
                    En Consultorio ({waitingRoom.en_atencion.length})
                  </div>
                  {waitingRoom.en_atencion.length === 0 ? (
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Ningún paciente en consulta actualmente.
                    </p>
                  ) : (
                    <ul className="space-y-2">
                      {waitingRoom.en_atencion.map((item) => (
                        <li
                          key={item.id_turno}
                          className="rounded-lg border border-indigo-200 bg-indigo-50/60 p-3 dark:border-indigo-900 dark:bg-indigo-950/30"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                                {item.paciente_nombre}
                              </div>
                              <div className="text-xs text-slate-600 dark:text-slate-300">
                                {item.profesional_nombre} · {item.obra_social_prepaga ?? "Particular"}
                              </div>
                            </div>
                            {canReadHce && (
                              <button
                                type="button"
                                onClick={() => openHce(item.id_paciente)}
                                className="rounded-md bg-clinical-teal px-2.5 py-1 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-700"
                              >
                                Abrir HCE
                              </button>
                            )}
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                {/* Waiting in Lobby */}
                <div className="p-4">
                  <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">
                    Esperando llamado ({waitingRoom.en_sala_de_espera.length})
                  </div>
                  {waitingRoom.en_sala_de_espera.length === 0 ? (
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      No hay pacientes en sala de espera. Marcá "Llegada" en la agenda cuando ingresen.
                    </p>
                  ) : (
                    <ul className="space-y-2.5">
                      {waitingRoom.en_sala_de_espera.map((item) => (
                        <li
                          key={item.id_turno}
                          className="rounded-lg border border-clinical-border p-3 dark:border-slate-800"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                                {item.paciente_nombre}
                              </div>
                              <div className="text-xs text-slate-500 dark:text-slate-400">
                                Llegó {formatTimeAR(item.hora_llegada_sala)} ·{" "}
                                <span className="font-semibold tabular-nums text-sky-700 dark:text-sky-300">
                                  {item.minutos_espera} min espera
                                </span>
                              </div>
                              <div className="text-xs text-slate-500 dark:text-slate-400">
                                {item.profesional_nombre}
                              </div>
                            </div>
                            <div className="flex flex-col gap-1.5">
                              <button
                                type="button"
                                disabled={busyId === item.id_turno}
                                onClick={() => void handleWaitingAction(item.id_turno, "call")}
                                className="rounded-md bg-clinical-teal px-2.5 py-1 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-700"
                              >
                                Llamar
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  setAttContext({
                                    patientId: item.id_paciente,
                                    patientName: item.paciente_nombre,
                                    turnoId: item.id_turno,
                                  })
                                }
                                className="rounded-md border border-clinical-border px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200"
                              >
                                Ver Orden
                              </button>
                            </div>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            )}
          </section>
        </aside>
      </div>

      {attContext && (
        <Suspense fallback={null}>
          <AdminAttachmentsDrawer
            patientId={attContext.patientId}
            patientName={attContext.patientName}
            turnoId={attContext.turnoId}
            onClose={() => setAttContext(null)}
          />
        </Suspense>
      )}
    </div>
  );
}
