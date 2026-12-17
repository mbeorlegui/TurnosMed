import { Suspense, lazy, useMemo, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Bot,
  CalendarClock,
  Clock,
  FileSearch,
  LogOut,
  Menu,
  MessageSquareWarning,
  Moon,
  ShieldCheck,
  Sun,
  UserPlus,
  Users,
  X,
} from "lucide-react";

import { useOptionalAgendaCalendar } from "../context/AgendaCalendarContext";
import { useAuth, useSessionTimer } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { formatCountdown } from "../lib/format";
import type { PacienteResponse } from "../types/api";
import { MonthCalendar, type CalendarDayVisualInfo } from "./MonthCalendar";
import { TurnosMedLogo, TurnosMedMark } from "./TurnosMedLogo";

const QuickAddPatientModal = lazy(() =>
  import("./QuickAddPatientModal").then((m) => ({
    default: m.QuickAddPatientModal,
  }))
);

function SessionTimerBadge() {
  const { remainingSeconds, warningActive } = useSessionTimer();
  if (remainingSeconds === null) return null;
  return (
    <div
      title="Tiempo restante antes del cierre automático por inactividad"
      className={`hidden items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium tabular-nums sm:inline-flex ${
        warningActive
          ? "border-amber-500/70 bg-amber-950/80 text-amber-200"
          : "border-slate-700 bg-slate-800/80 text-slate-200"
      }`}
    >
      <Clock className="h-3.5 w-3.5" aria-hidden="true" />
      <span>Sesión {formatCountdown(remainingSeconds)}</span>
    </div>
  );
}

function InactivityWarningModal({
  isMedico,
  onLogout,
  onKeepAlive,
}: {
  isMedico: boolean;
  onLogout: () => void;
  onKeepAlive: () => void;
}) {
  const { remainingSeconds, warningActive } = useSessionTimer();
  if (!warningActive || remainingSeconds === null) return null;
  return (
    <div
      role="alertdialog"
      aria-modal="true"
      aria-labelledby="inactivity-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4"
    >
      <div className="contain-panel w-full max-w-md rounded-xl border border-amber-300 bg-white p-6 shadow-xl dark:border-amber-700 dark:bg-slate-900">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300">
            <AlertTriangle className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h2
              id="inactivity-modal-title"
              className="text-base font-bold text-slate-900 dark:text-slate-50"
            >
              Tu sesión expirará en {formatCountdown(remainingSeconds)}
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
              Por política de seguridad clínica, las sesiones se cierran tras 30 minutos de
              inactividad.{" "}
              {isMedico
                ? "Si no renovás tu sesión, cualquier evolución en curso se guardará automáticamente como BORRADOR_PENDIENTE (H-01)."
                : "Al reingresar hoy no necesitarás repetir el código 2FA."}
            </p>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap justify-end gap-2.5">
          <button
            type="button"
            onClick={onLogout}
            className="rounded-md border border-clinical-border px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            Cerrar sesión ahora
          </button>
          <button
            type="button"
            onClick={onKeepAlive}
            className="rounded-md bg-clinical-teal px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 dark:bg-teal-700 dark:hover:bg-teal-600"
          >
            Continuar sesión
          </button>
        </div>
      </div>
    </div>
  );
}

interface NavItem {
  to: string;
  label: string;
  icon: typeof CalendarClock;
  badge?: number;
}

interface AppShellProps {
  children: ReactNode;
  pendingHandoffCount?: number;
  onPatientCreated?: (patient: PacienteResponse) => void;
}

