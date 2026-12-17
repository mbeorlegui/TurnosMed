import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AppWithRouter } from "../App";
import { todayIsoDate } from "../lib/format";
import { MonthCalendar } from "./MonthCalendar";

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

describe("Interactive Calendar (Option B — Sidebar, Date Popover, Free/Occupied Grid & Public Portal)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("MonthCalendar highlights occupied, free, special, blocked days, enforces minDate in public mode and Hoy button", () => {
    const onSelect = vi.fn();
    const onChangeMonth = vi.fn();

    const { rerender } = render(
      <MonthCalendar
        mode="operational"
        selectedDate="2026-12-10"
        viewYear={2026}
        viewMonth={12}
        onChangeMonth={onChangeMonth}
        onSelectDate={onSelect}
        dayInfoMap={{
          "2026-12-10": { occupied: 2, free: 4, hasSchedule: true, blocked: false },
          "2026-12-12": { occupied: 0, free: 6, hasSchedule: true, blocked: false, special: true },
          "2026-12-14": { occupied: 0, free: 0, hasSchedule: true, blocked: true },
        }}
      />
    );

    const day10 = document.querySelector('button[data-date="2026-12-10"]') as HTMLButtonElement;
    const day12 = document.querySelector('button[data-date="2026-12-12"]') as HTMLButtonElement;
    const day14 = document.querySelector('button[data-date="2026-12-14"]') as HTMLButtonElement;

    expect(day10.dataset.hasOccupied).toBe("true");
    expect(day10.dataset.hasFree).toBe("true");
    expect(day12.dataset.hasOccupied).toBe("false");
    expect(day12.dataset.hasFree).toBe("true");
    expect(day12.dataset.special).toBe("true");
    expect(day12.title).toContain("horario especial");
    expect(day14.dataset.blocked).toBe("true");

    fireEvent.click(day12);
    expect(onSelect).toHaveBeenCalledWith("2026-12-12");

    fireEvent.click(screen.getByRole("button", { name: /Mes siguiente/i }));
    expect(onChangeMonth).toHaveBeenCalledWith(2027, 1);

    fireEvent.click(screen.getByRole("button", { name: /^Hoy$/i }));
    expect(onSelect).toHaveBeenCalledWith(todayIsoDate());

    // Public mode disables dates earlier than minDate
    rerender(
      <MonthCalendar
        mode="public"
        minDate="2026-12-15"
        selectedDate="2026-12-15"
        viewYear={2026}
        viewMonth={12}
        onChangeMonth={onChangeMonth}
        onSelectDate={onSelect}
        dayInfoMap={{ "2026-12-16": { free: 5, hasSchedule: true } }}
      />
    );
    const pastDay = document.querySelector('button[data-date="2026-12-10"]') as HTMLButtonElement;
    const futureDay = document.querySelector('button[data-date="2026-12-16"]') as HTMLButtonElement;
    expect(pastDay).toBeDisabled();
    expect(futureDay).not.toBeDisabled();
    expect(futureDay.dataset.hasFree).toBe("true");
  });

  it("renders sidebar mini-calendar, colored Fecha popover and unified free+occupied slots for MEDICO", async () => {
    const today = todayIsoDate();
    const [y, m] = today.split("-").map(Number);

    window.sessionStorage.setItem("turnosmed-access-token", "tok-medico");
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
        });
      }
      if (url.includes("/api/v1/scheduling/calendar-summary")) {
        return mockJson({
          year: y,
          month: m,
          days: [
            {
              fecha: today,
              turnos_ocupados: 1,
              turnos_totales: 1,
              slots_libres: 1,
              tiene_agenda: true,
              bloqueado: false,
            },
          ],
        });
      }
      if (url.includes("/api/v1/public/professionals")) {
        return mockJson([
          {
            id_usuario: MEDICO_USER.id_usuario,
            nombre_completo: MEDICO_USER.nombre_completo,
            numero_matricula: "MN-114520",
            especialidades: [{ id_especialidad: "esp-1", nombre: "Cardiología", descripcion: null, activa: true }],
          },
        ]);
      }
      if (url.includes("/api/v1/patients")) {
        return mockJson([
          {
            id_paciente: "pat-1",
            dni: "34519870",
            nombre_completo: "Laura Sosa",
            telefono_whatsapp: "+5491155001105",
            email: null,
            obra_social_prepaga: "Medifé",
            nro_afiliado: "123",
            fecha_alta: "2026-12-01T10:00:00Z",
            updated_at: "2026-12-01T10:00:00Z",
          },
        ]);
      }
      if (url.includes("/api/v1/appointments")) {
        return mockJson([
          {
            id_turno: "t-occ-1",
            id_paciente: "pat-1",
            paciente_dni: "34519870",
            paciente_nombre: "Laura Sosa",
            id_profesional: MEDICO_USER.id_usuario,
            profesional_nombre: MEDICO_USER.nombre_completo,
            id_especialidad: "esp-1",
            especialidad_nombre: "Cardiología",
            fecha_hora_inicio: `${today}T10:00:00-03:00`,
            duracion_minutos: 30,
            es_sobreturno: false,
            canal_origen: "RECEPCION",
            estado: "RESERVADO",
            hora_llegada_sala: null,
            bloqueo_expira_en: null,
            observaciones: null,
            created_at: `${today}T08:00:00Z`,
            updated_at: `${today}T08:00:00Z`,
          },
        ]);
      }
      if (url.includes("/api/v1/public/availability")) {
        return mockJson([
          {
            id_profesional: MEDICO_USER.id_usuario,
            profesional_nombre: MEDICO_USER.nombre_completo,
            id_especialidad: "esp-1",
            especialidad: "Cardiología",
            fecha_hora_inicio: `${today}T10:30:00-03:00`,
            duracion_minutos: 30,
          },
        ]);
      }
      if (url.includes("/api/v1/waiting-room")) {
        return mockJson({ fecha: today, en_sala_de_espera: [], en_atencion: [] });
      }
      return mockJson({});
    });

    render(<AppWithRouter initialEntries={["/medico/agenda"]} />);

    await waitFor(
      () => {
        expect(screen.getByTestId("sidebar-mini-calendar")).toBeInTheDocument();
        expect(screen.getAllByText("Laura Sosa").length).toBeGreaterThanOrEqual(1);
        expect(screen.getAllByText(/Horario disponible/i).length).toBeGreaterThanOrEqual(1);
      },
      { timeout: 5000 }
    );

    // Filter to only Free slots -> hides Laura Sosa, keeps Horario disponible
    fireEvent.click(screen.getByRole("button", { name: /^Libres$/i }));
    expect(screen.queryByText("Laura Sosa")).not.toBeInTheDocument();
    expect(screen.getAllByText(/Horario disponible/i).length).toBeGreaterThanOrEqual(1);

    // Filter to only Occupied slots -> shows Laura Sosa, hides Horario disponible
    fireEvent.click(screen.getByRole("button", { name: /^Ocupados$/i }));
    expect(screen.getAllByText("Laura Sosa").length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText(/Horario disponible/i)).not.toBeInTheDocument();

    // Restore Todos -> both visible again
    fireEvent.click(screen.getByRole("button", { name: /^Todos$/i }));
    expect(screen.getAllByText(/Horario disponible/i).length).toBeGreaterThanOrEqual(1);

    // Click "+ Asignar" on the free slot -> opens Turno form pre-filled with 10:30
    fireEvent.click(screen.getAllByRole("button", { name: /\+ Asignar/i })[0]);
    expect(screen.getByText(/Asignar Turno Programado/i)).toBeInTheDocument();
    const timeInput = document.querySelector('input[type="time"]') as HTMLInputElement;
    expect(timeInput.value).toBe("10:30");

    // Open Fecha popover and verify colored calendar dialog appears
    const dateBtn = document.getElementById("agenda-date") as HTMLButtonElement;
    fireEvent.click(dateBtn);
    const popover = screen.getByTestId("agenda-date-popover");
    expect(popover).toBeInTheDocument();
    const todayCell = within(popover).getByRole("button", { name: new RegExp("1 turno\\(s\\) ocupado\\(s\\)", "i") });
    expect(todayCell.dataset.hasOccupied).toBe("true");
  });

  it("renders colored monthly calendar in PublicBookingPage Step 3 and selects a free day", async () => {
    const today = todayIsoDate();
    const [y, m] = today.split("-").map(Number);

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/v1/public/specialties")) {
        return mockJson([{ id_especialidad: "esp-1", nombre: "Cardiología", descripcion: null, activa: true }]);
      }
      if (url.includes("/api/v1/public/professionals")) {
        return mockJson([
          {
            id_usuario: MEDICO_USER.id_usuario,
            nombre_completo: MEDICO_USER.nombre_completo,
            numero_matricula: "MN-114520",
            especialidades: [{ id_especialidad: "esp-1", nombre: "Cardiología", descripcion: null, activa: true }],
          },
        ]);
      }
      if (url.includes("/api/v1/public/availability/calendar")) {
        return mockJson({
          year: y,
          month: m,
          days: [{ fecha: today, slots_libres: 3, tiene_agenda: true }],
        });
      }
      if (url.includes("/api/v1/public/availability")) {
        return mockJson([
          {
            id_profesional: MEDICO_USER.id_usuario,
            profesional_nombre: MEDICO_USER.nombre_completo,
            id_especialidad: "esp-1",
            especialidad: "Cardiología",
            fecha_hora_inicio: `${today}T11:00:00-03:00`,
            duracion_minutos: 30,
          },
        ]);
      }
      return mockJson([]);
    });

    render(<AppWithRouter initialEntries={["/reservar"]} />);

    await waitFor(() => expect(screen.getByLabelText(/DNI/i)).toBeInTheDocument(), { timeout: 5000 });
    fireEvent.change(screen.getByLabelText(/DNI/i), { target: { value: "30111222" } });
    fireEvent.change(screen.getByLabelText(/Nombre y Apellido/i), { target: { value: "Paciente Prueba" } });
    fireEvent.change(screen.getByLabelText(/Teléfono WhatsApp/i), { target: { value: "+5491155551111" } });
    fireEvent.click(screen.getByRole("button", { name: /Continuar/i }));

    await waitFor(() => expect(screen.getByRole("button", { name: /Ver Horarios Disponibles/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Ver Horarios Disponibles/i }));

    await waitFor(() => {
      expect(screen.getByTestId("public-month-calendar")).toBeInTheDocument();
    });

    const pubCal = screen.getByTestId("public-month-calendar");
    await waitFor(() => {
      const cell = pubCal.querySelector(`button[data-date="${today}"]`) as HTMLButtonElement | null;
      expect(cell?.dataset.hasFree).toBe("true");
    });

    const cell = pubCal.querySelector(`button[data-date="${today}"]`) as HTMLButtonElement;
    fireEvent.click(cell);

    await waitFor(() => {
      expect(
        fetchSpy.mock.calls.some(([u]) =>
          String(u).includes(`/api/v1/public/availability?fecha_desde=${today}&fecha_hasta=${today}`)
        )
      ).toBe(true);
    });

    // Clicking "Ver próximos 14 días" exits single-day mode
    fireEvent.click(screen.getByRole("button", { name: /Ver próximos 14 días/i }));
    expect(screen.queryByText(/Mostrando horarios libres del/i)).not.toBeInTheDocument();
  });

  it("allows MEDICO to configure general schedule and extend per-day schedule override via Mi Horario", async () => {
    const today = todayIsoDate();
    const [y, m] = today.split("-").map(Number);

    window.sessionStorage.setItem("turnosmed-access-token", "tok-medico");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(MEDICO_USER));

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      if (url.endsWith("/api/v1/auth/me")) return mockJson(MEDICO_USER);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
        });
      }
      if (url.includes("/api/v1/scheduling/calendar-summary")) {
        return mockJson({ year: y, month: m, days: [] });
      }
      if (url.includes("/api/v1/public/specialties")) {
        return mockJson([{ id_especialidad: "esp-1", nombre: "Cardiología", descripcion: null, activa: true }]);
      }
      if (url.includes("/api/v1/public/professionals")) {
        return mockJson([
          {
            id_usuario: MEDICO_USER.id_usuario,
            nombre_completo: MEDICO_USER.nombre_completo,
            numero_matricula: "MN-114520",
            especialidades: [{ id_especialidad: "esp-1", nombre: "Cardiología", descripcion: null, activa: true }],
          },
        ]);
      }
      if (url.includes("/api/v1/scheduling/my-schedules/general") && method === "PUT") {
        return mockJson([
          {
            id_agenda: "ag-1",
            id_profesional: MEDICO_USER.id_usuario,
            profesional_nombre: MEDICO_USER.nombre_completo,
            id_especialidad: "esp-1",
            especialidad_nombre: "Cardiología",
            dia_semana: 0,
            hora_inicio: "09:00:00",
            hora_fin: "13:00:00",
            duracion_minutos: 30,
            activa: true,
            updated_at: `${today}T08:00:00Z`,
          },
        ]);
      }
      if (url.includes("/api/v1/scheduling/my-schedules") && method === "GET") {
        return mockJson([
          {
            id_agenda: "ag-existing",
            id_profesional: MEDICO_USER.id_usuario,
            profesional_nombre: MEDICO_USER.nombre_completo,
            id_especialidad: "esp-1",
            especialidad_nombre: "Cardiología",
            dia_semana: 0,
            hora_inicio: "09:00:00",
            hora_fin: "13:00:00",
            duracion_minutos: 30,
            activa: true,
            updated_at: `${today}T08:00:00Z`,
          },
        ]);
      }
      if (url.includes("/api/v1/scheduling/my-schedules/ag-existing") && method === "DELETE") {
        return new Response(null, { status: 204 });
      }
      if (url.includes("/api/v1/scheduling/my-schedule-overrides/ov-existing") && method === "DELETE") {
        return new Response(null, { status: 204 });
      }
      if (url.includes("/api/v1/scheduling/my-schedule-overrides") && method === "POST") {
        return mockJson(
          [
            {
              id_excepcion: "ov-1",
              id_profesional: MEDICO_USER.id_usuario,
              profesional_nombre: MEDICO_USER.nombre_completo,
              id_especialidad: "esp-1",
              especialidad_nombre: "Cardiología",
              fecha: today,
              no_atiende: false,
              hora_inicio: "14:00:00",
              hora_fin: "18:00:00",
              duracion_minutos: 30,
              motivo: "Consultorio tarde",
              updated_at: `${today}T08:00:00Z`,
            },
          ],
          201
        );
      }
      if (url.includes("/api/v1/scheduling/my-schedule-overrides") && method === "GET") {
        return mockJson([
          {
            id_excepcion: "ov-existing",
            id_profesional: MEDICO_USER.id_usuario,
            profesional_nombre: MEDICO_USER.nombre_completo,
            id_especialidad: "esp-1",
            especialidad_nombre: "Cardiología",
            fecha: today,
            no_atiende: false,
            hora_inicio: "15:00:00",
            hora_fin: "18:00:00",
            duracion_minutos: 30,
            motivo: "Especial previo",
            updated_at: `${today}T08:00:00Z`,
          },
        ]);
      }
      if (url.includes("/api/v1/patients")) return mockJson([]);
      if (url.includes("/api/v1/appointments")) return mockJson([]);
      if (url.includes("/api/v1/public/availability")) return mockJson([]);
      if (url.includes("/api/v1/waiting-room")) {
        return mockJson({ fecha: today, en_sala_de_espera: [], en_atencion: [] });
      }
      return mockJson({});
    });

    render(<AppWithRouter initialEntries={["/medico/agenda"]} />);

    await waitFor(() => expect(screen.getByRole("button", { name: /Mi Horario/i })).toBeInTheDocument(), {
      timeout: 5000,
    });
    fireEvent.click(screen.getByRole("button", { name: /Mi Horario/i }));

    await waitFor(() => expect(screen.getByTestId("doctor-schedule-panel")).toBeInTheDocument(), {
      timeout: 5000,
    });

    // Delete existing weekly schedule window
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /Eliminar franja de Lunes/i })).toBeInTheDocument()
    );
    fireEvent.click(screen.getByRole("button", { name: /Eliminar franja de Lunes/i }));
    await waitFor(() => {
      expect(
        fetchSpy.mock.calls.some(
          ([u, init]) => String(u).includes("/api/v1/scheduling/my-schedules/ag-existing") && init?.method === "DELETE"
        )
      ).toBe(true);
    });

    // Save General Weekly Schedule
    fireEvent.click(screen.getByRole("button", { name: /Guardar horario general/i }));
    await waitFor(() => {
      expect(
        fetchSpy.mock.calls.some(
          ([u, init]) => String(u).includes("/api/v1/scheduling/my-schedules/general") && init?.method === "PUT"
        )
      ).toBe(true);
    });

    // Switch to Per-Day Override tab, delete existing override, test no_atiende toggle + extend, and save
    fireEvent.click(screen.getByRole("button", { name: /Horario Especial por Día/i }));
    fireEvent.click(screen.getByRole("button", { name: new RegExp(`Quitar horario especial del ${today}`, "i") }));
    await waitFor(() => {
      expect(
        fetchSpy.mock.calls.some(
          ([u, init]) =>
            String(u).includes("/api/v1/scheduling/my-schedule-overrides/ov-existing") && init?.method === "DELETE"
        )
      ).toBe(true);
    });

    // Toggle "No atiende en esta fecha" hides time inputs
    fireEvent.click(screen.getByLabelText(/No atiende en esta fecha/i));
    expect(screen.queryByLabelText(/^Desde \*/i)).not.toBeInTheDocument();
    fireEvent.click(screen.getByLabelText(/Horario especial para esta fecha/i));

    fireEvent.click(screen.getByLabelText(/Extender esta modificación a días siguientes/i));
    expect(screen.getByLabelText(/Hasta fecha/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Guardar horario especial/i }));

    await waitFor(() => {
      expect(
        fetchSpy.mock.calls.some(
          ([u, init]) => String(u).includes("/api/v1/scheduling/my-schedule-overrides") && init?.method === "POST"
        )
      ).toBe(true);
    });
  });

  it("shows all doctors and quick doctor selection pills for RECEPCIONISTA", async () => {
    const today = todayIsoDate();
    const [y, m] = today.split("-").map(Number);
    const recepUser = {
      ...MEDICO_USER,
      id_usuario: "10000000-0000-0000-0000-000000000004",
      email: "recepcion@turnosmed.local",
      nombre_completo: "Ana Gómez",
      rol: "RECEPCIONISTA" as const,
      numero_matricula: null,
    };

    window.sessionStorage.setItem("turnosmed-access-token", "tok-recep");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(recepUser));

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(recepUser);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
        });
      }
      if (url.includes("/api/v1/handoff/tickets")) return mockJson([]);
      if (url.includes("/api/v1/scheduling/calendar-summary")) {
        return mockJson({ year: y, month: m, days: [] });
      }
      if (url.includes("/api/v1/public/professionals")) {
        return mockJson([
          {
            id_usuario: "doc-gomez",
            nombre_completo: "Dr. Martín Gómez",
            numero_matricula: "MN-114520",
            especialidades: [{ id_especialidad: "esp-1", nombre: "Cardiología", descripcion: null, activa: true }],
          },
          {
            id_usuario: "doc-paz",
            nombre_completo: "Dra. Valeria Paz",
            numero_matricula: "MP-44901",
            especialidades: [{ id_especialidad: "esp-2", nombre: "Clínica Médica", descripcion: null, activa: true }],
          },
        ]);
      }
      if (url.includes("/api/v1/public/availability")) {
        return mockJson([
          {
            id_profesional: "doc-gomez",
            profesional_nombre: "Dr. Martín Gómez",
            id_especialidad: "esp-1",
            especialidad: "Cardiología",
            fecha_hora_inicio: `${today}T09:00:00-03:00`,
            duracion_minutos: 30,
          },
          {
            id_profesional: "doc-paz",
            profesional_nombre: "Dra. Valeria Paz",
            id_especialidad: "esp-2",
            especialidad: "Clínica Médica",
            fecha_hora_inicio: `${today}T10:00:00-03:00`,
            duracion_minutos: 20,
          },
        ]);
      }
      if (url.includes("/api/v1/patients")) return mockJson([]);
      if (url.includes("/api/v1/appointments")) return mockJson([]);
      if (url.includes("/api/v1/waiting-room")) {
        return mockJson({ fecha: today, en_sala_de_espera: [], en_atencion: [] });
      }
      return mockJson({});
    });

    render(<AppWithRouter initialEntries={["/recepcion/agenda"]} />);

    await waitFor(() => expect(screen.getByTestId("reception-doctor-pills")).toBeInTheDocument(), {
      timeout: 5000,
    });

    const pills = screen.getByTestId("reception-doctor-pills");
    expect(within(pills).getByRole("button", { name: /Todos los Médicos/i })).toBeInTheDocument();
    expect(within(pills).getByRole("button", { name: /Dr\. Martín Gómez/i })).toBeInTheDocument();
    expect(within(pills).getByRole("button", { name: /Dra\. Valeria Paz/i })).toBeInTheDocument();

    // Clicking Dr. Martín Gómez filters free slots to only Dr. Gómez (hiding Dra. Paz's 10:00 slot)
    fireEvent.click(within(pills).getByRole("button", { name: /Dr\. Martín Gómez/i }));
    await waitFor(() => {
      expect(screen.getAllByText(/1 libre/i).length).toBeGreaterThanOrEqual(1);
    });
  });

  it("navigates to agenda when clicking sidebar calendar from /medico/pacientes and hides calendar for ADMIN (CA-03)", async () => {
    const today = todayIsoDate();
    const [y, m] = today.split("-").map(Number);

    // 1. MEDICO starts on /medico/pacientes, clicks a day in sidebar mini-calendar -> navigates to /medico/agenda
    window.sessionStorage.setItem("turnosmed-access-token", "tok-medico");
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
        });
      }
      if (url.includes("/api/v1/scheduling/calendar-summary")) {
        return mockJson({ year: y, month: m, days: [] });
      }
      if (url.includes("/api/v1/public/professionals")) return mockJson([]);
      if (url.includes("/api/v1/patients")) return mockJson([]);
      if (url.includes("/api/v1/appointments")) return mockJson([]);
      if (url.includes("/api/v1/public/availability")) return mockJson([]);
      if (url.includes("/api/v1/waiting-room")) {
        return mockJson({ fecha: today, en_sala_de_espera: [], en_atencion: [] });
      }
      return mockJson({});
    });

    const { unmount } = render(<AppWithRouter initialEntries={["/medico/pacientes"]} />);
    await waitFor(() => expect(screen.getByTestId("sidebar-mini-calendar")).toBeInTheDocument(), {
      timeout: 5000,
    });
    const sidebarCal = screen.getByTestId("sidebar-mini-calendar");
    const todayBtn = sidebarCal.querySelector(`button[data-date="${today}"]`) as HTMLButtonElement;
    fireEvent.click(todayBtn);

    await waitFor(
      () => expect(screen.getByRole("heading", { name: /Mi Agenda y Sala de Espera/i })).toBeInTheDocument(),
      { timeout: 5000 }
    );
    unmount();

    // 2. ADMIN must NOT see sidebar-mini-calendar and must NOT call /api/v1/scheduling/calendar-summary (CA-03)
    const adminUser = {
      ...MEDICO_USER,
      id_usuario: "10000000-0000-0000-0000-000000000001",
      email: "admin@turnosmed.local",
      nombre_completo: "Administrador Técnico",
      rol: "ADMIN" as const,
      numero_matricula: null,
    };
    window.sessionStorage.setItem("turnosmed-access-token", "tok-admin");
    window.sessionStorage.setItem("turnosmed-user", JSON.stringify(adminUser));

    const adminFetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return mockJson(adminUser);
      if (url.endsWith("/api/v1/auth/session-status")) {
        return mockJson({
          authenticated: true,
          idle_seconds: 5,
          remaining_seconds: 1795,
          timeout_minutes: 30,
          warning_minutes: 28,
          warning_active: false,
        });
      }
      if (url.includes("/api/v1/admin/users")) return mockJson([]);
      if (url.includes("/api/v1/admin/specialties")) return mockJson([]);
      if (url.includes("/api/v1/admin/schedules")) return mockJson([]);
      return mockJson({});
    });

    render(<AppWithRouter initialEntries={["/admin/usuarios"]} />);
    await waitFor(
      () => expect(screen.getAllByText(/Usuarios y Matrículas/i).length).toBeGreaterThanOrEqual(1),
      { timeout: 5000 }
    );
    expect(screen.queryByTestId("sidebar-mini-calendar")).not.toBeInTheDocument();
    expect(
      adminFetchSpy.mock.calls.some(([u]) => String(u).includes("/api/v1/scheduling/calendar-summary"))
    ).toBe(false);
  }, 15000);
});
