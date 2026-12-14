import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AppWithRouter } from "./App";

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

const MEDICO_USER = {
  id_usuario: "10000000-0000-0000-0000-000000000002",
  email: "dr.gomez@turnosmed.local",
  nombre_completo: "Dr. Martín Gómez",
  rol: "MEDICO" as const,
  numero_matricula: "MN-114520",
  permiso_hce_especial: false,
  fecha_ultimo_cambio_pwd: "2026-12-01T10:00:00Z",
  fecha_ultimo_2fa_exitoso: "2026-12-01",
  activo: true,
};

const RECEPCION_USER = {
  id_usuario: "10000000-0000-0000-0000-000000000004",
  email: "recepcion@turnosmed.local",
  nombre_completo: "Ana Gómez (Recepción)",
  rol: "RECEPCIONISTA" as const,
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

describe("TurnosMed Frontend Phase 8 (RBAC, 2FA, HCE Banner, Portal TTL & Dark Mode)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    document.documentElement.classList.remove("dark");
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
  });

  it("persists dark mode toggle and renders login with 2FA flow", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/login")) {
        return mockJson({
          status: "2FA_REQUIRED",
          message: "Verificación 2FA diaria obligatoria.",
          access_token: null,
          token_type: "bearer",
          challenge_token: "chal-token-1234567890",
          password_change_token: null,
          user: ADMIN_USER,
          timeout_inactividad_min: 30,
          warning_inactividad_min: 28,
          demo_totp_code: "654321",
          demo_otpauth_uri: null,
        });
      }
      return mockJson({});
    });

    render(<AppWithRouter initialEntries={["/login"]} />);

    expect(await screen.findByText(/Acceso al Personal del Consultorio/i)).toBeInTheDocument();

    const themeBtn = screen.getByRole("button", { name: /Cambiar a modo nocturno/i });
    fireEvent.click(themeBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem("turnosmed-theme")).toBe("dark");

    fireEvent.change(screen.getByLabelText(/Correo electrónico/i), {
      target: { value: "admin@turnosmed.local" },
    });
    fireEvent.change(screen.getByLabelText(/Contraseña/i), {
      target: { value: "TurnosMed!2026" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^Ingresar$/i }));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Verificación 2FA Diaria Obligatoria/i })
      ).toBeInTheDocument();
      expect(screen.getByText("654321")).toBeInTheDocument();
    });
  });

  it("enforces strict ADMIN technical sidebar with zero patient/agenda/handoff entries (CA-03)", async () => {
    window.sessionStorage.setItem("turnosmed-access-token", "tok-admin");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(ADMIN_USER));

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(ADMIN_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 10,
          remaining_seconds: 1790,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.endsWith("/api/v1/admin/users")) return mockJson([ADMIN_USER, MEDICO_USER]);
      if (url.endsWith("/api/v1/admin/specialties")) return mockJson([]);
      if (url.endsWith("/api/v1/admin/schedules")) return mockJson([]);
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/admin/usuarios"]} />);

    await waitFor(() => {
      expect(screen.getByText("Configuración Bot (LLM / Reglas)")).toBeInTheDocument();
      expect(screen.getByText("Reglas y Seguridad / Backups")).toBeInTheDocument();
      expect(screen.getByText("Auditoría (Sin Pacientes)")).toBeInTheDocument();
    });

    // CA-03: ADMIN sidebar must NOT render patient/agenda/handoff links
    expect(screen.queryByText("+ Agregar Paciente")).not.toBeInTheDocument();
    expect(screen.queryByText("Derivaciones WhatsApp")).not.toBeInTheDocument();
    expect(screen.queryByText("Padrón de Pacientes")).not.toBeInTheDocument();
  });

  it("renders persistent Medical HCE sidebar (without WA Handoff) and fixed GRAVE_ANAFILAXIA allergy banner", async () => {
    window.sessionStorage.setItem("turnosmed-access-token", "tok-doc");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(MEDICO_USER));

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(MEDICO_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/clinical/patients/p1/hce")) {
        return mockJson({
          solo_lectura: false,
          paciente: {
            id_paciente: "p1",
            dni: "30111222",
            nombre_completo: "María López",
            obra_social_prepaga: "OSDE",
            nro_afiliado: "45-123",
          },
          tiene_alergia_grave: true,
          banner_alergias: [
            {
              id_alergia: "a1",
              id_paciente: "p1",
              alergeno: "Penicilina",
              tipo_alergia: "MEDICAMENTO",
              severidad: "GRAVE_ANAFILAXIA",
              reaccion_observada: "Shock anafiláctico",
              fecha_registro: "2026-12-01T10:00:00Z",
              id_profesional_registra: MEDICO_USER.id_usuario,
              profesional_registra_nombre: MEDICO_USER.nombre_completo,
              activo: true,
              id_profesional_desactiva: null,
              fecha_desactivacion: null,
              updated_at: "2026-12-01T10:00:00Z",
            },
          ],
          alergias: [],
          antecedentes: [],
          medicacion_habitual: [],
          borradores_pendientes: [],
          evoluciones: [],
          adjuntos_clinicos: [],
        });
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/medico/hce/p1"]} />);

    await waitFor(() => {
      expect(screen.getByText(/ALERGIA GRAVE:/i)).toBeInTheDocument();
      expect(screen.getByText(/PENICILINA \(Anafilaxia\)/i)).toBeInTheDocument();
      expect(screen.getByText("Mi Agenda y Sala de Espera")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Cerrar Inmutable/i })).toBeInTheDocument();
    });

    // Doctor sidebar must NOT include Derivaciones WhatsApp (Design.md §9.2)
    expect(screen.queryByText("Derivaciones WhatsApp")).not.toBeInTheDocument();
  });

  it("blocks RECEPCIONISTA without permiso_hce_especial from accessing HCE route (CA-03)", async () => {
    window.sessionStorage.setItem("turnosmed-access-token", "tok-rec");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(RECEPCION_USER));

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(RECEPCION_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/handoff/tickets")) return mockJson([]);
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/recepcion/hce/p1"]} />);

    await waitFor(() => {
      expect(screen.getByText(/Acceso Restringido por Segregación de Roles/i)).toBeInTheDocument();
      expect(screen.getByText("Derivaciones WhatsApp")).toBeInTheDocument();
    });
  });

  it("renders Public 5-step Booking Portal with TTL 05:00 hold and Omitir attachment step", async () => {
    const slotStart = new Date(Date.now() + 72 * 3600 * 1000).toISOString();
    const expiresAt = new Date(Date.now() + 5 * 60 * 1000).toISOString();

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/public/specialties")) {
        return mockJson([{ id_especialidad: "esp1", nombre: "Cardiología", descripcion: null, activa: true }]);
      }
      if (url.includes("/api/v1/public/professionals")) {
        return mockJson([
          {
            id_usuario: "doc1",
            nombre_completo: "Dr. Martín Gómez",
            numero_matricula: "MN-114520",
            especialidades: [{ id_especialidad: "esp1", nombre: "Cardiología", descripcion: null, activa: true }],
          },
        ]);
      }
      if (url.includes("/api/v1/public/availability")) {
        return mockJson([
          {
            id_profesional: "doc1",
            profesional_nombre: "Dr. Martín Gómez",
            id_especialidad: "esp1",
            especialidad: "Cardiología",
            fecha_hora_inicio: slotStart,
            duracion_minutos: 30,
          },
        ]);
      }
      if (url.endsWith("/api/v1/public/appointments/hold")) {
        return mockJson(
          {
            id_turno: "t1",
            id_paciente: "p1",
            paciente_dni: "30111222",
            paciente_nombre: "María López",
            id_profesional: "doc1",
            profesional_nombre: "Dr. Martín Gómez",
            id_especialidad: "esp1",
            especialidad_nombre: "Cardiología",
            fecha_hora_inicio: slotStart,
            duracion_minutos: 30,
            es_sobreturno: false,
            canal_origen: "WEB",
            estado: "SOLICITADO",
            hora_llegada_sala: null,
            bloqueo_expira_en: expiresAt,
            observaciones: null,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          },
          201
        );
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/reservar"]} />);

    fireEvent.change(await screen.findByLabelText(/DNI/i), { target: { value: "30111222" } });
    fireEvent.change(screen.getByLabelText(/Nombre y Apellido/i), { target: { value: "María López" } });
    fireEvent.change(screen.getByLabelText(/Teléfono WhatsApp/i), { target: { value: "+5491155550101" } });
    fireEvent.click(screen.getByRole("button", { name: /Continuar/i }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Ver Horarios Disponibles/i })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Ver Horarios Disponibles/i }));

    await waitFor(() => {
      expect(screen.getByText(/Dr\. Martín Gómez/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText(/Dr\. Martín Gómez/i));

    await waitFor(() => {
      expect(screen.getByText(/^TTL 0[45]:\d{2}$/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Omitir y Confirmar Turno/i })).toBeInTheDocument();
    });
  });

  it("renders WhatsApp Hybrid Simulator and surfaces RN-04 clinical guardrail badge", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/v1/whatsapp/simulator/session")) {
        return mockJson({
          id_sesion: "s1",
          id_paciente: null,
          paciente_dni: null,
          paciente_nombre: "María López",
          telefono_whatsapp: "+5491155550101",
          modo_actual: "HANDOFF_RECEPCION",
          estado_ticket: "ABIERTO",
          es_alerta_cancelacion_tardia: false,
          id_recepcionista_asignado: null,
          recepcionista_nombre: null,
          resumen_contexto: {
            mensajes: [
              { sender: "paciente", text: "Tengo fiebre y dolor fuerte en el pecho" },
              {
                sender: "bot",
                text: "Por seguridad clínica no puedo evaluar síntomas; te derivo con Recepción.",
              },
            ],
          },
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        });
      }
      if (url.endsWith("/api/v1/whatsapp/simulator/message")) {
        return mockJson({
          id_sesion: "s1",
          telefono_whatsapp: "+5491155550101",
          modo_operacion: "HIBRIDO",
          motor_configurado: "LLM",
          modo_actual: "HANDOFF_RECEPCION",
          estado_ticket: "ABIERTO",
          paciente_identificado: false,
          paciente_nombre: null,
          respuesta: "Por seguridad clínica no puedo evaluar síntomas; te derivo con Recepción.",
          quick_options: [],
          handoff_triggered: true,
          guardrail_triggered: true,
          fallback_triggered: false,
          llm_usage: { total_tokens: 42, latency_ms: 180 },
        });
      }
      return mockJson(null);
    });

    render(<AppWithRouter initialEntries={["/whatsapp-sim"]} />);

    fireEvent.click(await screen.findByRole("button", { name: /Tengo fiebre y dolor fuerte en el pecho/i }));

    await waitFor(() => {
      expect(screen.getByText(/Guardarraíl RN-04 Activado/i)).toBeInTheDocument();
      expect(screen.getByText(/Motor: LLM/i)).toBeInTheDocument();
      expect(screen.getByText(/María López \(Paciente\)/i)).toBeInTheDocument();
      expect(screen.getByText(/^Asistente de Turnos$/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /^Reiniciar$/i }));
    await waitFor(() => {
      expect(screen.getByRole("separator")).toBeInTheDocument();
      expect(screen.getByText(/Conversación reiniciada/i)).toBeInTheDocument();
    });
  });

  it("displays 28-minute inactivity warning modal when server reports warning_active", async () => {
    window.sessionStorage.setItem("turnosmed-access-token", "tok-doc");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(MEDICO_USER));

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(MEDICO_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 1690,
          remaining_seconds: 110,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: true,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/waiting-room")) {
        return mockJson({ fecha: "2026-12-01", en_sala_de_espera: [], en_atencion: [] });
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/medico/agenda"]} />);

    await waitFor(() => {
      expect(screen.getByRole("alertdialog")).toBeInTheDocument();
      expect(screen.getByText(/Tu sesión expirará en/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Continuar sesión/i })).toBeInTheDocument();
    });
  });

  it("allows RECEPCIONISTA with permiso_hce_especial to view HCE in strict read-only mode (CA-03)", async () => {
    const authHceUser = { ...RECEPCION_USER, permiso_hce_especial: true };
    window.sessionStorage.setItem("turnosmed-access-token", "tok-rec-hce");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(authHceUser));

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(authHceUser);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/handoff/tickets")) return mockJson([]);
      if (url.includes("/api/v1/clinical/patients/p1/hce")) {
        return mockJson({
          solo_lectura: true,
          paciente: {
            id_paciente: "p1",
            dni: "22104551",
            nombre_completo: "Roberto Díaz",
            obra_social_prepaga: "OSDE",
            nro_afiliado: "6120049102",
          },
          tiene_alergia_grave: false,
          banner_alergias: [],
          alergias: [],
          antecedentes: [],
          medicacion_habitual: [],
          borradores_pendientes: [],
          evoluciones: [],
          adjuntos_clinicos: [],
        });
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/recepcion/hce/p1"]} />);

    await waitFor(() => {
      expect(screen.getByText(/Modo Solo Lectura Auditado/i)).toBeInTheDocument();
      expect(screen.getByRole("heading", { name: /Historia Clínica · Roberto Díaz/i })).toBeInTheDocument();
    });
    expect(screen.queryByRole("button", { name: /Cerrar Inmutable/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Guardar Borrador/i })).not.toBeInTheDocument();
  });

  it("renders Reception Handoff inbox with < 24h alert and switches tickets without redundant fetches", async () => {
    window.sessionStorage.setItem("turnosmed-access-token", "tok-rec");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(RECEPCION_USER));

    let handoffFetchCount = 0;
    const tickets = [
      {
        id_sesion: "h1",
        id_paciente: "p1",
        paciente_dni: "31882104",
        paciente_nombre: "Juan Pérez",
        telefono_whatsapp: "+5491155001103",
        modo_actual: "HANDOFF_RECEPCION",
        estado_ticket: "ABIERTO",
        es_alerta_cancelacion_tardia: true,
        id_recepcionista_asignado: null,
        recepcionista_nombre: null,
        resumen_contexto: {
          motivo: "Cancelación con < 24h (RN-06)",
          mensajes: [{ sender: "paciente", text: "Necesito cancelar mi turno de hoy" }],
        },
        created_at: "2026-12-01T10:00:00Z",
        updated_at: "2026-12-01T10:05:00Z",
      },
      {
        id_sesion: "h2",
        id_paciente: "p2",
        paciente_dni: "29331002",
        paciente_nombre: "Elena Gómez",
        telefono_whatsapp: "+5491155001104",
        modo_actual: "HANDOFF_RECEPCION",
        estado_ticket: "EN_ATENCION",
        es_alerta_cancelacion_tardia: false,
        id_recepcionista_asignado: RECEPCION_USER.id_usuario,
        recepcionista_nombre: RECEPCION_USER.nombre_completo,
        resumen_contexto: {
          motivo: "Consulta administrativa de obra social",
          mensajes: [{ sender: "paciente", text: "¿Atienden Galeno Oro?" }],
        },
        created_at: "2026-12-01T09:00:00Z",
        updated_at: "2026-12-01T09:15:00Z",
      },
    ];

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(RECEPCION_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/handoff/tickets")) {
        handoffFetchCount += 1;
        return mockJson(tickets);
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/recepcion/derivaciones"]} />);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Tomar Caso/i })).toBeInTheDocument();
      expect(screen.getByText(/Alerta Cancelación < 24h \(RN-06\)/i)).toBeInTheDocument();
    });

    const countBeforeClick = handoffFetchCount;
    fireEvent.click(screen.getByText("Elena Gómez"));

    await waitFor(() => {
      expect(screen.getByText("¿Atienden Galeno Oro?")).toBeInTheDocument();
    });
    expect(handoffFetchCount).toBe(countBeforeClick);
  });

  it("allows ADMIN to switch WhatsApp engine between REGLAS and LLM in real time", async () => {
    window.sessionStorage.setItem("turnosmed-access-token", "tok-admin");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(ADMIN_USER));

    const savedPayloads: Array<Record<string, unknown>> = [];

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(ADMIN_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.endsWith("/api/v1/admin/parameters") && (!init?.method || init.method === "GET")) {
        return mockJson({
          horas_limite_cancelacion_bot: 24,
          horas_recordatorio_wa: 48,
          dias_vencimiento_password: 90,
          timeout_inactividad_min: 30,
          modo_whatsapp: "HIBRIDO",
          motor_bot: "REGLAS",
          backup_auto_activo: true,
          backup_frecuencia: "DIARIA",
          backup_hora_ejecucion: "02:00",
          backup_retencion_dias: 30,
          updated_at: "2026-12-01T10:00:00Z",
        });
      }
      if (url.endsWith("/api/v1/admin/parameters") && init?.method === "PUT") {
        const body = JSON.parse(String(init.body)) as Record<string, unknown>;
        savedPayloads.push(body);
        return mockJson({
          horas_limite_cancelacion_bot: 24,
          horas_recordatorio_wa: 48,
          dias_vencimiento_password: 90,
          timeout_inactividad_min: 30,
          modo_whatsapp: body.modo_whatsapp,
          motor_bot: body.motor_bot,
          backup_auto_activo: true,
          backup_frecuencia: "DIARIA",
          backup_hora_ejecucion: "02:00",
          backup_retencion_dias: 30,
          updated_at: "2026-12-01T10:05:00Z",
        });
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/admin/bot"]} />);

    await waitFor(() => {
      expect(screen.getByText(/Asistente IA Conversacional/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText(/Asistente IA Conversacional/i));
    fireEvent.click(screen.getByRole("button", { name: /Guardar Cambios/i }));

    await waitFor(() => {
      expect(screen.getByText(/Motor LLM · Modo HIBRIDO/i)).toBeInTheDocument();
    });
    expect(savedPayloads[0]?.motor_bot).toBe("LLM");
  });

  it("autosaves unsaved HCE evolution as BORRADOR_PENDIENTE on 30m timeout and notifies on login (CA-04)", async () => {
    vi.stubEnv("VITE_DEMO_MODE", "true");
    window.sessionStorage.setItem("turnosmed-access-token", "tok-doc");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(MEDICO_USER));

    const autosavePayloads: Array<Record<string, unknown>> = [];

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(MEDICO_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 10,
          remaining_seconds: 1790,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/clinical/patients/p1/hce")) {
        return mockJson({
          solo_lectura: false,
          paciente: {
            id_paciente: "p1",
            dni: "28451990",
            nombre_completo: "María López",
            obra_social_prepaga: "OSDE",
            nro_afiliado: "45-123",
          },
          tiene_alergia_grave: false,
          banner_alergias: [],
          alergias: [],
          antecedentes: [],
          medicacion_habitual: [],
          borradores_pendientes: [],
          evoluciones: [],
          adjuntos_clinicos: [],
        });
      }
      if (url.endsWith("/api/v1/clinical/patients/p1/evolutions/autosave-timeout") && init?.method === "POST") {
        const body = JSON.parse(String(init.body)) as Record<string, unknown>;
        autosavePayloads.push(body);
        return mockJson({
          entrada: {
            id_entrada: "draft-ca04",
            id_paciente: "p1",
            id_profesional: MEDICO_USER.id_usuario,
            profesional_nombre: MEDICO_USER.nombre_completo,
            id_turno: null,
            estado_entrada: "BORRADOR_PENDIENTE",
            motivo_consulta: body.motivo_consulta,
            evolucion_texto: body.evolucion_texto,
            id_entrada_padre: null,
            matricula_profesional_firma: null,
            fecha_hora_registro: new Date().toISOString(),
            updated_at: new Date().toISOString(),
            adendas: [],
          },
          sesion_cerrada: true,
          detail: "Guardado automático en BORRADOR_PENDIENTE.",
        });
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/medico/hce/p1"]} />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText(/Redactá la evolución clínica/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByPlaceholderText(/Control cardiológico anual/i), {
      target: { value: "Control CA-04" },
    });
    fireEvent.change(screen.getByPlaceholderText(/Redactá la evolución clínica/i), {
      target: { value: "Evolución extensa sin guardar antes del timeout." },
    });

    fireEvent.click(screen.getByRole("button", { name: /Simular Timeout 30m \(H-01\)/i }));

    await waitFor(() => {
      expect(autosavePayloads.length).toBe(1);
      expect(autosavePayloads[0]?.evolucion_texto).toBe("Evolución extensa sin guardar antes del timeout.");
      expect(autosavePayloads[0]?.cerrar_sesion).toBe(true);
      expect(screen.getByText(/BORRADOR_PENDIENTE \(H-01\)/i)).toBeInTheDocument();
    });
  });

  it("BUG-02 & BUG-03: renders real backend telemetry KPIs and valid audit action filter options", async () => {
    window.sessionStorage.setItem("turnosmed-access-token", "tok-admin-audit");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(ADMIN_USER));
    const auditRequests: string[] = [];

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(ADMIN_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 10,
          remaining_seconds: 1790,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/admin/telemetry")) {
        return mockJson({
          metrics: {
            http: {
              total_requests: 42,
              status_classes: { "2xx": 39, "4xx": 2, "5xx": 1 },
              latency: { avg_ms: 14.6, min_ms: 1.2, max_ms: 88.0, p95_ms: 40.0 },
            },
            llm: {
              total_calls: 5,
              total_tokens: 950,
              fallback_triggers: 2,
            },
          },
          recent_events: [],
          privacy_notice: "Sin PII",
        });
      }
      if (url.includes("/api/v1/admin/audit")) {
        auditRequests.push(url);
        return mockJson([]);
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/admin/auditoria"]} />);

    await waitFor(() => {
      expect(screen.getByText("14.6 ms")).toBeInTheDocument();
      expect(screen.getByText("950")).toBeInTheDocument();
    });

    // Verify 4xx + 5xx = 3 errors and 2 LLM fallbacks
    const errorsTerm = screen.getByText("Errores HTTP").nextElementSibling;
    const fallbacksTerm = screen.getByText("Fallbacks LLM").nextElementSibling;
    expect(errorsTerm?.textContent).toBe("3");
    expect(fallbacksTerm?.textContent).toBe("2");

    const filterSelect = screen.getByLabelText("Filtrar acción de auditoría");
    fireEvent.change(filterSelect, { target: { value: "LOGIN_2FA_EXITOSO" } });

    await waitFor(() => {
      expect(auditRequests.some((u) => u.includes("accion=LOGIN_2FA_EXITOSO"))).toBe(true);
    });
  });

  it("BUG-04, BUG-05 & BUG-06: handles empty specialty, cleared date without NaN, and releases hold on back", async () => {
    const availabilityCalls: string[] = [];
    const cancelCalls: string[] = [];

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/public/specialties")) {
        return mockJson([
          { id_especialidad: "esp-1", nombre: "Cardiología", descripcion: null, activa: true },
          { id_especialidad: "esp-2", nombre: "Pediatría", descripcion: null, activa: true },
        ]);
      }
      if (url.endsWith("/api/v1/public/professionals")) {
        return mockJson([
          {
            id_usuario: "doc-1",
            nombre_completo: "Dr. Martín Gómez",
            numero_matricula: "MN-114520",
            especialidades: [{ id_especialidad: "esp-1", nombre: "Cardiología", descripcion: null, activa: true }],
          },
        ]);
      }
      if (url.includes("/api/v1/public/availability")) {
        availabilityCalls.push(url);
        return mockJson([
          {
            id_profesional: "doc-1",
            profesional_nombre: "Dr. Martín Gómez",
            id_especialidad: "esp-1",
            especialidad: "Cardiología",
            fecha_hora_inicio: new Date(Date.now() + 86_400_000).toISOString(),
            duracion_minutos: 20,
          },
        ]);
      }
      if (url.endsWith("/api/v1/public/appointments/hold") && init?.method === "POST") {
        return mockJson({
          id_turno: "turno-hold-1",
          id_paciente: "pac-1",
          paciente_dni: "28451990",
          paciente_nombre: "María López",
          id_profesional: "doc-1",
          profesional_nombre: "Dr. Martín Gómez",
          id_especialidad: "esp-1",
          especialidad_nombre: "Cardiología",
          fecha_hora_inicio: new Date(Date.now() + 86_400_000).toISOString(),
          duracion_minutos: 20,
          es_sobreturno: false,
          canal_origen: "WEB",
          estado: "SOLICITADO",
          hora_llegada_sala: null,
          bloqueo_expira_en: new Date(Date.now() + 290_000).toISOString(),
          observaciones: null,
          adjuntos_count: 0,
        });
      }
      if (url.includes("/api/v1/public/appointments/turno-hold-1/cancel") && init?.method === "POST") {
        cancelCalls.push(url);
        return mockJson({
          cancelled_automatically: true,
          estado: "CANCELADO",
          handoff_created: false,
          handoff_session_id: null,
          detail: "Bloqueo temporal liberado correctamente.",
        });
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/reservar"]} />);

    fireEvent.change(screen.getByLabelText(/DNI/i), { target: { value: "28451990" } });
    fireEvent.change(screen.getByLabelText(/Nombre y Apellido/i), { target: { value: "María López" } });
    fireEvent.change(screen.getByLabelText(/Teléfono WhatsApp/i), { target: { value: "+5491155550101" } });
    fireEvent.click(screen.getByRole("button", { name: /Continuar/i }));

    // BUG-06: Pediatría has no doctors -> warning shown and button disabled
    await waitFor(() => {
      expect(screen.getByLabelText("Especialidad")).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText("Especialidad"), { target: { value: "esp-2" } });
    expect(screen.getByText(/no tiene profesionales con agenda disponible/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Ver Horarios Disponibles/i })).toBeDisabled();

    // Switch to Cardiología and proceed to Step 3
    fireEvent.change(screen.getByLabelText("Especialidad"), { target: { value: "esp-1" } });
    fireEvent.click(screen.getByRole("button", { name: /Ver Horarios Disponibles/i }));

    await waitFor(() => {
      expect(screen.getByText(/Dr. Martín Gómez/i)).toBeInTheDocument();
    });

    // BUG-04: Clearing "Desde" must NOT trigger NaN-NaN-NaN request
    const callsBeforeClear = availabilityCalls.length;
    fireEvent.change(screen.getByLabelText("Desde"), { target: { value: "" } });
    expect(availabilityCalls.length).toBe(callsBeforeClear);
    expect(availabilityCalls.every((u) => !u.includes("NaN"))).toBe(true);

    // Restore date, select slot -> Step 4, click "Elegir otro horario" -> releases hold (BUG-05)
    fireEvent.blur(screen.getByLabelText("Desde"));
    await waitFor(() => {
      expect(screen.getByText(/Dr. Martín Gómez/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Dr\. Martín Gómez/i }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Elegir otro horario/i })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Elegir otro horario/i }));

    await waitFor(() => {
      expect(cancelCalls.length).toBe(1);
    });
  });

  it("BUG-01 & BUG-08: uses overflow-x-clip on main workspace and resets scroll on route change", async () => {
    window.sessionStorage.setItem("turnosmed-access-token", "tok-admin-scroll");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(ADMIN_USER));
    const scrollSpy = vi.fn();
    window.scrollTo = scrollSpy;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(ADMIN_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/admin/telemetry")) {
        return mockJson({ metrics: {}, recent_events: [], privacy_notice: "Sin PII" });
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/admin/usuarios"]} />);

    await waitFor(() => {
      const mainEl = document.querySelector("main");
      expect(mainEl?.className).toContain("overflow-x-clip");
      expect(mainEl?.className).not.toContain("overflow-x-hidden");
    });

    const initialCalls = scrollSpy.mock.calls.length;
    fireEvent.click(screen.getByRole("link", { name: /Auditoría/i }));

    await waitFor(() => {
      expect(scrollSpy.mock.calls.length).toBeGreaterThan(initialCalls);
    });
  });

  it("BUG-09 & BUG-10: validates Step 1 lengths, preserves Step 3 hold errors and updates Step 5 banner after cancel", async () => {
    const slotIso = new Date(Date.now() + 72 * 3600_000).toISOString();
    let failFirstHold = true;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/public/specialties")) {
        return mockJson([{ id_especialidad: "esp-1", nombre: "Cardiología", descripcion: null, activa: true }]);
      }
      if (url.endsWith("/api/v1/public/professionals")) {
        return mockJson([
          {
            id_usuario: "doc-1",
            nombre_completo: "Dr. Martín Gómez",
            numero_matricula: "MN-114520",
            especialidades: [{ id_especialidad: "esp-1", nombre: "Cardiología", descripcion: null, activa: true }],
          },
        ]);
      }
      if (url.includes("/api/v1/public/availability")) {
        return mockJson([
          {
            id_profesional: "doc-1",
            profesional_nombre: "Dr. Martín Gómez",
            id_especialidad: "esp-1",
            especialidad: "Cardiología",
            fecha_hora_inicio: slotIso,
            duracion_minutos: 30,
          },
        ]);
      }
      if (url.endsWith("/api/v1/public/appointments/hold") && init?.method === "POST") {
        if (failFirstHold) {
          failFirstHold = false;
          return mockJson(
            { detail: [{ msg: "String should have at most 120 characters" }] },
            422
          );
        }
        return mockJson({
          id_turno: "t-bug10",
          id_paciente: "pac-1",
          paciente_dni: "28451990",
          paciente_nombre: "María López",
          id_profesional: "doc-1",
          profesional_nombre: "Dr. Martín Gómez",
          id_especialidad: "esp-1",
          especialidad_nombre: "Cardiología",
          fecha_hora_inicio: slotIso,
          duracion_minutos: 30,
          es_sobreturno: false,
          canal_origen: "WEB",
          estado: "SOLICITADO",
          hora_llegada_sala: null,
          bloqueo_expira_en: new Date(Date.now() + 290_000).toISOString(),
          observaciones: null,
          adjuntos_count: 0,
        });
      }
      if (url.endsWith("/api/v1/public/appointments/t-bug10/confirm-hold")) {
        return mockJson({
          id_turno: "t-bug10",
          id_paciente: "pac-1",
          paciente_dni: "28451990",
          paciente_nombre: "María López",
          id_profesional: "doc-1",
          profesional_nombre: "Dr. Martín Gómez",
          id_especialidad: "esp-1",
          especialidad_nombre: "Cardiología",
          fecha_hora_inicio: slotIso,
          duracion_minutos: 30,
          es_sobreturno: false,
          canal_origen: "WEB",
          estado: "RESERVADO",
          hora_llegada_sala: null,
          bloqueo_expira_en: null,
          observaciones: null,
          adjuntos_count: 0,
        });
      }
      if (url.endsWith("/api/v1/public/appointments/t-bug10/cancel")) {
        return mockJson({
          cancelled_automatically: true,
          estado: "CANCELADO",
          handoff_created: false,
          handoff_session_id: null,
          detail: "Turno cancelado automáticamente y horario liberado (RN-06).",
        });
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/reservar"]} />);

    // BUG-09: Rejects overly long DNI (> 20 digits) in Step 1
    fireEvent.change(screen.getByLabelText(/DNI/i), { target: { value: "1".repeat(25) } });
    fireEvent.change(screen.getByLabelText(/Nombre y Apellido/i), { target: { value: "María López" } });
    fireEvent.change(screen.getByLabelText(/Teléfono WhatsApp/i), { target: { value: "+5491155550101" } });
    fireEvent.click(screen.getByRole("button", { name: /Continuar/i }));
    expect(screen.getByText(/entre 6 y 20 dígitos/i)).toBeInTheDocument();

    // Fix DNI and reach Step 3
    fireEvent.change(screen.getByLabelText(/DNI/i), { target: { value: "28451990" } });
    fireEvent.click(screen.getByRole("button", { name: /Continuar/i }));
    await waitFor(() => expect(screen.getByRole("button", { name: /Ver Horarios Disponibles/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Ver Horarios Disponibles/i }));

    // BUG-09 & BUG-16: 422 error on /hold is localized and NOT cleared by loadSlots
    await waitFor(() => expect(screen.getByRole("button", { name: /Dr\. Martín Gómez/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Dr\. Martín Gómez/i }));
    await waitFor(() => {
      expect(screen.getByText(/no puede superar los 120 caracteres/i)).toBeInTheDocument();
    });

    // Retry hold -> Step 4 -> Step 5 -> Cancel updates header (BUG-10)
    fireEvent.click(screen.getByRole("button", { name: /Dr\. Martín Gómez/i }));
    await waitFor(() => expect(screen.getByRole("button", { name: /Omitir y Confirmar Turno/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Omitir y Confirmar Turno/i }));
    await waitFor(() => expect(screen.getByText(/¡Turno confirmado correctamente!/i)).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /Cancelar este turno/i }));
    await waitFor(() => {
      expect(screen.getByText(/Turno cancelado y horario liberado/i)).toBeInTheDocument();
      expect(screen.queryByText(/¡Turno confirmado correctamente!/i)).not.toBeInTheDocument();
    });
  });

  it("BUG-11, BUG-15 & BUG-19: resets WA meta on phone change, searches partial DNI with q, and clears Admin tab errors", async () => {
    // 1. BUG-11: WhatsApp simulator clears lastMeta/quick_options on phone change
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.includes("/api/v1/whatsapp/simulator/message") && init?.method === "POST") {
        return mockJson({
          id_sesion: "s1",
          telefono_whatsapp: "+5491155550101",
          modo_actual: "HANDOFF_RECEPCION",
          motor_configurado: "REGLAS",
          modo_operacion: "HIBRIDO",
          estado_ticket: "ABIERTO",
          respuesta: "Derivado a recepción.",
          quick_options: ["1 - Reservar turno"],
          handoff_triggered: true,
          guardrail_triggered: true,
          fallback_triggered: false,
          paciente_id: "p1",
          paciente_nombre: "María López",
          llm_usage: null,
        });
      }
      if (url.includes("/api/v1/whatsapp/simulator/session")) {
        if (url.includes("55550101")) {
          return mockJson({
            id_sesion: "s1",
            id_paciente: "p1",
            paciente_dni: "28451990",
            paciente_nombre: "María López",
            telefono_whatsapp: "+5491155550101",
            modo_actual: "HANDOFF_RECEPCION",
            estado_ticket: "ABIERTO",
            es_alerta_cancelacion_tardia: false,
            id_recepcionista_asignado: null,
            recepcionista_nombre: null,
            resumen_contexto: { mensajes: [{ sender: "bot", text: "Derivado a recepción." }] },
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          });
        }
        return mockJson(null);
      }
      return mockJson([]);
    });

    const { unmount } = render(<AppWithRouter initialEntries={["/whatsapp-sim"]} />);
    fireEvent.change(screen.getByPlaceholderText(/Escribí un mensaje como paciente/i), {
      target: { value: "Tengo fiebre" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Enviar/i }));

    await waitFor(() => {
      expect(screen.getByText(/Sesión: HANDOFF_RECEPCION/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "1 - Reservar turno" })).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Número WhatsApp del paciente/i), {
      target: { value: "+5491155559999" },
    });

    await waitFor(() => {
      expect(screen.queryByText(/Sesión: HANDOFF_RECEPCION/i)).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "1 - Reservar turno" })).not.toBeInTheDocument();
    });
    unmount();

    // 2. BUG-15: Partial DNI search sends `q=` instead of exact `dni=`
    window.sessionStorage.setItem("turnosmed-access-token", "tok-rec-search");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(RECEPCION_USER));
    const patientUrls: string[] = [];

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(RECEPCION_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/patients")) {
        patientUrls.push(url);
        return mockJson([]);
      }
      return mockJson([]);
    });

    const dirView = render(<AppWithRouter initialEntries={["/recepcion/pacientes"]} />);
    await waitFor(() => expect(screen.getByPlaceholderText(/DNI/i)).toBeInTheDocument());
    fireEvent.change(screen.getByPlaceholderText(/DNI/i), { target: { value: "2845" } });
    fireEvent.click(screen.getByRole("button", { name: /Buscar/i }));
    await waitFor(() => {
      expect(patientUrls.some((u) => u.includes("q=2845") && !u.includes("dni=2845"))).toBe(true);
    });
    dirView.unmount();

    // 3. BUG-19: Switching tabs in AdminUsersView clears previous form errors
    window.sessionStorage.setItem("turnosmed-access-token", "tok-admin-tab");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(ADMIN_USER));
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(ADMIN_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.endsWith("/api/v1/admin/users") && init?.method === "POST") {
        return mockJson({ detail: "La contraseña debe incluir al menos una letra mayúscula." }, 400);
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/admin/usuarios"]} />);
    await waitFor(() => expect(screen.getByRole("button", { name: /Nuevo Usuario/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Nuevo Usuario/i }));
    fireEvent.change(screen.getByPlaceholderText(/Mayúscula, minúscula y número/i), { target: { value: "abcdefgh" } });
    fireEvent.change(screen.getByPlaceholderText(/MN-145820/i), { target: { value: "MN-999999" } });
    const textInputs = document.querySelectorAll("form input");
    fireEvent.change(textInputs[0]!, { target: { value: "Dr. Prueba" } });
    fireEvent.change(textInputs[1]!, { target: { value: "dr.prueba@turnosmed.local" } });
    fireEvent.click(screen.getByRole("button", { name: /Crear Usuario/i }));

    await waitFor(() => {
      expect(screen.getByText(/al menos una letra mayúscula/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Especialidades y Agendas Base/i }));
    expect(screen.queryByText(/al menos una letra mayúscula/i)).not.toBeInTheDocument();
  });

  it("BUG-07, BUG-16, BUG-17 & BUG-18: dynamic ABAC badges, handoff 1000-char counter, mobile agenda cards and HCE fecha_aproximada", async () => {
    // 1. BUG-07: Dynamic ABAC RoleBadge updates on toggle without hardcoded suffixes
    window.sessionStorage.setItem("turnosmed-access-token", "tok-admin-bug07");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(ADMIN_USER));
    const cleanRecep = { ...RECEPCION_USER, nombre_completo: "Ana Gómez", permiso_hce_especial: false };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(ADMIN_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.endsWith("/api/v1/admin/users")) return mockJson([ADMIN_USER, cleanRecep]);
      if (url.includes(`/api/v1/admin/users/${cleanRecep.id_usuario}`) && init?.method === "PATCH") {
        return mockJson({ ...cleanRecep, permiso_hce_especial: true });
      }
      return mockJson([]);
    });

    const adminView = render(<AppWithRouter initialEntries={["/admin/usuarios"]} />);
    await waitFor(() => expect(screen.getByText("Ana Gómez")).toBeInTheDocument());
    expect(screen.getByText("Sin acceso HCE")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Sin acceso HCE" }));
    await waitFor(() => {
      expect(screen.getByText("Lectura HCE Activa")).toBeInTheDocument();
      expect(screen.getByText("RECEPCIONISTA · HCE")).toBeInTheDocument();
    });
    adminView.unmount();

    // 2. BUG-16: Handoff reply input enforces maxLength=1000 and shows live character counter
    window.sessionStorage.setItem("turnosmed-access-token", "tok-rec-bug16");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(cleanRecep));
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(cleanRecep);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/handoff/tickets")) {
        return mockJson([
          {
            id_sesion: "h-1",
            id_paciente: "p1",
            paciente_dni: "28451990",
            paciente_nombre: "María López",
            telefono_whatsapp: "+5491155550101",
            modo_actual: "HANDOFF_RECEPCION",
            estado_ticket: "EN_ATENCION",
            es_alerta_cancelacion_tardia: false,
            id_recepcionista_asignado: cleanRecep.id_usuario,
            recepcionista_nombre: "Ana Gómez",
            resumen_contexto: { motivo: "Consulta", mensajes: [{ sender: "paciente", text: "Hola" }] },
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          },
        ]);
      }
      return mockJson([]);
    });

    const handoffView = render(<AppWithRouter initialEntries={["/recepcion/derivaciones"]} />);
    await waitFor(() =>
      expect(screen.getByPlaceholderText(/Escribí una respuesta al paciente por WhatsApp/i)).toBeInTheDocument()
    );
    const replyInput = screen.getByPlaceholderText(/Escribí una respuesta al paciente por WhatsApp/i) as HTMLInputElement;
    expect(replyInput.maxLength).toBe(1000);
    fireEvent.change(replyInput, { target: { value: "Hola María" } });
    expect(screen.getByText("10/1000 caracteres")).toBeInTheDocument();
    handoffView.unmount();

    // 3. BUG-17: Mobile cards (md:hidden) render alongside desktop table in /medico/agenda
    window.sessionStorage.setItem("turnosmed-access-token", "tok-med-bug17");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(MEDICO_USER));
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(MEDICO_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/appointments")) {
        return mockJson([
          {
            id_turno: "t-mob-1",
            id_paciente: "p1",
            paciente_dni: "28451990",
            paciente_nombre: "María López",
            id_profesional: MEDICO_USER.id_usuario,
            profesional_nombre: MEDICO_USER.nombre_completo,
            id_especialidad: "esp-1",
            especialidad_nombre: "Cardiología",
            fecha_hora_inicio: new Date().toISOString(),
            duracion_minutos: 30,
            es_sobreturno: false,
            canal_origen: "WEB",
            estado: "EN_ATENCION",
            hora_llegada_sala: null,
            bloqueo_expira_en: null,
            observaciones: null,
            adjuntos_count: 0,
          },
        ]);
      }
      if (url.includes("/api/v1/waiting-room")) {
        return mockJson({ fecha: "2026-12-10", en_sala_de_espera: [], en_atencion: [] });
      }
      return mockJson([]);
    });

    const agendaView = render(<AppWithRouter initialEntries={["/medico/agenda"]} />);
    await waitFor(() => {
      const articles = document.querySelectorAll("article");
      expect(articles.length).toBeGreaterThanOrEqual(1);
      expect(screen.getAllByRole("button", { name: /Finalizar/i }).length).toBeGreaterThanOrEqual(2);
    });
    agendaView.unmount();

    // 4. BUG-18: Antecedentes fecha_aproximada surfaces backend validation error cleanly
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(MEDICO_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
          ultima_actividad: new Date().toISOString(),
        });
      }
      if (url.includes("/api/v1/clinical/patients/p1/hce")) {
        return mockJson({
          solo_lectura: false,
          paciente: { id_paciente: "p1", dni: "28451990", nombre_completo: "María López", obra_social_prepaga: "OSDE", nro_afiliado: "1" },
          tiene_alergia_grave: false,
          banner_alergias: [],
          alergias: [],
          antecedentes: [],
          medicacion_habitual: [],
          borradores_pendientes: [],
          evoluciones: [],
          adjuntos_clinicos: [],
        });
      }
      if (url.endsWith("/api/v1/clinical/patients/p1/antecedents") && init?.method === "POST") {
        return mockJson(
          { detail: [{ msg: "Value error, La fecha aproximada ingresada no existe en el calendario." }] },
          422
        );
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/medico/hce/p1"]} />);
    await waitFor(() => expect(screen.getByRole("button", { name: /Antecedentes/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Antecedentes/i }));
    fireEvent.click(screen.getByRole("button", { name: /^Registrar$/i }));

    const fechaInput = screen.getByPlaceholderText(/Fecha aprox\./i) as HTMLInputElement;
    expect(fechaInput.maxLength).toBe(20);
    fireEvent.change(screen.getByPlaceholderText(/Descripción del antecedente/i), {
      target: { value: "Hipertensión QA" },
    });
    fireEvent.change(fechaInput, { target: { value: "99/99/2099" } });
    fireEvent.click(screen.getByRole("button", { name: /^Guardar$/i }));

    await waitFor(() => {
      expect(screen.getByText(/no existe en el calendario/i)).toBeInTheDocument();
    });
  });

  it("renders ADMIN Métricas y Servidor dashboard in sidebar with tokens, server resources and reset flow", async () => {
    window.sessionStorage.setItem("turnosmed-access-token", "tok-admin");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(ADMIN_USER));

    let resetCalled = false;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(ADMIN_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          timeout_inactividad_min: 30,
          warning_inactividad_min: 28,
          elapsed_seconds: 60,
          remaining_seconds: 1740,
          warning_active: false,
          expired: false,
        });
      }
      if (url.includes("/api/v1/admin/telemetry/reset") && init?.method === "POST") {
        resetCalled = true;
        return mockJson({
          detail: "Contadores de telemetría en memoria reiniciados correctamente.",
          reset_at: "2026-12-11T12:00:00Z",
        });
      }
      if (url.includes("/api/v1/admin/telemetry")) {
        return mockJson({
          metrics: {
            started_at: "2026-12-11T10:00:00Z",
            uptime_seconds: 7200,
            http: {
              total_requests: resetCalled ? 0 : 128,
              error_requests: resetCalled ? 0 : 4,
              rate_limited_requests: 1,
              requests_per_minute: 18,
              status_classes: { "2xx": 124, "4xx": 4 },
              status_codes: { "200": 124, "403": 3, "429": 1 },
              latency: { avg_ms: 24.5, min_ms: 2.1, max_ms: 140.2, p95_ms: 68.4 },
              top_endpoints: [
                {
                  method: "GET",
                  path: "/api/v1/admin/telemetry",
                  count: 42,
                  error_count: 0,
                  avg_latency_ms: 15.2,
                  max_latency_ms: 44.0,
                },
              ],
            },
            llm: {
              total_calls: resetCalled ? 0 : 12,
              error_calls: 0,
              guardrail_blocks: 2,
              fallback_triggers: 1,
              prompt_tokens: resetCalled ? 0 : 3200,
              completion_tokens: resetCalled ? 0 : 950,
              total_tokens: resetCalled ? 0 : 4150,
              avg_tokens_per_call: 345.8,
              by_provider: { groq: 12 },
              by_model: {
                "llama-3.1-8b-instant": {
                  calls: 12,
                  prompt_tokens: 3200,
                  completion_tokens: 950,
                  total_tokens: 4150,
                },
              },
              recent_calls: [
                {
                  timestamp: "2026-12-11T11:55:00Z",
                  provider: "groq",
                  model: "llama-3.1-8b-instant",
                  prompt_tokens: 280,
                  completion_tokens: 70,
                  total_tokens: 350,
                  latency_ms: 210.5,
                  status: "ok",
                  guardrail_triggered: false,
                  fallback_triggered: false,
                },
              ],
              latency: { avg_ms: 215.0, min_ms: 110.0, max_ms: 410.0, p95_ms: 390.0 },
            },
          },
          server: {
            hostname: "turnosmed-prod-01",
            os: "Linux 6.6",
            architecture: "x86_64",
            python_version: "3.12.8",
            pid: 42,
            cpu_count: 4,
            cpu_percent: 23.5,
            process_cpu_seconds: 18.4,
            load_avg: { "1m": 0.42, "5m": 0.35, "15m": 0.28 },
            active_threads: 12,
            memory: {
              process_rss_mb: 148.5,
              system_total_mb: 4096,
              system_available_mb: 2560,
              system_used_mb: 1536,
              system_used_percent: 37.5,
            },
            disk: { total_gb: 80, used_gb: 24, free_gb: 56, used_percent: 30.0 },
            db_pool: { pool_type: "QueuePool", size: 5, checked_in: 4, checked_out: 1, overflow: 0 },
          },
          dependencies: {
            postgresql: { status: "ok", latency_ms: 4.2 },
            object_storage: { status: "ok", latency_ms: 11.8 },
          },
          runtime: {
            service: "TurnosMed API",
            version: "1.0.0",
            environment: "production",
            demo_mode: false,
            llm_provider: "groq",
            llm_model: "llama-3.1-8b-instant",
            rate_limit_per_ip_per_min: 120,
            rate_limit_per_user_per_min: 180,
            rate_limit_auth_per_ip_per_min: 20,
          },
          recent_events: [
            {
              timestamp: "2026-12-11T11:55:00Z",
              event: "llm.inference",
              request_id: "req-12345678",
              ai_usage: {
                provider: "groq",
                model: "llama-3.1-8b-instant",
                prompt_tokens: 280,
                completion_tokens: 70,
                latency_ms: 210.5,
                status: "ok",
              },
            },
          ],
          privacy_notice: "Telemetría técnica sanitizada sin PII ni datos clínicos (Ley 25.326 / CA-03).",
        });
      }
      return mockJson({});
    });

    render(<AppWithRouter initialEntries={["/admin/metricas"]} />);

    await waitFor(() => {
      expect(screen.getByText("Métricas y Servidor")).toBeInTheDocument();
      expect(screen.getByText(/Métricas del Sistema y Servidor/i)).toBeInTheDocument();
      expect(screen.getByText(/Consumo de Tokens e Inferencia IA/i)).toBeInTheDocument();
      expect(screen.getByText(/Uso del Servidor, Recursos e Infraestructura/i)).toBeInTheDocument();
      expect(screen.getByText("23.5%")).toBeInTheDocument();
      expect(screen.getByText("37.5%")).toBeInTheDocument();
      expect(screen.getByText("llama-3.1-8b-instant")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Reiniciar contadores/i }));
    fireEvent.click(screen.getByRole("button", { name: /Sí, reiniciar/i }));

    await waitFor(() => {
      expect(resetCalled).toBe(true);
      expect(
        screen.getByText(/Contadores de telemetría en memoria reiniciados correctamente/i)
      ).toBeInTheDocument();
    });
  });

  it("blocks non-ADMIN roles from accessing /admin/metricas (CA-03)", async () => {
    window.sessionStorage.setItem("turnosmed-access-token", "tok-recep");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(RECEPCION_USER));

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(RECEPCION_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          timeout_inactividad_min: 30,
          warning_inactividad_min: 28,
          elapsed_seconds: 10,
          remaining_seconds: 1790,
          warning_active: false,
          expired: false,
        });
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/admin/metricas"]} />);

    await waitFor(() => {
      expect(
        screen.getByText(/Acceso Restringido por Segregación de Roles \(403 · CA-03\)/i)
      ).toBeInTheDocument();
    });
  });
});