export function AppShell({ children, pendingHandoffCount = 0, onPatientCreated }: AppShellProps) {
  const { user, keepSessionAlive, logout } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const agendaCal = useOptionalAgendaCalendar();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [quickPatientOpen, setQuickPatientOpen] = useState(false);

  const sidebarCalendarInfo = useMemo<Record<string, CalendarDayVisualInfo>>(() => {
    if (!agendaCal) return {};
    const out: Record<string, CalendarDayVisualInfo> = {};
    for (const [iso, d] of Object.entries(agendaCal.daySummaries)) {
      out[iso] = {
        occupied: d.turnos_ocupados,
        free: d.slots_libres,
        hasSchedule: d.tiene_agenda,
        blocked: d.bloqueado,
        special: Boolean(d.horario_especial),
      };
    }
    return out;
  }, [agendaCal]);

  if (!user) return null;

  const isAdmin = user.rol === "ADMIN";
  const isMedico = user.rol === "MEDICO";
  const isRecepcion = user.rol === "RECEPCIONISTA";

  const navItems: NavItem[] = isAdmin
    ? [
        { to: "/admin/metricas", label: "Métricas y Servidor", icon: Activity },
        { to: "/admin/usuarios", label: "Usuarios y Matrículas", icon: Users },
        { to: "/admin/bot", label: "Configuración Bot (LLM / Reglas)", icon: Bot },
        { to: "/admin/seguridad-backups", label: "Reglas y Seguridad / Backups", icon: ShieldCheck },
        { to: "/admin/auditoria", label: "Auditoría (Sin Pacientes)", icon: FileSearch },
      ]
    : isMedico
      ? [
          { to: "/medico/agenda", label: "Mi Agenda y Sala de Espera", icon: CalendarClock },
          { to: "/medico/pacientes", label: "Pacientes", icon: Users },
        ]
      : [
          { to: "/recepcion/agenda", label: "Agenda y Sala de Espera", icon: CalendarClock },
          {
            to: "/recepcion/derivaciones",
            label: "Derivaciones WhatsApp",
            icon: MessageSquareWarning,
            badge: pendingHandoffCount,
          },
          { to: "/recepcion/pacientes", label: "Padrón de Pacientes", icon: Users },
        ];

  const roleBadgeLabel = isAdmin
    ? "Administrador Técnico"
    : isMedico
      ? `Médico · ${user.numero_matricula ?? "Matrícula"}`
      : user.permiso_hce_especial
        ? "Recepción · Autorizado HCE (Lectura)"
        : "Recepción";

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between">
      <div className="space-y-1 p-3">
        <nav aria-label="Navegación del módulo" className="space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileMenuOpen(false)}
                className={({ isActive }) =>
                  `flex items-center justify-between gap-2.5 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors duration-150 ${
                    isActive
                      ? "bg-clinical-teal text-white shadow-sm dark:bg-teal-700"
                      : "text-slate-700 hover:bg-slate-200/70 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                  }`
                }
              >
                <span className="flex items-center gap-2.5 min-w-0">
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span className="truncate">{item.label}</span>
                </span>
                {typeof item.badge === "number" && item.badge > 0 && (
                  <span
                    aria-label={`${item.badge} derivaciones pendientes`}
                    className="inline-flex min-w-[1.35rem] items-center justify-center rounded-full bg-amber-500 px-1.5 py-0.5 text-xs font-bold tabular-nums text-white"
                  >
                    {item.badge}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        {(isRecepcion || isMedico) && (
          <div className="space-y-3 pt-3">
            <button
              type="button"
              onClick={() => {
                setMobileMenuOpen(false);
                setQuickPatientOpen(true);
              }}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-clinical-teal/30 bg-teal-50 px-3 py-2.5 text-sm font-semibold text-clinical-teal transition-colors hover:bg-teal-100 dark:border-teal-700 dark:bg-teal-950/60 dark:text-teal-200 dark:hover:bg-teal-900/70"
            >
              <UserPlus className="h-4 w-4" aria-hidden="true" />
              + Agregar Paciente
            </button>

            {agendaCal && (
              <div data-testid="sidebar-mini-calendar">
                <MonthCalendar
                  compact
                  mode="operational"
                  title="Calendario de turnos"
                  selectedDate={agendaCal.selectedDate}
                  viewYear={agendaCal.viewYear}
                  viewMonth={agendaCal.viewMonth}
                  onChangeMonth={agendaCal.setViewYearMonth}
                  onSelectDate={(isoDate) => {
                    agendaCal.setSelectedDate(isoDate);
                    setMobileMenuOpen(false);
                    const targetRoute = isMedico ? "/medico/agenda" : "/recepcion/agenda";
                    if (location.pathname !== targetRoute) {
                      navigate(targetRoute);
                    }
                  }}
                  dayInfoMap={sidebarCalendarInfo}
                  loading={agendaCal.loadingMonth}
                />
              </div>
            )}
          </div>
        )}
      </div>

      <div className="space-y-2.5 border-t border-clinical-border p-3 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
        {isAdmin ? (
          <p className="leading-relaxed">
            Consola técnica aislada (CA-03): sin acceso a padrón, turnos ni historias clínicas.
          </p>
        ) : (
          <div className="flex flex-col gap-1.5">
            <NavLink
              to="/reservar"
              className="text-slate-600 underline-offset-4 hover:text-clinical-teal hover:underline dark:text-slate-300 dark:hover:text-teal-300"
            >
              Abrir Portal Público Web
            </NavLink>
            <NavLink
              to="/whatsapp-sim"
              className="text-slate-600 underline-offset-4 hover:text-clinical-teal hover:underline dark:text-slate-300 dark:hover:text-teal-300"
            >
              Abrir Simulador WhatsApp
            </NavLink>
          </div>
        )}
        <div className="flex items-center gap-1.5 border-t border-clinical-border/70 pt-2 text-[11px] text-slate-400 dark:border-slate-800/80 dark:text-slate-500">
          <TurnosMedMark size={16} variant="auto" decorative />
          <span>TurnosMed · Ley 25.326 / 26.529</span>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen flex-col bg-clinical-surface text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Top Clinical Navy Header */}
      <header className="sticky top-0 z-30 border-b border-slate-800 bg-clinical-navy text-white dark:bg-slate-900">
        <div className="flex h-14 items-center justify-between gap-3 px-4 lg:px-5">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              aria-label={mobileMenuOpen ? "Cerrar menú lateral" : "Abrir menú lateral"}
              className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-slate-700 text-slate-200 hover:bg-slate-800 lg:hidden"
            >
              {mobileMenuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>

            <div className="flex items-center gap-2.5 min-w-0">
              <TurnosMedLogo tone="on-dark" size="md" />
              <span className="hidden rounded bg-slate-800 px-2 py-0.5 text-xs font-medium text-teal-300 sm:inline-block">
                {roleBadgeLabel}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <SessionTimerBadge />

            <button
              type="button"
              onClick={toggleTheme}
              aria-pressed={isDark}
              aria-label={isDark ? "Cambiar a modo claro" : "Cambiar a modo nocturno"}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-800/80 px-2.5 py-1.5 text-xs font-medium text-slate-100 transition hover:bg-slate-700"
            >
              {isDark ? (
                <Sun className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
              ) : (
                <Moon className="h-3.5 w-3.5 text-teal-300" aria-hidden="true" />
              )}
              <span className="hidden md:inline">{isDark ? "Claro" : "Nocturno"}</span>
            </button>

            <div className="hidden text-right md:block">
              <div className="text-xs font-semibold leading-tight text-white">
                {user.nombre_completo}
              </div>
              <div className="text-[11px] text-slate-400">{user.email}</div>
            </div>

            <button
              type="button"
              onClick={() => void handleLogout()}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-xs font-medium text-slate-100 transition hover:bg-slate-700"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Salir</span>
            </button>
          </div>
        </div>
      </header>

      <div className="flex flex-1 min-h-0">
        {/* Persistent Desktop Sidebar */}
        <aside className="hidden w-64 shrink-0 border-r border-clinical-border bg-slate-100/75 dark:border-slate-800 dark:bg-slate-900/70 lg:block">
          <div className="sticky top-14 h-[calc(100vh-3.5rem)] overflow-y-auto">
            {sidebarContent}
          </div>
        </aside>

        {/* Mobile Drawer Sidebar */}
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-40 flex lg:hidden" role="dialog" aria-modal="true">
            <div
              className="fixed inset-0 bg-slate-950/50"
              onClick={() => setMobileMenuOpen(false)}
              aria-hidden="true"
            />
            <aside className="relative z-10 w-72 max-w-[85vw] bg-white shadow-xl dark:bg-slate-900">
              <div className="flex h-14 items-center justify-between border-b border-clinical-border px-4 dark:border-slate-800">
                <TurnosMedLogo tone="auto" size="sm" />
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(false)}
                  aria-label="Cerrar menú"
                  className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              {sidebarContent}
            </aside>
          </div>
        )}

        {/* Main Workspace */}
        <main className="min-w-0 flex-1 overflow-x-clip">{children}</main>
      </div>

      {/* 28-minute Inactivity Warning Modal (RF-08 / H-01 / CA-04) */}
      <InactivityWarningModal
        isMedico={isMedico}
        onLogout={() => void handleLogout()}
        onKeepAlive={() => void keepSessionAlive()}
      />

      {/* Quick + Agregar Paciente Modal (Recepción & Médico only — never ADMIN) */}
      {quickPatientOpen && (isRecepcion || isMedico) && (
        <Suspense fallback={null}>
          <QuickAddPatientModal
            onClose={() => setQuickPatientOpen(false)}
            onCreated={(p) => {
              setQuickPatientOpen(false);
              onPatientCreated?.(p);
            }}
          />
        </Suspense>
      )}
    </div>
  );
}
