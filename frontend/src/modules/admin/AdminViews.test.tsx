import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../../context/AuthContext";
import { AdminAuditView } from "./AdminAuditView";
import { AdminSecurityBackupsView } from "./AdminSecurityBackupsView";
import { AdminUsersView } from "./AdminUsersView";

const ADMIN_USER = {
  id_usuario: "10000000-0000-0000-0000-000000000001",
  email: "admin@turnosmed.local",
  nombre_completo: "Admin Sistema TurnosMed",
  rol: "ADMIN" as const,
  numero_matricula: null,
  permiso_hce_especial: false,
  fecha_ultimo_cambio_pwd: "2026-12-01T10:00:00Z",
  fecha_ultimo_2fa_exitoso: "2026-12-01",
  activo: true,
};

function mockJson(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function seedAdminSession() {
  window.sessionStorage.setItem("turnosmed-access-token", "tok-admin");
  window.sessionStorage.setItem("turnosmed-user", JSON.stringify(ADMIN_USER));
}

function renderWithAuth(ui: React.ReactElement) {
  return render(
    <MemoryRouter>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>
  );
}

describe("Admin Views (Audit, Security/Backups, Users & Schedules)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders AdminAuditView telemetry, audit log rows, and filters by action", async () => {
    seedAdminSession();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(ADMIN_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({ authenticated: true, idle_seconds: 10, remaining_seconds: 1790, timeout_minutes: 30, warning_minutes: 28, warning_active: false });
      }
      if (url.includes("/api/v1/admin/telemetry")) {
        return mockJson({
          privacy_notice: "Sin PII ni datos clínicos",
          metrics: {
            http: { total_requests: 120, error_requests: 2, avg_latency_ms: 14.5 },
            llm: { total_calls: 8, total_tokens: 1500, fallback_count: 1 },
          },
          recent_logs: [],
        });
      }
      if (url.includes("/api/v1/admin/audit")) {
        if (url.includes("accion=INTENTO_403")) {
          return mockJson([]);
        }
        return mockJson([
          {
            id_auditoria: "aud-1",
            fecha_hora: "2026-12-10T12:00:00Z",
            accion: "LOGIN_2FA_OK",
            rol_usuario: "ADMIN",
            metadata: { ip: "127.0.0.1" },
          },
        ]);
      }
      return mockJson({});
    });

    renderWithAuth(<AdminAuditView />);

    await waitFor(() => {
      expect(screen.getByText(/Telemetría Operativa en Vivo/i)).toBeInTheDocument();
      expect(screen.getByText("120")).toBeInTheDocument();
      expect(screen.getAllByText("LOGIN_2FA_OK").length).toBeGreaterThanOrEqual(1);
    });

    const select = screen.getByLabelText(/Filtrar acción de auditoría/i);
    fireEvent.change(select, { target: { value: "INTENTO_403" } });

    await waitFor(() => {
      expect(screen.getByText(/Sin eventos de auditoría para el filtro seleccionado/i)).toBeInTheDocument();
    });
    expect(fetchSpy.mock.calls.some(([u]) => String(u).includes("accion=INTENTO_403"))).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: /Actualizar/i }));
    await waitFor(() => {
      expect(fetchSpy.mock.calls.filter(([u]) => String(u).includes("/api/v1/admin/audit")).length).toBeGreaterThanOrEqual(3);
    });
  });

  it("renders AdminAuditView error alert when backend fails", async () => {
    seedAdminSession();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(ADMIN_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({ authenticated: true, idle_seconds: 10, remaining_seconds: 1790, timeout_minutes: 30, warning_minutes: 28, warning_active: false });
      }
      if (url.includes("/api/v1/admin/audit")) {
        return mockJson({ detail: "Falla de auditoría" }, 500);
      }
      return mockJson({});
    });

    renderWithAuth(<AdminAuditView />);

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/Falla de auditoría/i);
    });
  });

  it("exercises AdminSecurityBackupsView policies, recovery key, manual/scheduled backups, and Mode 1/Mode 2 restore", async () => {
    seedAdminSession();
    let rkInitialized = false;
    let autoPwdConfigured = false;

    const createObjUrlSpy = vi.fn(() => "blob:tmbak-url");
    const revokeObjUrlSpy = vi.fn();
    Object.defineProperty(URL, "createObjectURL", { value: createObjUrlSpy, configurable: true });
    Object.defineProperty(URL, "revokeObjectURL", { value: revokeObjUrlSpy, configurable: true });

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      if (url.endsWith("/api/v1/auth/me")) return mockJson(ADMIN_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({ authenticated: true, idle_seconds: 10, remaining_seconds: 1790, timeout_minutes: 30, warning_minutes: 28, warning_active: false });
      }
      if (url.endsWith("/api/v1/admin/parameters") && method === "GET") {
        return mockJson({
          id_parametro: "p-1",
          dias_vencimiento_password: 90,
          timeout_inactividad_min: 30,
          backup_auto_activo: true,
          backup_frecuencia: "DIARIA",
          backup_hora_ejecucion: "02:00",
          backup_retencion_dias: 30,
          whatsapp_motor: "REGLAS",
          llm_modelo_activo: "llama-3.3-70b-versatile",
          updated_at: "2026-12-10T10:00:00Z",
        });
      }
      if (url.endsWith("/api/v1/admin/parameters") && method === "PUT") {
        return mockJson({
          id_parametro: "p-1",
          dias_vencimiento_password: 60,
          timeout_inactividad_min: 20,
          backup_auto_activo: true,
          backup_frecuencia: "SEMANAL",
          backup_hora_ejecucion: "03:00",
          backup_retencion_dias: 45,
          whatsapp_motor: "REGLAS",
          llm_modelo_activo: "llama-3.3-70b-versatile",
          updated_at: "2026-12-10T10:05:00Z",
        });
      }
      if (url.endsWith("/api/v1/admin/backups/recovery-key/status")) {
        return mockJson({
          initialized: rkInitialized,
          fingerprint: rkInitialized ? "FP-ABCD-1234" : null,
          emitted_at: rkInitialized ? "2026-12-10T10:00:00Z" : null,
          auto_backup_password_configured: autoPwdConfigured,
        });
      }
      if (url.endsWith("/api/v1/admin/backups/recovery-key/initialize") && method === "POST") {
        rkInitialized = true;
        return mockJson({
          recovery_key: "TMREC-1234-5678-90AB",
          fingerprint: "FP-ABCD-1234",
          emitted_at: "2026-12-10T10:00:00Z",
        });
      }
      if (url.endsWith("/api/v1/admin/backups/schedule-password") && method === "PUT") {
        autoPwdConfigured = true;
        return mockJson({
          initialized: rkInitialized,
          fingerprint: "FP-ABCD-1234",
          emitted_at: "2026-12-10T10:00:00Z",
          auto_backup_password_configured: true,
        });
      }
      if (url.endsWith("/api/v1/admin/backups") && method === "GET") {
        return mockJson([
          {
            id_backup: "bkp-1",
            fecha_hora: "2026-12-10T02:00:00Z",
            tipo: "MANUAL",
            tamano_bytes: 20480,
            hash_hmac: "abcdef1234567890abcdef1234567890",
            estado: "COMPLETADO",
            s3_object_key: "backups/bkp-1.tmbak",
            creado_por: ADMIN_USER.id_usuario,
          },
        ]);
      }
      if (url.endsWith("/api/v1/admin/backups/manual") && method === "POST") {
        return mockJson({
          id_backup: "bkp-2",
          fecha_hora: "2026-12-10T12:00:00Z",
          tipo: "MANUAL",
          tamano_bytes: 40960,
          hash_hmac: "9999999999999999",
          estado: "COMPLETADO",
          s3_object_key: "backups/bkp-2.tmbak",
          adjuntos_empaquetados: 3,
        });
      }
      if (url.includes("/api/v1/admin/backups/scheduled/run") && method === "POST") {
        return mockJson({
          executed: true,
          reason: "Backup programado ejecutado.",
          purged_by_retention: 1,
          backup: null,
        });
      }
      if (url.endsWith("/api/v1/admin/backups/bkp-1/download")) {
        return new Response(new Blob(["encrypted-tmbak"]), {
          status: 200,
          headers: { "Content-Disposition": 'attachment; filename="bkp-1.tmbak"' },
        });
      }
      if (url.endsWith("/api/v1/admin/backups/restore/mode2/preview") && method === "POST") {
        return mockJson({
          privacy_notice: "Conteos agregados sin PII.",
          total_faltantes_a_insertar: 2,
          total_desactualizados_a_reparar: 1,
          total_preservados_mas_recientes: 5,
          adjuntos_faltantes_a_restaurar: 1,
          tablas: [
            {
              tabla: "pacientes",
              total_en_backup: 8,
              faltantes_a_insertar: 2,
              desactualizados_a_reparar: 1,
              preservados_mas_recientes: 5,
              omitidos_por_inmutabilidad_rn03: 0,
            },
          ],
        });
      }
      if (url.endsWith("/api/v1/admin/backups/restore/mode2/apply") && method === "POST") {
        return mockJson({
          detail: "Actualización diferencial aplicada.",
          registros_insertados: 2,
          registros_reparados: 1,
          registros_preservados_mas_recientes: 5,
          adjuntos_restaurados: 1,
        });
      }
      if (url.endsWith("/api/v1/admin/backups/restore/mode1") && method === "POST") {
        return mockJson({
          detail: "Restauración Modo 1 completada.",
          unwrapped_via: "recovery_key",
          registros_restaurados_por_tabla: { pacientes: 10 },
          adjuntos_restaurados: 2,
        });
      }
      return mockJson({});
    });

    renderWithAuth(<AdminSecurityBackupsView />);

    await waitFor(() => {
      expect(screen.getByText(/Reglas de Seguridad, Sesiones y Backups Cifrados/i)).toBeInTheDocument();
    });

    // Update security policies
    fireEvent.change(screen.getByLabelText(/Vencimiento de contraseñas/i), { target: { value: "60" } });
    fireEvent.click(screen.getByRole("button", { name: /Guardar Políticas/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Políticas de seguridad/i);
    });

    // Emit Recovery Key
    fireEvent.click(screen.getByRole("button", { name: /Emitir Recovery Key Física/i }));
    await waitFor(() => {
      expect(screen.getByText("TMREC-1234-5678-90AB")).toBeInTheDocument();
    });

    // Set auto backup password & run scheduled
    const autoPwdInput = screen.getByPlaceholderText(/Clave ≥ 8 caracteres/i);
    fireEvent.change(autoPwdInput, { target: { value: "SuperClave123!" } });
    fireEvent.click(screen.getByRole("button", { name: /Guardar clave/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Contraseña cifrada para backups automáticos/i);
    });

    fireEvent.click(screen.getByRole("button", { name: /Ejecutar automático/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Purgados por retención: 1/i);
    });

    // Run manual backup
    fireEvent.change(screen.getByLabelText(/Contraseña de Cifrado de Backup/i), {
      target: { value: "ManualClave123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Ejecutar Copia de Seguridad Manual Ahora/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Copia cifrada .tmbak completada/i);
    });

    // Download backup
    fireEvent.click(screen.getByRole("button", { name: /Descargar \.tmbak/i }));
    await waitFor(() => {
      expect(createObjUrlSpy).toHaveBeenCalled();
    });

    // Mode 2 preview + apply
    const vaultSelect = screen.getByDisplayValue(/Seleccionar backup/i);
    fireEvent.change(vaultSelect, { target: { value: "bkp-1" } });
    const pwdInputs = screen.getAllByDisplayValue("");
    const restorePwdInput = pwdInputs.filter((el) => el.getAttribute("type") === "password").at(-1)!;
    fireEvent.change(restorePwdInput, { target: { value: "ManualClave123!" } });

    fireEvent.click(screen.getByRole("button", { name: /1\. Previsualizar Diferencias/i }));
    await waitFor(() => {
      expect(screen.getByText(/Previsualización HMAC Verificada/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /2\. Confirmar y Aplicar/i }));
    await waitFor(() => {
      expect(screen.getByText(/Aplicado Modo 2: 2 insertados/i)).toBeInTheDocument();
    });

    // Mode 1 restore
    fireEvent.click(screen.getByRole("button", { name: /Modo 1: Desde 0/i }));
    fireEvent.click(screen.getByLabelText(/Confirmo que deseo ejecutar la restauración completa/i));
    fireEvent.click(screen.getByRole("button", { name: /Ejecutar Restauración Modo 1/i }));
    await waitFor(() => {
      expect(screen.getByText(/Modo 1 completado/i)).toBeInTheDocument();
    });
    expect(fetchSpy.mock.calls.some(([u]) => String(u).includes("/restore/mode1"))).toBe(true);
  }, 15000);

  it("manages users (RN-07 validation, creation, flag toggles) and base schedules in AdminUsersView", async () => {
    seedAdminSession();
    const usersList = [
      ADMIN_USER,
      {
        id_usuario: "20000000-0000-0000-0000-000000000002",
        email: "dr.gomez@turnosmed.local",
        nombre_completo: "Dr. Martín Gómez",
        rol: "MEDICO" as const,
        numero_matricula: "MN-114520",
        permiso_hce_especial: false,
        fecha_ultimo_cambio_pwd: "2026-12-01T10:00:00Z",
        fecha_ultimo_2fa_exitoso: "2026-12-01",
        activo: true,
      },
      {
        id_usuario: "30000000-0000-0000-0000-000000000003",
        email: "recep@turnosmed.local",
        nombre_completo: "Ana Recepción",
        rol: "RECEPCIONISTA" as const,
        numero_matricula: null,
        permiso_hce_especial: false,
        fecha_ultimo_cambio_pwd: "2026-12-01T10:00:00Z",
        fecha_ultimo_2fa_exitoso: "2026-12-01",
        activo: true,
      },
    ];

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      if (url.endsWith("/api/v1/auth/me")) return mockJson(ADMIN_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({ authenticated: true, idle_seconds: 10, remaining_seconds: 1790, timeout_minutes: 30, warning_minutes: 28, warning_active: false });
      }
      if (url.endsWith("/api/v1/admin/users") && method === "GET") return mockJson(usersList);
      if (url.endsWith("/api/v1/admin/users") && method === "POST") {
        return mockJson({ ...usersList[1], id_usuario: "u-new", email: "nuevo@turnosmed.local" }, 201);
      }
      if (url.includes("/api/v1/admin/users/") && method === "PATCH") {
        return mockJson({ ...usersList[2], permiso_hce_especial: true });
      }
      if (url.endsWith("/api/v1/admin/specialties") && method === "GET") {
        return mockJson([{ id_especialidad: "esp-1", nombre: "Cardiología", descripcion: "Corazón", activa: true }]);
      }
      if (url.endsWith("/api/v1/admin/specialties") && method === "POST") {
        return mockJson({ id_especialidad: "esp-2", nombre: "Clínica Médica", descripcion: null, activa: true }, 201);
      }
      if (url.endsWith("/api/v1/admin/schedules") && method === "GET") {
        return mockJson([
          {
            id_agenda: "ag-1",
            id_profesional: "20000000-0000-0000-0000-000000000002",
            id_especialidad: "esp-1",
            dia_semana: 0,
            hora_inicio: "09:00:00",
            hora_fin: "13:00:00",
            duracion_minutos: 30,
            activa: true,
          },
        ]);
      }
      if (url.endsWith("/api/v1/admin/schedules") && method === "POST") {
        return mockJson({
          id_agenda: "ag-2",
          id_profesional: "20000000-0000-0000-0000-000000000002",
          id_especialidad: "esp-1",
          dia_semana: 1,
          hora_inicio: "09:00:00",
          hora_fin: "13:00:00",
          duracion_minutos: 30,
          activa: true,
        }, 201);
      }
      if (url.includes("/api/v1/admin/schedules/") && method === "DELETE") {
        return mockJson({ deleted: true });
      }
      return mockJson({});
    });

    renderWithAuth(<AdminUsersView />);

    await waitFor(() => {
      expect(screen.getByText("Dr. Martín Gómez")).toBeInTheDocument();
      expect(screen.getByText("Ana Recepción")).toBeInTheDocument();
    });

    // Open create user form and trigger RN-07 error when MEDICO has no matricula
    fireEvent.click(screen.getByRole("button", { name: /Nuevo Usuario/i }));
    const emailInput = document.querySelector('input[type="email"]') as HTMLInputElement;
    const nameInput = document.querySelector('input[type="text"]') as HTMLInputElement;
    fireEvent.change(nameInput, {
      target: { value: "Dra. Laura Pérez" },
    });
    fireEvent.change(emailInput, {
      target: { value: "nuevo@turnosmed.local" },
    });
    fireEvent.change(screen.getByPlaceholderText(/Mayúscula, minúscula y número/i), {
      target: { value: "SecretPass123" },
    });
    fireEvent.submit(emailInput.closest("form")!);

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/RN-07/i);
    });

    // Fill matricula and submit
    fireEvent.change(screen.getByPlaceholderText(/Ej\. MN-145820/i), { target: { value: "MN-998877" } });
    fireEvent.click(screen.getByRole("button", { name: /Crear Usuario/i }));

    await waitFor(() => {
      expect(screen.getByText(/Usuario nuevo@turnosmed\.local creado correctamente/i)).toBeInTheDocument();
    });

    // Toggle HCE flag on receptionist
    fireEvent.click(screen.getByRole("button", { name: /Sin acceso HCE/i }));
    await waitFor(() => {
      expect(screen.getByText(/Usuario recep@turnosmed\.local actualizado/i)).toBeInTheDocument();
    });

    // Switch to Agendas Base tab, create specialty, create schedule, delete schedule
    fireEvent.click(screen.getByRole("button", { name: /Agendas Base/i }));
    await waitFor(() => {
      expect(screen.getAllByText("Cardiología").length).toBeGreaterThanOrEqual(1);
    });

    fireEvent.change(screen.getByPlaceholderText(/Nombre de especialidad/i), {
      target: { value: "Clínica Médica" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^Agregar$/i }));
    await waitFor(() => {
      expect(screen.getByText(/Especialidad médica registrada/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /\+ Agregar Franja/i }));
    await waitFor(() => {
      expect(screen.getByText(/Franja horaria base agregada/i)).toBeInTheDocument();
    });

    const deleteBtns = screen.getAllByRole("button", { name: /Eliminar franja horaria/i });
    fireEvent.click(deleteBtns[0]);
    await waitFor(() => {
      expect(fetchSpy.mock.calls.some(([u, init]) => String(u).includes("/schedules/ag-1") && init?.method === "DELETE")).toBe(true);
    });
  });
});
