import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../../context/AuthContext";
import type { UserPublic } from "../../types/api";
import { PatientsDirectoryView } from "./PatientsDirectoryView";
import { ReceptionAgendaView } from "./ReceptionAgendaView";

const RECEP_USER = {
  id_usuario: "10000000-0000-0000-0000-000000000004",
  email: "recepcion@turnosmed.local",
  nombre_completo: "Ana Gómez (Recepción)",
  rol: "RECEPCIONISTA" as const,
  numero_matricula: null,
  permiso_hce_especial: true,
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

const PATIENT_1 = {
  id_paciente: "pat-1",
  dni: "30111222",
  nombre_completo: "Juan Díaz",
  telefono_whatsapp: "+5491144445555",
  email: "juan@correo.com",
  obra_social_prepaga: "OSDE",
  nro_afiliado: "12345",
  created_at: "2026-12-01T10:00:00Z",
};

function mockJson(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function seedSession(user: UserPublic = RECEP_USER) {
  window.sessionStorage.setItem("turnosmed-access-token", "tok-test");
  window.sessionStorage.setItem("turnosmed-user", JSON.stringify(user));
}

function renderWithAuth(ui: React.ReactElement) {
  return render(
    <MemoryRouter>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>
  );
}

describe("Reception Views (PatientsDirectory, QuickAdd, AttachmentsDrawer, Agenda)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("lists, searches, creates, edits patients and manages AdminAttachmentsDrawer", async () => {
    seedSession(RECEP_USER);
    const patientsState = [PATIENT_1];
    const docsState = [
      {
        id_documento: "doc-1",
        id_paciente: "pat-1",
        id_turno: null,
        id_evolucion: null,
        categoria: "ADMINISTRATIVO" as const,
        nombre_archivo_original: "carnet_osde.pdf",
        mime_type: "application/pdf",
        tamano_bytes: 102400,
        subido_por_canal: "RECEPCION" as const,
        created_at: "2026-12-10T10:00:00Z",
      },
    ];
    const openSpy = vi.spyOn(window, "open").mockImplementation(() => null);

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      if (url.endsWith("/api/v1/auth/me")) return mockJson(RECEP_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({ authenticated: true, idle_seconds: 10, remaining_seconds: 1790, timeout_minutes: 30, warning_minutes: 28, warning_active: false });
      }
      if (url.includes("/api/v1/patients") && method === "GET" && !url.includes("/attachments")) {
        if (url.includes("dni=999999") || url.includes("q=999999")) return mockJson([]);
        return mockJson(patientsState);
      }
      if (url.endsWith("/api/v1/patients") && method === "POST") {
        const created = { ...PATIENT_1, id_paciente: "pat-2", dni: "35123456", nombre_completo: "Sofía Martínez" };
        patientsState.push(created);
        return mockJson(created, 201);
      }
      if (url.endsWith("/api/v1/patients/pat-1") && method === "PATCH") {
        return mockJson({ ...PATIENT_1, nombre_completo: "Juan Carlos Díaz" });
      }
      if (url.includes("/api/v1/clinical/patients/pat-1/attachments") && method === "GET") {
        return mockJson(docsState);
      }
      if (url.includes("/api/v1/clinical/patients/pat-1/attachments") && method === "POST") {
        return mockJson(docsState[0], 201);
      }
      if (url.endsWith("/api/v1/clinical/attachments/doc-1/download-url")) {
        return mockJson({ signed_url: "https://minio.local/signed/carnet_osde.pdf", expires_in_seconds: 300 });
      }
      return mockJson({});
    });

    renderWithAuth(<PatientsDirectoryView />);

    await waitFor(() => {
      expect(screen.getByText("Juan Díaz")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Ver HCE \(Lectura\)/i })).toBeInTheDocument();
    });

    // Search by DNI returning empty
    const searchInput = screen.getByPlaceholderText(/Buscar por DNI/i);
    fireEvent.change(searchInput, { target: { value: "999999" } });
    fireEvent.click(screen.getByRole("button", { name: /^Buscar$/i }));
    await waitFor(() => {
      expect(screen.getByText(/No se encontraron pacientes/i)).toBeInTheDocument();
    });

    // Clear search with Actualizar
    fireEvent.click(screen.getByRole("button", { name: /Actualizar/i }));
    await waitFor(() => {
      expect(screen.getByText("Juan Díaz")).toBeInTheDocument();
    });

    // Open QuickAddPatientModal, test DNI validation, then create
    fireEvent.click(screen.getByRole("button", { name: /\+ Agregar Paciente/i }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/DNI \*/i), { target: { value: "123" } });
    fireEvent.change(screen.getByLabelText(/Nombre y Apellido \*/i), { target: { value: "Sofía Martínez" } });
    fireEvent.click(screen.getByRole("button", { name: /Registrar Paciente/i }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/al menos 6 dígitos/i);
    });

    fireEvent.change(screen.getByLabelText(/DNI \*/i), { target: { value: "35123456" } });
    fireEvent.click(screen.getByRole("button", { name: /Registrar Paciente/i }));
    await waitFor(() => {
      expect(screen.getByText("Sofía Martínez")).toBeInTheDocument();
    });

    // Edit patient
    fireEvent.click(screen.getAllByRole("button", { name: /Editar/i })[0]);
    expect(screen.getByText(/Editar ficha administrativa/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Guardar ficha/i }));
    await waitFor(() => {
      expect(screen.getByText("Juan Carlos Díaz")).toBeInTheDocument();
    });

    // Open AdminAttachmentsDrawer
    fireEvent.click(screen.getAllByRole("button", { name: /Adjuntos/i })[0]);
    await waitFor(() => {
      expect(screen.getByText("carnet_osde.pdf")).toBeInTheDocument();
    });

    // Open signed URL
    fireEvent.click(screen.getByRole("button", { name: /Abrir \(5m\)/i }));
    await waitFor(() => {
      expect(openSpy).toHaveBeenCalledWith("https://minio.local/signed/carnet_osde.pdf", "_blank", "noopener,noreferrer");
    });

    // Upload valid file
    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const validFile = new File(["%PDF-1.4"], "orden.pdf", { type: "application/pdf" });
    fireEvent.change(fileInput, { target: { files: [validFile] } });
    await waitFor(() => {
      expect(fetchSpy.mock.calls.some(([u, init]) => String(u).includes("/attachments") && init?.method === "POST")).toBe(true);
    });

    // Close drawer
    fireEvent.click(screen.getByRole("button", { name: /^Cerrar$/i }));
  }, 15000);

  it("renders ReceptionAgendaView, waiting room actions, transitions, Turno/Sobreturno creation, and Cancel Day H-03", async () => {
    seedSession(MEDICO_USER);
    const appts = [
      {
        id_turno: "t-1",
        id_paciente: "pat-1",
        paciente_nombre: "Juan Díaz",
        paciente_dni: "30111222",
        id_profesional: MEDICO_USER.id_usuario,
        profesional_nombre: MEDICO_USER.nombre_completo,
        id_especialidad: "esp-1",
        especialidad_nombre: "Cardiología",
        fecha_hora_inicio: "2026-12-10T10:00:00-03:00",
        duracion_minutos: 30,
        estado: "RESERVADO" as const,
        es_sobreturno: false,
        canal_origen: "RECEPCION" as const,
        observaciones: null,
        hold_expires_at: null,
        created_at: "2026-12-10T09:00:00Z",
      },
      {
        id_turno: "t-2",
        id_paciente: "pat-1",
        paciente_nombre: "Juan Díaz",
        paciente_dni: "30111222",
        id_profesional: MEDICO_USER.id_usuario,
        profesional_nombre: MEDICO_USER.nombre_completo,
        id_especialidad: "esp-1",
        especialidad_nombre: "Cardiología",
        fecha_hora_inicio: "2026-12-10T10:30:00-03:00",
        duracion_minutos: 30,
        estado: "CONFIRMADO" as const,
        es_sobreturno: true,
        canal_origen: "WHATSAPP" as const,
        observaciones: "Control",
        hold_expires_at: null,
        created_at: "2026-12-10T09:05:00Z",
      },
    ];

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      if (url.endsWith("/api/v1/auth/me")) return mockJson(MEDICO_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({ authenticated: true, idle_seconds: 10, remaining_seconds: 1790, timeout_minutes: 30, warning_minutes: 28, warning_active: false });
      }
      if (url.includes("/api/v1/public/professionals")) {
        return mockJson([
          {
            id_usuario: MEDICO_USER.id_usuario,
            nombre_completo: MEDICO_USER.nombre_completo,
            numero_matricula: "MN-114520",
            especialidades: [{ id_especialidad: "esp-1", nombre: "Cardiología" }],
          },
        ]);
      }
      if (url.includes("/api/v1/patients")) return mockJson([PATIENT_1]);
      if (url.includes("/api/v1/appointments") && method === "GET") return mockJson(appts);
      if (url.includes("/api/v1/waiting-room") && method === "GET") {
        return mockJson({
          fecha: "2026-12-10",
          en_sala_de_espera: [
            {
              id_turno: "t-3",
              id_paciente: "pat-1",
              paciente_nombre: "María Sala",
              paciente_dni: "29111222",
              id_profesional: MEDICO_USER.id_usuario,
              profesional_nombre: MEDICO_USER.nombre_completo,
              fecha_hora_inicio: "2026-12-10T09:30:00-03:00",
              estado: "EN_SALA_ESPERA",
              es_sobreturno: false,
            },
          ],
          en_atencion: [
            {
              id_turno: "t-4",
              id_paciente: "pat-1",
              paciente_nombre: "Pedro Consulta",
              paciente_dni: "28111222",
              id_profesional: MEDICO_USER.id_usuario,
              profesional_nombre: MEDICO_USER.nombre_completo,
              fecha_hora_inicio: "2026-12-10T09:00:00-03:00",
              estado: "EN_CONSULTA",
              es_sobreturno: false,
            },
          ],
          total_esperando: 1,
          total_en_consulta: 1,
        });
      }
      if (url.includes("/waiting-room/") && method === "POST") {
        return mockJson(appts[0]);
      }
      if (url.includes("/transition") && method === "POST") {
        return mockJson(appts[0]);
      }
      if (url.endsWith("/api/v1/appointments") && method === "POST") {
        return mockJson({ ...appts[0], id_turno: "t-new", es_sobreturno: true }, 201);
      }
      if (url.endsWith("/api/v1/scheduling/cancel-day") && method === "POST") {
        return mockJson({
          turnos_afectados: 2,
          notificaciones_prioritarias: [
            {
              id_turno: "t-1",
              paciente_nombre: "Juan Díaz",
              telefono_whatsapp: "+5491144445555",
              mensaje_whatsapp_enviado: "Turno reprogramado por ausencia médica.",
            },
          ],
        });
      }
      return mockJson({});
    });

    renderWithAuth(<ReceptionAgendaView doctorOnlyMode />);

    await waitFor(() => {
      expect(screen.getByText(/Mi Agenda y Sala de Espera/i)).toBeInTheDocument();
      expect(screen.getByText("María Sala")).toBeInTheDocument();
      expect(screen.getByText("Pedro Consulta")).toBeInTheDocument();
    });

    // Waiting room actions: Llamar, and verify Abrir HCE in consultation
    fireEvent.click(screen.getByRole("button", { name: /^Llamar$/i }));
    await waitFor(() => {
      expect(fetchSpy.mock.calls.some(([u]) => String(u).includes("/waiting-room/t-3/call"))).toBe(true);
    });
    expect(screen.getAllByRole("button", { name: /Abrir HCE/i }).length).toBeGreaterThanOrEqual(1);

    // Quick transition Confirmar
    fireEvent.click(screen.getAllByRole("button", { name: /^Confirmar$/i })[0]);
    await waitFor(() => {
      expect(fetchSpy.mock.calls.some(([u]) => String(u).includes("/t-1/transition"))).toBe(true);
    });

    // Create Sobreturno RN-01
    fireEvent.click(screen.getByRole("button", { name: /\+ Sobreturno \(RN-01\)/i }));
    const selects = screen.getAllByRole("combobox");
    fireEvent.change(selects[0], { target: { value: "pat-1" } });
    fireEvent.click(screen.getByRole("button", { name: /Confirmar Sobreturno/i }));
    await waitFor(() => {
      expect(screen.getByText(/Sobreturno \(RN-01\) registrado/i)).toBeInTheDocument();
    });

    // Cancel Day H-03
    fireEvent.click(screen.getByRole("button", { name: /Cancelar Jornada \(H-03\)/i }));
    fireEvent.click(screen.getByRole("button", { name: /Confirmar Cancelación de Jornada/i }));
    await waitFor(() => {
      expect(screen.getByText(/Jornada cancelada \(H-03\): 2 turno\(s\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Notificaciones prioritarias H-03 generadas/i)).toBeInTheDocument();
    });
  }, 15000);
});
