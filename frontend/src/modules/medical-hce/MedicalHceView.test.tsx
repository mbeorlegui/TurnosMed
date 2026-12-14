import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../../context/AuthContext";
import { MedicalHceView } from "./MedicalHceView";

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

function mockJson(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function buildHcePayload() {
  return {
    paciente: {
      id_paciente: "pat-1",
      dni: "30111222",
      nombre_completo: "Juan Díaz",
      telefono_whatsapp: "+5491144445555",
      email: "juan@correo.com",
      obra_social_prepaga: "OSDE",
      nro_afiliado: "12345",
      created_at: "2026-12-01T10:00:00Z",
    },
    solo_lectura: false,
    tiene_alergia_grave: true,
    banner_alergias: [
      {
        id_alergia: "al-1",
        id_paciente: "pat-1",
        alergeno: "Penicilina",
        tipo_alergia: "MEDICAMENTO",
        severidad: "GRAVE_ANAFILAXIA",
        reaccion_observada: "Edema de glotis",
        activo: true,
        created_at: "2026-12-01T10:00:00Z",
      },
    ],
    alergias: [
      {
        id_alergia: "al-1",
        id_paciente: "pat-1",
        alergeno: "Penicilina",
        tipo_alergia: "MEDICAMENTO",
        severidad: "GRAVE_ANAFILAXIA",
        reaccion_observada: "Edema de glotis",
        activo: true,
        created_at: "2026-12-01T10:00:00Z",
      },
    ],
    antecedentes: [
      {
        id_antecedente: "ant-1",
        id_paciente: "pat-1",
        categoria: "MEDICO",
        descripcion: "Hipertensión arterial",
        fecha_aproximada: "2020",
        observaciones: null,
        activo: true,
        created_at: "2026-12-01T10:00:00Z",
      },
    ],
    medicacion_habitual: [
      {
        id_medicacion: "med-1",
        id_paciente: "pat-1",
        principio_activo_o_nombre: "Enalapril 10mg",
        dosis_frecuencia: "1 comp / día",
        fecha_inicio: "2021-01-01",
        activo: true,
        created_at: "2026-12-01T10:00:00Z",
      },
    ],
    adjuntos_clinicos: [
      {
        id_documento: "doc-clin-1",
        id_paciente: "pat-1",
        id_turno: null,
        id_evolucion: null,
        categoria: "CLINICO",
        nombre_archivo_original: "ecg_2026.pdf",
        mime_type: "application/pdf",
        tamano_bytes: 51200,
        subido_por_canal: "MEDICO",
        created_at: "2026-12-05T10:00:00Z",
      },
    ],
    borradores_pendientes: [
      {
        id_entrada: "draft-1",
        id_paciente: "pat-1",
        id_profesional: MEDICO_USER.id_usuario,
        profesional_nombre: MEDICO_USER.nombre_completo,
        matricula_profesional_firma: null,
        id_turno: null,
        id_entrada_padre: null,
        tipo_registro: "EVOLUCION",
        motivo_consulta: "Control previo pendiente",
        evolucion_texto: "Texto en curso...",
        estado: "BORRADOR_PENDIENTE",
        fecha_hora_registro: "2026-12-09T11:00:00Z",
        updated_at: "2026-12-09T11:05:00Z",
        adendas: [],
      },
    ],
    evoluciones: [
      {
        id_entrada: "ev-closed-1",
        id_paciente: "pat-1",
        id_profesional: MEDICO_USER.id_usuario,
        profesional_nombre: MEDICO_USER.nombre_completo,
        matricula_profesional_firma: "MN-114520",
        id_turno: null,
        id_entrada_padre: null,
        tipo_registro: "EVOLUCION",
        motivo_consulta: "Chequeo anual",
        evolucion_texto: "Paciente normotenso.",
        estado: "CERRADA_INMUTABLE",
        fecha_hora_registro: "2026-12-01T10:00:00Z",
        updated_at: "2026-12-01T10:15:00Z",
        adendas: [],
      },
    ],
  };
}

describe("MedicalHceView", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    window.sessionStorage.setItem("turnosmed-access-token", "tok-medico");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(MEDICO_USER));
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("exercises basal profile (create + deactivate), clinical studies, draft resume, immutable close, and addendum", async () => {
    const openSpy = vi.spyOn(window, "open").mockImplementation(() => null);
    const hcePayload = buildHcePayload();

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      if (url.endsWith("/api/v1/auth/me")) return mockJson(MEDICO_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({ authenticated: true, idle_seconds: 10, remaining_seconds: 1790, timeout_minutes: 30, warning_minutes: 28, warning_active: false });
      }
      if (url.includes("/api/v1/clinical/patients/pat-1/hce")) return mockJson(hcePayload);
      if (url.endsWith("/api/v1/clinical/patients/pat-1/allergies") && method === "POST") {
        return mockJson({ id_alergia: "al-2", alergeno: "Ibuprofeno", tipo_alergia: "MEDICAMENTO", severidad: "MODERADA", activo: true }, 201);
      }
      if (url.endsWith("/api/v1/clinical/allergies/al-1/deactivate") && method === "POST") {
        return mockJson({ ...hcePayload.alergias[0], activo: false });
      }
      if (url.endsWith("/api/v1/clinical/patients/pat-1/antecedents") && method === "POST") {
        return mockJson({ id_antecedente: "ant-2", categoria: "MEDICO", descripcion: "Diabetes", activo: true }, 201);
      }
      if (url.endsWith("/api/v1/clinical/antecedents/ant-1/deactivate") && method === "POST") {
        return mockJson({ ...hcePayload.antecedentes[0], activo: false });
      }
      if (url.endsWith("/api/v1/clinical/patients/pat-1/medications") && method === "POST") {
        return mockJson({ id_medicacion: "med-2", principio_activo_o_nombre: "Aspirina", dosis_frecuencia: "100mg", activo: true }, 201);
      }
      if (url.endsWith("/api/v1/clinical/medications/med-1/deactivate") && method === "POST") {
        return mockJson({ ...hcePayload.medicacion_habitual[0], activo: false });
      }
      if (url.includes("/api/v1/clinical/patients/pat-1/attachments") && method === "POST") {
        return mockJson(hcePayload.adjuntos_clinicos[0], 201);
      }
      if (url.endsWith("/api/v1/clinical/attachments/doc-clin-1/download-url")) {
        return mockJson({ signed_url: "https://minio.local/signed/ecg_2026.pdf", expires_in_seconds: 300 });
      }
      if (url.endsWith("/api/v1/clinical/evolutions/draft-1") && method === "PATCH") {
        return mockJson({ ...hcePayload.borradores_pendientes[0], evolucion_texto: "Actualizado" });
      }
      if (url.endsWith("/api/v1/clinical/evolutions/draft-1/close") && method === "POST") {
        return mockJson({ ...hcePayload.evoluciones[0], id_entrada: "draft-1", estado: "CERRADA_INMUTABLE" });
      }
      if (url.endsWith("/api/v1/clinical/evolutions/ev-closed-1/addenda") && method === "POST") {
        return mockJson({ ...hcePayload.evoluciones[0], id_entrada: "ad-1", tipo_registro: "ADENDA" }, 201);
      }
      return mockJson({});
    });

    render(
      <MemoryRouter initialEntries={["/medico/hce/pat-1"]}>
        <AuthProvider>
          <Routes>
            <Route path="/medico/hce/:patientId" element={<MedicalHceView />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/Historia Clínica · Juan Díaz/i)).toBeInTheDocument();
      expect(screen.getByText(/PENICILINA \(Anafilaxia\)/i)).toBeInTheDocument();
    });

    // Add allergy + deactivate existing
    fireEvent.click(screen.getByRole("button", { name: /^Registrar$/i }));
    fireEvent.change(screen.getByPlaceholderText(/Alérgeno/i), { target: { value: "Ibuprofeno" } });
    fireEvent.click(screen.getByRole("button", { name: /^Guardar$/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Perfil clínico basal actualizado/i);
    });

    fireEvent.click(screen.getByRole("button", { name: /^Desactivar$/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/desactivado lógicamente/i);
    });

    // Switch to Antecedentes tab, add & deactivate
    fireEvent.click(screen.getByRole("button", { name: /Antecedentes \(1\)/i }));
    fireEvent.click(screen.getByRole("button", { name: /^Registrar$/i }));
    fireEvent.change(screen.getByPlaceholderText(/Descripción del antecedente/i), { target: { value: "Diabetes" } });
    fireEvent.click(screen.getByRole("button", { name: /^Guardar$/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Perfil clínico basal actualizado/i);
    });

    fireEvent.click(screen.getByRole("button", { name: /^Desactivar$/i }));
    await waitFor(() => {
      expect(fetchSpy.mock.calls.some(([u, init]) => String(u).includes("/antecedents/ant-1/deactivate") && init?.method === "POST")).toBe(true);
    });

    // Switch to Medicación tab, add & deactivate
    fireEvent.click(screen.getByRole("button", { name: /Medicación \(1\)/i }));
    fireEvent.click(screen.getByRole("button", { name: /^Registrar$/i }));
    fireEvent.change(screen.getByPlaceholderText(/Principio activo o fármaco/i), { target: { value: "Aspirina" } });
    fireEvent.change(screen.getByPlaceholderText(/Dosis y frecuencia/i), { target: { value: "100mg/día" } });
    fireEvent.click(screen.getByRole("button", { name: /^Guardar$/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Perfil clínico basal actualizado/i);
    });

    // Switch to Estudios PDF tab, open signed URL, upload study
    fireEvent.click(screen.getByRole("button", { name: /Estudios PDF \(1\)/i }));
    fireEvent.click(screen.getByRole("button", { name: /Ver \(5m\)/i }));
    await waitFor(() => {
      expect(openSpy).toHaveBeenCalledWith("https://minio.local/signed/ecg_2026.pdf", "_blank", "noopener,noreferrer");
    });

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(fileInput, { target: { files: [new File(["%PDF-1.4"], "lab.pdf", { type: "application/pdf" })] } });
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Estudio clínico subido/i);
    });

    // Resume pending draft, save draft, and close immutable
    fireEvent.click(screen.getByRole("button", { name: /Retomar borrador/i }));
    fireEvent.change(screen.getByLabelText(/Evolución \/ Examen físico/i), {
      target: { value: "Evolución completa firmada." },
    });
    fireEvent.click(screen.getByRole("button", { name: /Guardar Borrador/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Borrador guardado/i);
    });

    fireEvent.click(screen.getByRole("button", { name: /Cerrar Inmutable/i }));
    fireEvent.click(screen.getByRole("button", { name: /Sí, Firmar y Cerrar Inmutable/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Evolución firmada y cerrada de forma inmutable/i);
    });

    // Add addendum to closed evolution
    fireEvent.click(screen.getByRole("button", { name: /\+ Adenda/i }));
    fireEvent.change(screen.getByPlaceholderText(/Aclaración o rectificación/i), {
      target: { value: "Se adjunta resultado de laboratorio." },
    });
    fireEvent.click(screen.getByRole("button", { name: /Registrar Adenda/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/Adenda registrada/i);
    });
  }, 15000);
});
