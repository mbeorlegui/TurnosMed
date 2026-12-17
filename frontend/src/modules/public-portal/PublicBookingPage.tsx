import { useCallback, useEffect, useMemo, useState, type ChangeEvent, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Calendar,
  CheckCircle2,
  Clock,
  Lock,
  MessageSquare,
  Moon,
  Paperclip,
  RotateCcw,
  Sun,
  Upload,
} from "lucide-react";

import {
  MonthCalendar,
  parseIsoYearMonth,
  type CalendarDayVisualInfo,
} from "../../components/MonthCalendar";
import { PanelSkeleton } from "../../components/Skeleton";
import { TurnosMedLogo } from "../../components/TurnosMedLogo";
import { useTheme } from "../../context/ThemeContext";
import {
  ApiError,
  apiPublicAvailability,
  apiPublicAvailabilityCalendar,
  apiPublicCancelAppointment,
  apiPublicConfirmHold,
  apiPublicCreateHold,
  apiPublicProfessionals,
  apiPublicSpecialties,
  apiPublicUploadAttachment,
} from "../../lib/api";
import {
  addDaysIsoDate,
  formatCountdown,
  formatDateAR,
  formatDateTimeAR,
  formatTimeAR,
  isValidIsoDate,
  todayIsoDate,
  validateAttachmentFile,
} from "../../lib/format";
import type {
  EspecialidadResponse,
  ProfesionalPublicResponse,
  PublicCancelResponse,
  SlotDisponibleResponse,
  TurnoResponse,
} from "../../types/api";

const STEP_LABELS = [
  "1. Tus datos",
  "2. Especialidad y Médico",
  "3. Horario (TTL 05:00)",
  "4. Adjunto (Opcional)",
  "5. Confirmación",
];

