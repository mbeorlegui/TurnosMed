import { Suspense, lazy, useCallback, useEffect, useState, type ReactNode } from "react";
import {
  BrowserRouter,
  Link,
  MemoryRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { ShieldAlert } from "lucide-react";

import { PanelSkeleton } from "./components/Skeleton";
import { TurnosMedLogo } from "./components/TurnosMedLogo";
import { AgendaCalendarProvider } from "./context/AgendaCalendarContext";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { apiListHandoffTickets } from "./lib/api";
import { homeRouteForUser } from "./lib/routes";
import type { RolUsuario } from "./types/api";

const AppShell = lazy(() =>
  import("./components/AppShell").then((m) => ({ default: m.AppShell }))
);
const AuthPage = lazy(() =>
  import("./modules/auth/AuthPage").then((m) => ({ default: m.AuthPage }))
);
const PublicBookingPage = lazy(() =>
  import("./modules/public-portal/PublicBookingPage").then((m) => ({
    default: m.PublicBookingPage,
  }))
);
const WhatsAppSimulatorPage = lazy(() =>
  import("./modules/whatsapp-simulator/WhatsAppSimulatorPage").then((m) => ({
    default: m.WhatsAppSimulatorPage,
  }))
);
const ReceptionAgendaView = lazy(() =>
  import("./modules/reception/ReceptionAgendaView").then((m) => ({
    default: m.ReceptionAgendaView,
  }))
);
const HandoffInboxView = lazy(() =>
  import("./modules/reception/HandoffInboxView").then((m) => ({
    default: m.HandoffInboxView,
  }))
);
const PatientsDirectoryView = lazy(() =>
  import("./modules/reception/PatientsDirectoryView").then((m) => ({
    default: m.PatientsDirectoryView,
  }))
);
const MedicalHceView = lazy(() =>
  import("./modules/medical-hce/MedicalHceView").then((m) => ({
    default: m.MedicalHceView,
  }))
);
const AdminUsersView = lazy(() =>
  import("./modules/admin/AdminUsersView").then((m) => ({
    default: m.AdminUsersView,
  }))
);
const AdminBotConfigView = lazy(() =>
  import("./modules/admin/AdminBotConfigView").then((m) => ({
    default: m.AdminBotConfigView,
  }))
);
const AdminMetricsDashboardView = lazy(() =>
  import("./modules/admin/AdminMetricsDashboardView").then((m) => ({
    default: m.AdminMetricsDashboardView,
  }))
);
const AdminSecurityBackupsView = lazy(() =>
  import("./modules/admin/AdminSecurityBackupsView").then((m) => ({
    default: m.AdminSecurityBackupsView,
  }))
);
const AdminAuditView = lazy(() =>
  import("./modules/admin/AdminAuditView").then((m) => ({
    default: m.AdminAuditView,
  }))
);

function ForbiddenRoleView() {
  const { user } = useAuth();
  const home = user ? homeRouteForUser(user) : "/login";
  return (
    <div className="mx-auto max-w-xl p-8">
      <div
        role="alert"
        className="rounded-xl border border-red-200 bg-clinical-danger-soft p-6 text-clinical-danger dark:border-red-800 dark:bg-red-950/50 dark:text-red-200"
      >
        <div className="flex items-start gap-3">
          <ShieldAlert className="mt-0.5 h-6 w-6 shrink-0" aria-hidden="true" />
          <div>
            <h1 className="text-base font-bold">Acceso Restringido por Segregación de Roles (403 · CA-03)</h1>
            <p className="mt-1.5 text-sm leading-relaxed">
              Tu perfil actual ({user?.rol ?? "Sin sesión"}) no está autorizado a acceder a este módulo.
              Este control protege la privacidad clínica conforme a Ley 25.326 y Ley 26.529.
            </p>
            <Link
              to={home}
              className="mt-4 inline-block rounded-lg bg-clinical-teal px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-700"
            >
              Volver a mi panel autorizado
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

function ProtectedRoleShell({
  allowedRoles,
  requireHceRead = false,
  children,
}: {
  allowedRoles: RolUsuario[];
  requireHceRead?: boolean;
  children: (ctx: {
    refreshSignal: number;
    setPendingHandoff: (n: number) => void;
  }) => ReactNode;
}) {
  const { user, token, bootstrapping } = useAuth();
  const [pendingHandoff, setPendingHandoff] = useState(0);
  const [refreshSignal, setRefreshSignal] = useState(0);

  const loadPendingCount = useCallback(async () => {
    if (!token || user?.rol !== "RECEPCIONISTA") return;
    try {
      const tickets = await apiListHandoffTickets(token);
      setPendingHandoff(
        tickets.filter((t) => t.estado_ticket === "ABIERTO" || t.estado_ticket === "EN_ATENCION").length
      );
    } catch {
      // Ignore polling error
    }
  }, [token, user?.rol]);

  useEffect(() => {
    void loadPendingCount();
  }, [loadPendingCount]);

  if (bootstrapping) {
    return (
      <div className="mx-auto max-w-4xl space-y-5 p-8">
        <TurnosMedLogo tone="auto" size="md" />
        <PanelSkeleton lines={6} />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  const allowed =
    allowedRoles.includes(user.rol) &&
    (!requireHceRead || user.rol === "MEDICO" || user.permiso_hce_especial);

  return (
    <Suspense fallback={<div className="min-h-screen bg-clinical-surface dark:bg-slate-950" />}>
      <AppShell
        pendingHandoffCount={pendingHandoff}
        onPatientCreated={() => setRefreshSignal((s) => s + 1)}
      >
        {allowed ? children({ refreshSignal, setPendingHandoff }) : <ForbiddenRoleView />}
      </AppShell>
    </Suspense>
  );
}

function RootRedirect() {
  const { user, bootstrapping } = useAuth();
  if (bootstrapping) {
    return (
      <div className="mx-auto max-w-4xl space-y-5 p-8">
        <TurnosMedLogo tone="auto" size="md" />
        <PanelSkeleton lines={4} />
      </div>
    );
  }
  return <Navigate to={user ? homeRouteForUser(user) : "/login"} replace />;
}

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    if (typeof window !== "undefined" && typeof window.scrollTo === "function") {
      window.scrollTo({ top: 0, left: 0, behavior: "auto" });
    }
  }, [pathname]);
  return null;
}

export function AppRoutes() {
  return (
    <>
      <ScrollToTop />
      <Suspense fallback={<div className="min-h-screen bg-clinical-surface dark:bg-slate-950" />}>
        <Routes>
      {/* Public Channels (No login required) */}
      <Route path="/login" element={<AuthPage />} />
      <Route path="/reservar" element={<PublicBookingPage />} />
      <Route path="/whatsapp-sim" element={<WhatsAppSimulatorPage />} />

      {/* Receptionist Panel (Design.md §9.1) */}
      <Route
        path="/recepcion/agenda"
        element={
          <ProtectedRoleShell allowedRoles={["RECEPCIONISTA"]}>
            {({ refreshSignal }) => <ReceptionAgendaView refreshSignal={refreshSignal} />}
          </ProtectedRoleShell>
        }
      />
      <Route
        path="/recepcion/derivaciones"
        element={
          <ProtectedRoleShell allowedRoles={["RECEPCIONISTA"]}>
            {({ setPendingHandoff }) => <HandoffInboxView onPendingCountChange={setPendingHandoff} />}
          </ProtectedRoleShell>
        }
      />
      <Route
        path="/recepcion/pacientes"
        element={
          <ProtectedRoleShell allowedRoles={["RECEPCIONISTA"]}>
            {({ refreshSignal }) => <PatientsDirectoryView refreshSignal={refreshSignal} />}
          </ProtectedRoleShell>
        }
      />
      <Route
        path="/recepcion/hce/:patientId"
        element={
          <ProtectedRoleShell allowedRoles={["RECEPCIONISTA"]} requireHceRead>
            {() => <MedicalHceView />}
          </ProtectedRoleShell>
        }
      />

      {/* Medical HCE Viewer (Design.md §9.2) */}
      <Route
        path="/medico/agenda"
        element={
          <ProtectedRoleShell allowedRoles={["MEDICO"]}>
            {({ refreshSignal }) => <ReceptionAgendaView doctorOnlyMode refreshSignal={refreshSignal} />}
          </ProtectedRoleShell>
        }
      />
      <Route
        path="/medico/pacientes"
        element={
          <ProtectedRoleShell allowedRoles={["MEDICO"]}>
            {({ refreshSignal }) => <PatientsDirectoryView refreshSignal={refreshSignal} />}
          </ProtectedRoleShell>
        }
      />
      <Route
        path="/medico/hce/:patientId"
        element={
          <ProtectedRoleShell allowedRoles={["MEDICO"]}>
            {() => <MedicalHceView />}
          </ProtectedRoleShell>
        }
      />

      {/* Technical Admin Console — Strictly Zero Patients/HCE (Design.md §9.3 / CA-03) */}
      <Route
        path="/admin/metricas"
        element={
          <ProtectedRoleShell allowedRoles={["ADMIN"]}>
            {() => <AdminMetricsDashboardView />}
          </ProtectedRoleShell>
        }
      />
      <Route
        path="/admin/usuarios"
        element={
          <ProtectedRoleShell allowedRoles={["ADMIN"]}>
            {() => <AdminUsersView />}
          </ProtectedRoleShell>
        }
      />
      <Route
        path="/admin/bot"
        element={
          <ProtectedRoleShell allowedRoles={["ADMIN"]}>
            {() => <AdminBotConfigView />}
          </ProtectedRoleShell>
        }
      />
      <Route
        path="/admin/seguridad-backups"
        element={
          <ProtectedRoleShell allowedRoles={["ADMIN"]}>
            {() => <AdminSecurityBackupsView />}
          </ProtectedRoleShell>
        }
      />
      <Route
        path="/admin/auditoria"
        element={
          <ProtectedRoleShell allowedRoles={["ADMIN"]}>
            {() => <AdminAuditView />}
          </ProtectedRoleShell>
        }
      />

      {/* Root & Fallback */}
      <Route path="/" element={<RootRedirect />} />
      <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </>
  );
}

export function AppWithRouter({ initialEntries }: { initialEntries?: string[] }) {
  return (
    <ThemeProvider>
      <AuthProvider>
        <AgendaCalendarProvider>
          {initialEntries ? (
            <MemoryRouter initialEntries={initialEntries}>
              <AppRoutes />
            </MemoryRouter>
          ) : (
            <BrowserRouter>
              <AppRoutes />
            </BrowserRouter>
          )}
        </AgendaCalendarProvider>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default function App() {
  return <AppWithRouter />;
}