export function PublicBookingPage() {
  const { isDark, toggleTheme } = useTheme();
  const [step, setStep] = useState<1 | 2 | 3 | 4 | 5>(1);

  // Step 1: Patient identity
  const [dni, setDni] = useState("");
  const [nombre, setNombre] = useState("");
  const [telefono, setTelefono] = useState("+54911");
  const [obraSocial, setObraSocial] = useState("");
  const [nroAfiliado, setNroAfiliado] = useState("");

  // Step 2: Specialty & Doctor
  const [specialties, setSpecialties] = useState<EspecialidadResponse[]>([]);
  const [professionals, setProfessionals] = useState<ProfesionalPublicResponse[]>([]);
  const [selectedSpecialtyId, setSelectedSpecialtyId] = useState("");
  const [selectedProfId, setSelectedProfId] = useState("");
  const [loadingCatalog, setLoadingCatalog] = useState(false);

  // Step 3: Anonymous availability & Atomic Hold (RN-02 / CA-01)
  const [fromDate, setFromDate] = useState(todayIsoDate);
  const [singleDayMode, setSingleDayMode] = useState(false);
  const initialYM = parseIsoYearMonth(todayIsoDate());
  const [calYear, setCalYear] = useState(initialYM.year);
  const [calMonth, setCalMonth] = useState(initialYM.month);
  const [publicCalInfo, setPublicCalInfo] = useState<Record<string, CalendarDayVisualInfo>>({});
  const [loadingCal, setLoadingCal] = useState(false);
  const [slots, setSlots] = useState<SlotDisponibleResponse[]>([]);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [holdingSlot, setHoldingSlot] = useState<string | null>(null);
  const [collisionSuggestions, setCollisionSuggestions] = useState<SlotDisponibleResponse[]>([]);
  const [heldTurno, setHeldTurno] = useState<TurnoResponse | null>(null);
  const [ttlSeconds, setTtlSeconds] = useState<number>(300);

  // Step 4: Optional attachment (RF-07)
  const [attachmentFile, setAttachmentFile] = useState<File | null>(null);
  const [attachmentUploadedName, setAttachmentUploadedName] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [releasingHold, setReleasingHold] = useState(false);

  // Step 5: Confirmed voucher + optional RN-06 cancel demo
  const [confirmedTurno, setConfirmedTurno] = useState<TurnoResponse | null>(null);
  const [cancelResult, setCancelResult] = useState<PublicCancelResponse | null>(null);
  const [cancelling, setCancelling] = useState(false);

  const [error, setError] = useState<string | null>(null);

  // Load specialties & doctors lazily when entering Step 2 (avoids blocking/failing on Step 1)
  const [catalogLoaded, setCatalogLoaded] = useState(false);
  useEffect(() => {
    if (step !== 2 || catalogLoaded) return;
    setLoadingCatalog(true);
    Promise.all([apiPublicSpecialties(), apiPublicProfessionals()])
      .then(([sp, pr]) => {
        setSpecialties(sp);
        setProfessionals(pr);
        setCatalogLoaded(true);
      })
      .catch((err) =>
        setError(err instanceof Error ? err.message : "No se pudo cargar el listado de especialidades.")
      )
      .finally(() => setLoadingCatalog(false));
  }, [step, catalogLoaded]);

  // Load slots when entering Step 3 or changing filters
  const loadSlots = useCallback(async (preserveError = false) => {
    if (!isValidIsoDate(fromDate)) {
      setSlots([]);
      setLoadingSlots(false);
      return;
    }
    setLoadingSlots(true);
    if (!preserveError) {
      setError(null);
    }
    try {
      const list = await apiPublicAvailability({
        fecha_desde: fromDate,
        fecha_hasta: singleDayMode ? fromDate : addDaysIsoDate(fromDate, 14),
        id_especialidad: selectedSpecialtyId || undefined,
        id_profesional: selectedProfId || undefined,
        max_slots: 40,
      });
      setSlots(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron consultar los horarios libres.");
    } finally {
      setLoadingSlots(false);
    }
  }, [fromDate, singleDayMode, selectedSpecialtyId, selectedProfId]);

  useEffect(() => {
    if (step === 3) {
      void loadSlots();
    }
  }, [step, loadSlots]);

  // Load anonymous monthly availability summary for Step 3 colored calendar
  useEffect(() => {
    if (step !== 3) return;
    let cancelled = false;
    setLoadingCal(true);
    apiPublicAvailabilityCalendar({
      year: calYear,
      month: calMonth,
      id_especialidad: selectedSpecialtyId || undefined,
      id_profesional: selectedProfId || undefined,
    })
      .then((res) => {
        if (cancelled) return;
        const map: Record<string, CalendarDayVisualInfo> = {};
        for (const d of res.days) {
          map[d.fecha] = { free: d.slots_libres, hasSchedule: d.tiene_agenda };
        }
        setPublicCalInfo(map);
      })
      .catch(() => {
        if (!cancelled) setPublicCalInfo({});
      })
      .finally(() => {
        if (!cancelled) setLoadingCal(false);
      });
    return () => {
      cancelled = true;
    };
  }, [step, calYear, calMonth, selectedSpecialtyId, selectedProfId]);

  const formattedSelectedFrom = useMemo(() => {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(fromDate);
    return m ? `${m[3]}/${m[2]}/${m[1]}` : fromDate;
  }, [fromDate]);

  // Live 05:00 TTL countdown while hold is active (Step 4)
  useEffect(() => {
    if (!heldTurno?.bloqueo_expira_en || step !== 4) return;
    const computeRemaining = () => {
      const expiresMs = new Date(heldTurno.bloqueo_expira_en!).getTime();
      return Math.max(0, Math.floor((expiresMs - Date.now()) / 1000));
    };
    setTtlSeconds(computeRemaining());
    const id = window.setInterval(() => {
      const rem = computeRemaining();
      setTtlSeconds(rem);
      if (rem === 0) {
        window.clearInterval(id);
      }
    }, 1000);
    return () => window.clearInterval(id);
  }, [heldTurno, step]);

  const handleStep1Continue = (e: FormEvent) => {
    e.preventDefault();
    const digits = dni.replace(/\D/g, "");
    if (digits.length < 6 || digits.length > 20) {
      setError("Ingresá un DNI válido de entre 6 y 20 dígitos.");
      return;
    }
    const cleanName = nombre.trim();
    if (cleanName.length < 2 || cleanName.length > 120) {
      setError("Ingresá tu nombre y apellido completo (entre 2 y 120 caracteres).");
      return;
    }
    const cleanTel = telefono.trim();
    if (cleanTel.length < 8 || cleanTel.length > 32) {
      setError("Ingresá un número de teléfono WhatsApp válido (entre 8 y 32 caracteres).");
      return;
    }
    if (obraSocial.trim().length > 120) {
      setError("La Obra Social / Prepaga no puede superar los 120 caracteres.");
      return;
    }
    if (nroAfiliado.trim().length > 60) {
      setError("El número de afiliado no puede superar los 60 caracteres.");
      return;
    }
    setError(null);
    setStep(2);
  };

  const handleSelectSlot = async (slot: SlotDisponibleResponse) => {
    setHoldingSlot(slot.fecha_hora_inicio);
    setError(null);
    setCollisionSuggestions([]);
    try {
      const hold = await apiPublicCreateHold({
        dni: dni.replace(/\D/g, ""),
        nombre_completo: nombre.trim(),
        telefono_whatsapp: telefono.trim(),
        obra_social_prepaga: obraSocial.trim() || null,
        nro_afiliado: nroAfiliado.trim() || null,
        id_profesional: slot.id_profesional,
        id_especialidad: slot.id_especialidad,
        fecha_hora_inicio: slot.fecha_hora_inicio,
        canal_origen: "WEB",
      });
      setHeldTurno(hold);
      setStep(4);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && err.payload && typeof err.payload === "object") {
        const detail = (err.payload as Record<string, unknown>).detail as Record<string, unknown> | undefined;
        if (detail && Array.isArray(detail.next_available_slots)) {
          setCollisionSuggestions(detail.next_available_slots as SlotDisponibleResponse[]);
        }
      }
      setError(
        err instanceof Error
          ? err.message
          : "Ese horario acaba de ser tomado por otro paciente. Elegí una de las alternativas disponibles."
      );
      void loadSlots(true);
    } finally {
      setHoldingSlot(null);
    }
  };

  const handleFilePick = (e: ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] ?? null;
    e.target.value = "";
    if (!f) return;
    const valErr = validateAttachmentFile(f);
    if (valErr) {
      setError(valErr);
      setAttachmentFile(null);
      return;
    }
    setError(null);
    setAttachmentFile(f);
  };

  const handleFinalizeBooking = async (skipAttachment: boolean) => {
    if (!heldTurno) return;
    if (ttlSeconds <= 0) {
      setError("El bloqueo temporal de 5 minutos expiró. Volvé al paso 3 y seleccioná un horario disponible.");
      return;
    }

    setConfirming(true);
    setError(null);
    try {
      let uploadedName: string | null = null;
      if (!skipAttachment && attachmentFile) {
        const doc = await apiPublicUploadAttachment(heldTurno.id_turno, {
          file: attachmentFile,
          dni: dni.replace(/\D/g, ""),
          categoria: "ADMINISTRATIVO",
        });
        uploadedName = doc.nombre_archivo_original;
      }
      const confirmed = await apiPublicConfirmHold(heldTurno.id_turno, dni.replace(/\D/g, ""));
      setAttachmentUploadedName(uploadedName);
      setConfirmedTurno(confirmed);
      setStep(5);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo confirmar el turno.");
    } finally {
      setConfirming(false);
    }
  };

  const handleCancelBookedTurno = async () => {
    if (!confirmedTurno) return;
    setCancelling(true);
    setError(null);
    try {
      const res = await apiPublicCancelAppointment(
        confirmedTurno.id_turno,
        dni.replace(/\D/g, ""),
        "Cancelación solicitada por paciente desde Portal Web"
      );
      setCancelResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo procesar la cancelación.");
    } finally {
      setCancelling(false);
    }
  };

  const handleReleaseHoldAndBack = async () => {
    if (heldTurno && ttlSeconds > 0) {
      setReleasingHold(true);
      try {
        await apiPublicCancelAppointment(
          heldTurno.id_turno,
          dni.replace(/\D/g, ""),
          "Cambio de horario antes de confirmar desde Portal Web"
        );
      } catch {
        // Ignore if hold already expired or was released
      } finally {
        setReleasingHold(false);
      }
    }
    setHeldTurno(null);
    setAttachmentFile(null);
    setError(null);
    setStep(3);
  };

  const resetAll = () => {
    setStep(1);
    setHeldTurno(null);
    setConfirmedTurno(null);
    setAttachmentFile(null);
    setAttachmentUploadedName(null);
    setCancelResult(null);
    setCollisionSuggestions([]);
    setError(null);
  };

  const filteredProfs = selectedSpecialtyId
    ? professionals.filter((p) => p.especialidades.some((e) => e.id_especialidad === selectedSpecialtyId))
    : professionals;
  const hasNoProfessionalsForSpecialty = Boolean(selectedSpecialtyId) && filteredProfs.length === 0;

  return (
    <div className="flex min-h-screen flex-col bg-clinical-surface text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="border-b border-slate-800 bg-clinical-navy text-white dark:bg-slate-900">
        <div className="mx-auto flex h-14 max-w-5xl items-center justify-between gap-4 px-4 sm:px-6">
          <TurnosMedLogo tone="on-dark" size="md" subtitle="Reserva Online" />

          <nav className="flex shrink-0 items-center gap-2 text-xs sm:text-sm" aria-label="Navegación pública">
            <Link
              to="/whatsapp-sim"
              aria-label="Abrir Simulador WhatsApp"
              className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-md border border-slate-700 px-2.5 py-1.5 font-medium text-slate-200 hover:bg-slate-800 sm:px-3"
            >
              <MessageSquare className="h-3.5 w-3.5 text-teal-300" aria-hidden="true" />
              <span className="hidden sm:inline">Simulador WhatsApp</span>
            </Link>
            <Link
              to="/login"
              className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-md bg-slate-800 px-2.5 py-1.5 font-medium text-slate-100 hover:bg-slate-700 sm:px-3"
            >
              <Lock className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Personal</span>
            </Link>
            <button
              type="button"
              onClick={toggleTheme}
              aria-pressed={isDark}
              aria-label={isDark ? "Cambiar a modo claro" : "Cambiar a modo nocturno"}
              className="inline-flex items-center justify-center rounded-md border border-slate-700 bg-slate-800/80 p-1.5 text-slate-100 hover:bg-slate-700"
            >
              {isDark ? (
                <Sun className="h-4 w-4 text-amber-300" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4 text-teal-300" aria-hidden="true" />
              )}
            </button>
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-8 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-50 sm:text-2xl">
              Reservá tu Turno Médico Online
            </h1>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
              Grilla horaria en tiempo real con reserva atómica temporal de 5 minutos (sin crear cuenta).
            </p>
          </div>
          {step > 1 && (
            <button
              type="button"
              onClick={resetAll}
              className="inline-flex items-center gap-1.5 rounded-lg border border-clinical-border bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reiniciar
            </button>
          )}
        </div>

        {/* 5-Step Progress Bar */}
        <ol className="mt-6 grid grid-cols-2 gap-2 sm:grid-cols-5" aria-label="Pasos de reserva">
          {STEP_LABELS.map((label, idx) => {
            const num = (idx + 1) as 1 | 2 | 3 | 4 | 5;
            const active = step === num;
            const done = step > num;
            return (
              <li
                key={label}
                className={`rounded-lg border px-3 py-2 text-xs font-semibold ${
                  num === 5 ? "col-span-2 sm:col-span-1" : ""
                } ${
                  active
                    ? "border-clinical-teal bg-teal-50 text-clinical-teal dark:border-teal-500 dark:bg-teal-950/60 dark:text-teal-200"
                    : done
                      ? "border-teal-200 bg-white text-teal-700 dark:border-teal-900 dark:bg-slate-900 dark:text-teal-300"
                      : "border-clinical-border bg-white/60 text-slate-500 dark:border-slate-800 dark:bg-slate-900/50 dark:text-slate-400"
                }`}
              >
                {label}
              </li>
            );
          })}
        </ol>

        {/* Visible TTL 05:00 Hold Countdown Banner on Step 4 */}
        {step === 4 && heldTurno && (
          <div
            role="status"
            className={`mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3 text-sm ${
              ttlSeconds <= 0
                ? "border-red-300 bg-clinical-danger-soft text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
                : ttlSeconds <= 60
                  ? "border-amber-300 bg-clinical-amber-soft text-amber-950 dark:border-amber-700 dark:bg-amber-950/50 dark:text-amber-100"
                  : "border-teal-200 bg-teal-50 text-teal-950 dark:border-teal-800 dark:bg-teal-950/50 dark:text-teal-100"
            }`}
          >
            <div className="flex items-center gap-2 font-medium">
              <Clock className="h-4 w-4 shrink-0" aria-hidden="true" />
              {ttlSeconds > 0 ? (
                <span>
                  Horario pre-reservado para <strong>{formatDateTimeAR(heldTurno.fecha_hora_inicio)}</strong> con{" "}
                  <strong>{heldTurno.profesional_nombre}</strong>.
                </span>
              ) : (
                <span>El bloqueo temporal de 5 minutos expiró. Seleccioná nuevamente un horario libre.</span>
              )}
            </div>
            <div className="rounded-md bg-white/90 px-3 py-1 font-mono text-sm font-bold tabular-nums text-slate-900 dark:bg-slate-900 dark:text-teal-300">
              TTL {formatCountdown(ttlSeconds)}
            </div>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mt-5 flex items-start gap-2.5 rounded-xl border border-red-200 bg-clinical-danger-soft px-4 py-3 text-sm text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {collisionSuggestions.length > 0 && step === 3 && (
          <div className="mt-4 rounded-xl border border-amber-300 bg-clinical-amber-soft p-4 dark:border-amber-700 dark:bg-amber-950/40">
            <div className="text-xs font-bold text-amber-950 dark:text-amber-100">
              Horarios alternativos inmediatos sugeridos:
            </div>
            <div className="mt-2 flex flex-wrap gap-2">
              {collisionSuggestions.map((s) => (
                <button
                  key={`${s.id_profesional}-${s.fecha_hora_inicio}`}
                  type="button"
                  onClick={() => void handleSelectSlot(s)}
                  className="rounded-md border border-amber-400 bg-white px-3 py-1.5 text-xs font-semibold tabular-nums text-slate-900 hover:bg-amber-50 dark:bg-slate-900 dark:text-slate-100"
                >
                  {formatDateAR(s.fecha_hora_inicio)} · {formatTimeAR(s.fecha_hora_inicio)}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Step Workspace Card */}
        <section className="mt-5 rounded-xl border border-clinical-border bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          {/* STEP 1 */}
          {step === 1 && (
            <form onSubmit={handleStep1Continue} className="space-y-4">
              <h2 className="text-base font-semibold text-slate-900 dark:text-slate-50">
                Ingresá tus datos de identificación
              </h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="pub-dni" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                    DNI (sin puntos) *
                  </label>
                  <input
                    id="pub-dni"
                    type="text"
                    inputMode="numeric"
                    required
                    maxLength={20}
                    placeholder="Ej. 30111222"
                    value={dni}
                    onChange={(e) => setDni(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-clinical-border bg-white px-3.5 py-2 text-sm tabular-nums dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <div>
                  <label htmlFor="pub-tel" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Teléfono WhatsApp *
                  </label>
                  <input
                    id="pub-tel"
                    type="tel"
                    required
                    maxLength={32}
                    placeholder="+5491155550101"
                    value={telefono}
                    onChange={(e) => setTelefono(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-clinical-border bg-white px-3.5 py-2 text-sm tabular-nums dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="pub-name" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Nombre y Apellido *
                </label>
                <input
                  id="pub-name"
                  type="text"
                  required
                  maxLength={120}
                  placeholder="Ej. María López"
                  value={nombre}
                  onChange={(e) => setNombre(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-clinical-border bg-white px-3.5 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="pub-os" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Obra Social / Prepaga (opcional)
                  </label>
                  <input
                    id="pub-os"
                    type="text"
                    maxLength={120}
                    placeholder="OSDE / Swiss Medical / Particular"
                    value={obraSocial}
                    onChange={(e) => setObraSocial(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-clinical-border bg-white px-3.5 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <div>
                  <label htmlFor="pub-afil" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Nro. de Afiliado (opcional)
                  </label>
                  <input
                    id="pub-afil"
                    type="text"
                    maxLength={60}
                    placeholder="Ej. 45-123456"
                    value={nroAfiliado}
                    onChange={(e) => setNroAfiliado(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-clinical-border bg-white px-3.5 py-2 text-sm tabular-nums dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
              </div>
              <div className="flex justify-end pt-2">
                <button
                  type="submit"
                  className="inline-flex items-center gap-2 rounded-lg bg-clinical-teal px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 dark:bg-teal-700"
                >
                  Continuar
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
              </div>
            </form>
          )}

          {/* STEP 2 */}
          {step === 2 && (
            <div className="space-y-5">
              <h2 className="text-base font-semibold text-slate-900 dark:text-slate-50">
                Elegí la especialidad y profesional
              </h2>

              {loadingCatalog ? (
                <PanelSkeleton lines={4} />
              ) : (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label htmlFor="pub-esp" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                      Especialidad
                    </label>
                    <select
                      id="pub-esp"
                      value={selectedSpecialtyId}
                      onChange={(e) => {
                        setSelectedSpecialtyId(e.target.value);
                        setSelectedProfId("");
                      }}
                      className="mt-1.5 w-full rounded-lg border border-clinical-border bg-white px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-950"
                    >
                      <option value="">Todas las especialidades</option>
                      {specialties.map((s) => (
                        <option key={s.id_especialidad} value={s.id_especialidad}>
                          {s.nombre}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label htmlFor="pub-prof" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                      Profesional
                    </label>
                    <select
                      id="pub-prof"
                      value={selectedProfId}
                      disabled={hasNoProfessionalsForSpecialty}
                      onChange={(e) => setSelectedProfId(e.target.value)}
                      className="mt-1.5 w-full rounded-lg border border-clinical-border bg-white px-3 py-2.5 text-sm disabled:cursor-not-allowed disabled:bg-slate-100 disabled:text-slate-500 dark:border-slate-700 dark:bg-slate-950 dark:disabled:bg-slate-900"
                    >
                      {hasNoProfessionalsForSpecialty ? (
                        <option value="">Sin profesionales con agenda disponible</option>
                      ) : (
                        <>
                          <option value="">Cualquier profesional disponible</option>
                          {filteredProfs.map((p) => (
                            <option key={p.id_usuario} value={p.id_usuario}>
                              {p.nombre_completo} · Mat. {p.numero_matricula}
                            </option>
                          ))}
                        </>
                      )}
                    </select>
                  </div>
                </div>
              )}

              {!loadingCatalog && hasNoProfessionalsForSpecialty && (
                <div
                  role="status"
                  className="flex items-start gap-2.5 rounded-lg border border-amber-300 bg-clinical-amber-soft px-4 py-3 text-xs text-amber-950 dark:border-amber-700 dark:bg-amber-950/50 dark:text-amber-100"
                >
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>
                    Esta especialidad no tiene profesionales con agenda disponible actualmente. Elegí otra especialidad o consultá con Recepción por WhatsApp.
                  </span>
                </div>
              )}

              <div className="flex justify-between pt-2">
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-clinical-border px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200"
                >
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                  Volver
                </button>
                <button
                  type="button"
                  disabled={loadingCatalog || hasNoProfessionalsForSpecialty}
                  onClick={() => setStep(3)}
                  className="inline-flex items-center gap-2 rounded-lg bg-clinical-teal px-5 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-50 dark:bg-teal-700"
                >
                  Ver Horarios Disponibles
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
              </div>
            </div>
          )}

          {/* STEP 3 */}
          {step === 3 && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-base font-semibold text-slate-900 dark:text-slate-50">
                  Seleccioná un horario libre (bloqueo temporal 05:00 min)
                </h2>
                <div className="flex flex-wrap items-center gap-2">
                  <label htmlFor="pub-from" className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                    Desde
                  </label>
                  <input
                    id="pub-from"
                    type="date"
                    min={todayIsoDate()}
                    value={fromDate}
                    onChange={(e) => {
                      const next = e.target.value;
                      setSingleDayMode(false);
                      setFromDate(next);
                      if (isValidIsoDate(next)) {
                        const parsed = parseIsoYearMonth(next);
                        setCalYear(parsed.year);
                        setCalMonth(parsed.month);
                      }
                    }}
                    onBlur={() => {
                      if (!isValidIsoDate(fromDate)) {
                        const today = todayIsoDate();
                        setFromDate(today);
                        const parsed = parseIsoYearMonth(today);
                        setCalYear(parsed.year);
                        setCalMonth(parsed.month);
                      }
                    }}
                    className="rounded-lg border border-clinical-border bg-white px-3 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
                  />
                  {singleDayMode && (
                    <button
                      type="button"
                      onClick={() => setSingleDayMode(false)}
                      className="rounded-lg border border-clinical-teal/40 bg-teal-50 px-2.5 py-1.5 text-xs font-semibold text-clinical-teal hover:bg-teal-100 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-300"
                    >
                      Ver próximos 14 días
                    </button>
                  )}
                </div>
              </div>

              <div className="grid gap-4 lg:grid-cols-12">
                <div className="lg:col-span-5" data-testid="public-month-calendar">
                  <MonthCalendar
                    mode="public"
                    title="Días con horarios disponibles"
                    minDate={todayIsoDate()}
                    selectedDate={fromDate}
                    viewYear={calYear}
                    viewMonth={calMonth}
                    onChangeMonth={(y, m) => {
                      setCalYear(y);
                      setCalMonth(m);
                    }}
                    onSelectDate={(iso) => {
                      setFromDate(iso);
                      setSingleDayMode(true);
                    }}
                    dayInfoMap={publicCalInfo}
                    loading={loadingCal}
                  />
                </div>

                <div className="lg:col-span-7">
                  {singleDayMode && (
                    <div className="mb-2.5 flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50/70 px-3 py-1.5 text-xs text-emerald-900 dark:border-emerald-800/70 dark:bg-emerald-950/40 dark:text-emerald-200">
                      <span>
                        Mostrando horarios libres del <strong>{formattedSelectedFrom}</strong>
                      </span>
                      <button
                        type="button"
                        onClick={() => setSingleDayMode(false)}
                        className="font-semibold underline hover:no-underline"
                      >
                        Ver rango 14 días
                      </button>
                    </div>
                  )}

                  {loadingSlots ? (
                    <PanelSkeleton lines={5} />
                  ) : slots.length === 0 ? (
                    <div className="rounded-lg border border-clinical-border bg-slate-50 p-8 text-center dark:border-slate-800 dark:bg-slate-950/50">
                      <Calendar className="mx-auto h-7 w-7 text-slate-400" aria-hidden="true" />
                      <p className="mt-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
                        {singleDayMode
                          ? `Sin horarios libres para el ${formattedSelectedFrom}`
                          : "Sin horarios libres en los próximos 14 días para este filtro"}
                      </p>
                      <p className="mt-1 text-xs text-slate-500">
                        Probá eligiendo un día marcado en verde en el calendario o cambiando de especialidad/médico.
                      </p>
                    </div>
                  ) : (
                    <div className="grid max-h-[380px] gap-2.5 overflow-y-auto pr-1 sm:grid-cols-2">
                      {slots.map((s) => {
                        const isHolding = holdingSlot === s.fecha_hora_inicio;
                        return (
                          <button
                            key={`${s.id_profesional}-${s.fecha_hora_inicio}`}
                            type="button"
                            disabled={Boolean(holdingSlot)}
                            onClick={() => void handleSelectSlot(s)}
                            className="rounded-lg border border-clinical-border p-3 text-left transition hover:border-clinical-teal hover:bg-teal-50/60 disabled:opacity-60 dark:border-slate-700 dark:hover:border-teal-500 dark:hover:bg-teal-950/40"
                          >
                            <div className="flex items-center justify-between text-xs font-semibold text-clinical-teal dark:text-teal-300">
                              <span>{formatDateAR(s.fecha_hora_inicio)}</span>
                              <span className="font-mono text-sm font-bold tabular-nums">
                                {formatTimeAR(s.fecha_hora_inicio)}
                              </span>
                            </div>
                            <div className="mt-1 text-xs font-medium text-slate-900 dark:text-slate-100">
                              {s.profesional_nombre}
                            </div>
                            <div className="text-[11px] text-slate-500 dark:text-slate-400">
                              {s.especialidad} · {isHolding ? "Bloqueando..." : `${s.duracion_minutos} min`}
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
              </div>

              <div className="flex justify-start pt-2">
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-clinical-border px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200"
                >
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                  Cambiar médico / especialidad
                </button>
              </div>
            </div>
          )}

          {/* STEP 4: Optional Attachment (RF-07) + Prominent Omitir Button */}
          {step === 4 && heldTurno && (
            <div className="space-y-5">
              <div>
                <h2 className="text-base font-semibold text-slate-900 dark:text-slate-50">
                  Adjuntar Orden Médica o Carnet (Opcional)
                </h2>
                <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
                  Podés subir una foto o PDF de tu orden/carnet para agilizar la admisión, u omitir este paso y confirmar directamente.
                </p>
              </div>

              <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-clinical-border bg-slate-50/70 px-6 py-8 text-center transition hover:border-clinical-teal dark:border-slate-700 dark:bg-slate-950/40">
                <Upload className="h-7 w-7 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                <span className="mt-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
                  {attachmentFile ? attachmentFile.name : "Seleccionar archivo JPG, PNG o PDF (máx. 10 MB)"}
                </span>
                <span className="mt-1 text-xs text-slate-500">
                  Almacenamiento privado cifrado · Solo visible para Recepción (RN-05)
                </span>
                <input
                  type="file"
                  accept="image/jpeg,image/png,application/pdf"
                  onChange={handleFilePick}
                  className="sr-only"
                />
              </label>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-clinical-border pt-4 dark:border-slate-800">
                <button
                  type="button"
                  disabled={confirming || releasingHold}
                  onClick={() => void handleReleaseHoldAndBack()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-clinical-border px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-200"
                >
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                  {releasingHold ? "Liberando horario..." : "Elegir otro horario"}
                </button>

                <div className="flex flex-wrap gap-2.5">
                  <button
                    type="button"
                    disabled={confirming || ttlSeconds <= 0}
                    onClick={() => void handleFinalizeBooking(true)}
                    className="rounded-lg border border-clinical-teal bg-white px-4 py-2 text-sm font-semibold text-clinical-teal hover:bg-teal-50 disabled:opacity-50 dark:border-teal-500 dark:bg-slate-900 dark:text-teal-300"
                  >
                    {confirming ? "Confirmando..." : "Omitir y Confirmar Turno"}
                  </button>
                  {attachmentFile && (
                    <button
                      type="button"
                      disabled={confirming || ttlSeconds <= 0}
                      onClick={() => void handleFinalizeBooking(false)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-clinical-teal px-5 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-700"
                    >
                      <Paperclip className="h-4 w-4" aria-hidden="true" />
                      {confirming ? "Subiendo y confirmando..." : "Subir Adjunto y Confirmar"}
                    </button>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* STEP 5: Confirmation Voucher + Live RN-06 Cancel Action */}
          {step === 5 && confirmedTurno && (
            <div className="space-y-5">
              {cancelResult?.cancelled_automatically ? (
                <div className="flex items-start gap-3 rounded-xl border border-slate-300 bg-slate-100 p-5 dark:border-slate-700 dark:bg-slate-800/80">
                  <AlertCircle className="mt-0.5 h-6 w-6 shrink-0 text-slate-600 dark:text-slate-300" aria-hidden="true" />
                  <div>
                    <h2 className="text-base font-bold text-slate-900 dark:text-slate-100">
                      Turno cancelado y horario liberado
                    </h2>
                    <p className="mt-1 text-sm text-slate-700 dark:text-slate-300">
                      Este comprobante ya no se encuentra vigente porque la reserva fue dada de baja.
                    </p>
                  </div>
                </div>
              ) : cancelResult && !cancelResult.cancelled_automatically ? (
                <div className="flex items-start gap-3 rounded-xl border border-amber-300 bg-clinical-amber-soft p-5 dark:border-amber-700 dark:bg-amber-950/50">
                  <AlertTriangle className="mt-0.5 h-6 w-6 shrink-0 text-amber-800 dark:text-amber-300" aria-hidden="true" />
                  <div>
                    <h2 className="text-base font-bold text-amber-950 dark:text-amber-100">
                      Turno vigente · Cancelación derivada a Recepción
                    </h2>
                    <p className="mt-1 text-sm text-amber-900 dark:text-amber-200">
                      Tu reserva sigue activa hasta que Recepción gestione tu solicitud de baja.
                    </p>
                  </div>
                </div>
              ) : (
                <div className="flex items-start gap-3 rounded-xl border border-teal-200 bg-teal-50 p-5 dark:border-teal-800 dark:bg-teal-950/40">
                  <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-clinical-teal dark:text-teal-300" aria-hidden="true" />
                  <div>
                    <h2 className="text-base font-bold text-teal-950 dark:text-teal-100">
                      ¡Turno confirmado correctamente!
                    </h2>
                    <p className="mt-1 text-sm text-teal-900 dark:text-teal-200">
                      Tu reserva quedó registrada en tiempo real. Guardá este comprobante.
                    </p>
                  </div>
                </div>
              )}

              <div className="overflow-hidden rounded-xl border border-clinical-border bg-slate-50/70 dark:border-slate-800 dark:bg-slate-950/40">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-clinical-border bg-white px-5 py-3 dark:border-slate-800 dark:bg-slate-900">
                  <TurnosMedLogo tone="auto" size="sm" />
                  <span className="rounded bg-teal-50 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-clinical-teal dark:bg-teal-950/60 dark:text-teal-300">
                    Comprobante de Reserva
                  </span>
                </div>
                <dl className="grid gap-3 p-5 text-sm sm:grid-cols-2">
                  <div>
                    <dt className="text-xs text-slate-500">Paciente</dt>
                    <dd className="font-semibold">
                      {confirmedTurno.paciente_nombre} (DNI {confirmedTurno.paciente_dni})
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">Fecha y Hora</dt>
                    <dd className="font-mono font-bold tabular-nums text-clinical-teal dark:text-teal-300">
                      {formatDateTimeAR(confirmedTurno.fecha_hora_inicio)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">Profesional y Especialidad</dt>
                    <dd className="font-semibold">
                      {confirmedTurno.profesional_nombre} · {confirmedTurno.especialidad_nombre ?? "Consulta"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">Canal / Adjunto</dt>
                    <dd>
                      Web · {attachmentUploadedName ? attachmentUploadedName : "Omitió adjunto"}
                    </dd>
                  </div>
                </dl>
              </div>

              {cancelResult && (
                <div
                  role="status"
                  className={`flex items-start gap-2.5 rounded-lg border px-4 py-3 text-sm ${
                    cancelResult.cancelled_automatically
                      ? "border-slate-200 bg-slate-50 text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                      : "border-amber-300 bg-clinical-amber-soft text-amber-950 dark:border-amber-700 dark:bg-amber-950/50 dark:text-amber-100"
                  }`}
                >
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{cancelResult.detail}</span>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-clinical-border pt-4 dark:border-slate-800">
                {!cancelResult && (
                  <button
                    type="button"
                    disabled={cancelling}
                    onClick={() => void handleCancelBookedTurno()}
                    className="rounded-lg border border-red-200 bg-clinical-danger-soft px-3.5 py-2 text-xs font-semibold text-clinical-danger hover:bg-red-100 disabled:opacity-60 dark:border-red-800 dark:bg-red-950/50 dark:text-red-200"
                  >
                    {cancelling ? "Evaluando RN-06..." : "Cancelar este turno (Evaluar RN-06)"}
                  </button>
                )}
                <button
                  type="button"
                  onClick={resetAll}
                  className="rounded-lg bg-clinical-teal px-5 py-2 text-sm font-semibold text-white hover:bg-teal-800 dark:bg-teal-700"
                >
                  Reservar otro turno
                </button>
              </div>
            </div>
          )}
        </section>
      </main>

      <footer className="border-t border-clinical-border bg-white/70 py-4 dark:border-slate-800 dark:bg-slate-900/60">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-2 px-4 text-xs text-slate-500 dark:text-slate-400 sm:px-6">
          <TurnosMedLogo tone="auto" size="sm" subtitle="Portal Público de Turnos" />
          <span>Reserva atómica segura · Ley 25.326 y Ley 26.529</span>
        </div>
      </footer>
    </div>
  );
}
