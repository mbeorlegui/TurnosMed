import type {
  AdminTelemetryResetResponse,
  AdminTelemetryResponse,
  AgendaExcepcionResponse,
  AgendaResponse,
  AlergiaResponse,
  AntecedenteResponse,
  AuditEntryAdminResponse,
  AuthFlowResponse,
  BackupExecutionResponse,
  BackupHistoryItemResponse,
  CalendarMonthSummaryResponse,
  CancelDayResponse,
  CategoriaAntecedente,
  CategoriaDocumento,
  DocumentoAdjuntoResponse,
  EspecialidadResponse,
  EstadoTurno,
  EvolucionResponse,
  HCECompletaResponse,
  HandoffTicketResponse,
  HealthResponse,
  MedicacionResponse,
  Mode1RestoreResponse,
  Mode2ApplyResponse,
  Mode2PreviewResponse,
  PacienteResponse,
  ParametrosResponse,
  ProfesionalPublicResponse,
  PublicCalendarMonthSummaryResponse,
  PublicCancelResponse,
  RecoveryKeyInitResponse,
  RecoveryKeyStatusResponse,
  RolUsuario,
  ScheduledBackupRunResponse,
  SessionStatusResponse,
  SeveridadAlergia,
  SignedDownloadUrlResponse,
  SlotDisponibleResponse,
  TipoAlergia,
  TurnoResponse,
  UserPublic,
  WaitingRoomResponse,
  WhatsAppOrchestratorResponse,
} from "../types/api";

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  payload: unknown;

  constructor(status: number, message: string, payload?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

function localizeValidationMessage(raw: string): string {
  const cleaned = raw.replace(/^Value error,\s*/i, "").trim();
  const maxChars = cleaned.match(/^String should have at most (\d+) characters?$/i);
  if (maxChars) return `El texto no puede superar los ${maxChars[1]} caracteres.`;
  const minChars = cleaned.match(/^String should have at least (\d+) characters?$/i);
  if (minChars) return `El texto debe tener al menos ${minChars[1]} caracteres.`;
  if (/^Field required$/i.test(cleaned)) return "Completá todos los campos obligatorios.";
  if (/^Input should be a valid date/i.test(cleaned)) return "La fecha ingresada no es válida.";
  if (/^Input should be a valid datetime/i.test(cleaned)) return "La fecha y hora ingresadas no son válidas.";
  if (/^Input should be a valid integer/i.test(cleaned)) return "Ingresá un número entero válido.";
  const geMatch = cleaned.match(/^Input should be greater than or equal to (.+)$/i);
  if (geMatch) return `El valor debe ser mayor o igual a ${geMatch[1]}.`;
  const leMatch = cleaned.match(/^Input should be less than or equal to (.+)$/i);
  if (leMatch) return `El valor debe ser menor o igual a ${leMatch[1]}.`;
  return cleaned;
}

function extractFriendlyError(status: number, payload: unknown): string {
  if (payload && typeof payload === "object") {
    const rec = payload as Record<string, unknown>;
    if (typeof rec.detail === "string" && rec.detail.trim()) {
      return rec.detail;
    }
    if (Array.isArray(rec.detail) && rec.detail.length > 0) {
      const first = rec.detail[0] as Record<string, unknown>;
      if (typeof first?.msg === "string") {
        return localizeValidationMessage(first.msg);
      }
    }
    if (rec.detail && typeof rec.detail === "object") {
      const nested = rec.detail as Record<string, unknown>;
      if (typeof nested.message === "string") return nested.message;
      if (typeof nested.detail === "string") return nested.detail;
    }
  }
  if (status === 401) return "Tu sesión venció o las credenciales no son válidas. Volvé a iniciar sesión.";
  if (status === 403) return "No tenés permisos para realizar esta acción con tu rol actual.";
  if (status === 404) return "No se encontró el recurso solicitado.";
  if (status === 409) return "Conflicto de estado o horario ocupado. Verificá los datos e intentá nuevamente.";
  if (status === 429) return "Se alcanzó el límite temporal de solicitudes. Esperá unos segundos y reintentá.";
  if (status >= 500) return "El servidor presentó un inconveniente momentáneo. Reintentá en unos segundos.";
  return `No se pudo completar la operación (HTTP ${status}).`;
}

let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(fn: (() => void) | null): void {
  unauthorizedHandler = fn;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  token?: string | null;
  body?: unknown;
  formData?: FormData;
  signal?: AbortSignal;
  suppressUnauthorizedCallback?: boolean;
}

async function apiRequest<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (opts.token) {
    headers.Authorization = `Bearer ${opts.token}`;
  }

  let fetchBody: BodyInit | undefined;
  if (opts.formData) {
    fetchBody = opts.formData;
  } else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    fetchBody = JSON.stringify(opts.body);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: opts.method ?? "GET",
      headers,
      body: fetchBody,
      signal: opts.signal,
    });
  } catch {
    throw new ApiError(
      0,
      "No se pudo conectar con el servidor de TurnosMed. Verificá tu conexión o el estado del backend."
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const payload = isJson ? await response.json().catch(() => null) : await response.text().catch(() => null);

  if (!response.ok) {
    if (response.status === 401 && !opts.suppressUnauthorizedCallback && unauthorizedHandler) {
      unauthorizedHandler();
    }
    throw new ApiError(response.status, extractFriendlyError(response.status, payload), payload);
  }

  return payload as T;
}

// --- Health ---

export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/api/health", { signal });
}

// --- Auth & Session ---

export function apiLogin(email: string, password: string): Promise<AuthFlowResponse> {
  return apiRequest<AuthFlowResponse>("/api/v1/auth/login", {
    method: "POST",
    body: { email, password },
    suppressUnauthorizedCallback: true,
  });
}

export function apiVerify2FA(challengeToken: string, code: string): Promise<AuthFlowResponse> {
  return apiRequest<AuthFlowResponse>("/api/v1/auth/2fa/verify", {
    method: "POST",
    body: { challenge_token: challengeToken, code },
    suppressUnauthorizedCallback: true,
  });
}

export function apiChangePassword(payload: {
  current_password: string;
  new_password: string;
  password_change_token?: string | null;
  token?: string | null;
}): Promise<AuthFlowResponse> {
  return apiRequest<AuthFlowResponse>("/api/v1/auth/change-password", {
    method: "POST",
    token: payload.token,
    body: {
      current_password: payload.current_password,
      new_password: payload.new_password,
      password_change_token: payload.password_change_token ?? null,
    },
    suppressUnauthorizedCallback: true,
  });
}

export function apiAuthMe(token: string): Promise<UserPublic> {
  return apiRequest<UserPublic>("/api/v1/auth/me", { token });
}

export function apiSessionStatus(token: string): Promise<SessionStatusResponse> {
  return apiRequest<SessionStatusResponse>("/api/v1/auth/session-status", {
    token,
    suppressUnauthorizedCallback: true,
  });
}

export function apiLogout(token: string): Promise<{ detail: string }> {
  return apiRequest<{ detail: string }>("/api/v1/auth/logout", {
    method: "POST",
    token,
    suppressUnauthorizedCallback: true,
  });
}

// --- Admin Technical Console (Exclusive ADMIN) ---

export function apiAdminListUsers(token: string): Promise<UserPublic[]> {
  return apiRequest<UserPublic[]>("/api/v1/admin/users", { token });
}

export function apiAdminCreateUser(
  token: string,
  body: {
    email: string;
    nombre_completo: string;
    password: string;
    rol: RolUsuario;
    numero_matricula: string | null;
    permiso_hce_especial: boolean;
  }
): Promise<UserPublic> {
  return apiRequest<UserPublic>("/api/v1/admin/users", { method: "POST", token, body });
}

export function apiAdminUpdateUser(
  token: string,
  userId: string,
  body: {
    nombre_completo?: string;
    numero_matricula?: string | null;
    permiso_hce_especial?: boolean;
    activo?: boolean;
  }
): Promise<UserPublic> {
  return apiRequest<UserPublic>(`/api/v1/admin/users/${userId}`, { method: "PATCH", token, body });
}

export function apiAdminGetParameters(token: string): Promise<ParametrosResponse> {
  return apiRequest<ParametrosResponse>("/api/v1/admin/parameters", { token });
}

export function apiAdminUpdateParameters(
  token: string,
  body: Partial<Omit<ParametrosResponse, "updated_at">>
): Promise<ParametrosResponse> {
  return apiRequest<ParametrosResponse>("/api/v1/admin/parameters", { method: "PUT", token, body });
}

export function apiAdminListSpecialties(token: string): Promise<EspecialidadResponse[]> {
  return apiRequest<EspecialidadResponse[]>("/api/v1/admin/specialties", { token });
}

export function apiAdminCreateSpecialty(
  token: string,
  body: { nombre: string; descripcion?: string | null }
): Promise<EspecialidadResponse> {
  return apiRequest<EspecialidadResponse>("/api/v1/admin/specialties", { method: "POST", token, body });
}

export function apiAdminListSchedules(token: string): Promise<AgendaResponse[]> {
  return apiRequest<AgendaResponse[]>("/api/v1/admin/schedules", { token });
}

export function apiAdminCreateSchedule(
  token: string,
  body: {
    id_profesional: string;
    id_especialidad: string;
    dia_semana: number;
    hora_inicio: string;
    hora_fin: string;
    duracion_minutos: number;
  }
): Promise<AgendaResponse> {
  return apiRequest<AgendaResponse>("/api/v1/admin/schedules", { method: "POST", token, body });
}

export function apiAdminDeleteSchedule(token: string, agendaId: string): Promise<void> {
  return apiRequest<void>(`/api/v1/admin/schedules/${agendaId}`, { method: "DELETE", token });
}

export function apiAdminAuditLog(token: string, accion?: string, limit = 100): Promise<AuditEntryAdminResponse[]> {
  const qs = new URLSearchParams({ limit: String(limit) });
  if (accion) qs.set("accion", accion);
  return apiRequest<AuditEntryAdminResponse[]>(`/api/v1/admin/audit?${qs.toString()}`, { token });
}

export function apiAdminTelemetry(token: string, limit = 40): Promise<AdminTelemetryResponse> {
  return apiRequest<AdminTelemetryResponse>(`/api/v1/admin/telemetry?limit=${limit}`, { token });
}

export function apiAdminResetTelemetry(token: string): Promise<AdminTelemetryResetResponse> {
  return apiRequest<AdminTelemetryResetResponse>("/api/v1/admin/telemetry/reset", {
    method: "POST",
    token,
  });
}

// --- Backups (.tmbak) & Dual Restore (Exclusive ADMIN) ---

export function apiBackupRecoveryStatus(token: string): Promise<RecoveryKeyStatusResponse> {
  return apiRequest<RecoveryKeyStatusResponse>("/api/v1/admin/backups/recovery-key/status", { token });
}

export function apiBackupInitRecoveryKey(
  token: string,
  forceRotate = false
): Promise<RecoveryKeyInitResponse> {
  return apiRequest<RecoveryKeyInitResponse>("/api/v1/admin/backups/recovery-key/initialize", {
    method: "POST",
    token,
    body: { force_rotate: forceRotate },
  });
}

export function apiBackupSetSchedulePassword(
  token: string,
  backupPassword: string
): Promise<RecoveryKeyStatusResponse> {
  return apiRequest<RecoveryKeyStatusResponse>("/api/v1/admin/backups/schedule-password", {
    method: "PUT",
    token,
    body: { backup_password: backupPassword },
  });
}

export function apiBackupList(token: string): Promise<BackupHistoryItemResponse[]> {
  return apiRequest<BackupHistoryItemResponse[]>("/api/v1/admin/backups", { token });
}

export function apiBackupRunManual(
  token: string,
  backupPassword: string
): Promise<BackupExecutionResponse> {
  return apiRequest<BackupExecutionResponse>("/api/v1/admin/backups/manual", {
    method: "POST",
    token,
    body: { backup_password: backupPassword },
  });
}

export function apiBackupRunScheduled(token: string, force = true): Promise<ScheduledBackupRunResponse> {
  return apiRequest<ScheduledBackupRunResponse>(`/api/v1/admin/backups/scheduled/run?force=${force}`, {
    method: "POST",
    token,
  });
}

export async function apiBackupDownload(token: string, backupId: string): Promise<{ blob: Blob; filename: string }> {
  const response = await fetch(`${API_BASE_URL}/api/v1/admin/backups/${backupId}/download`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new ApiError(response.status, extractFriendlyError(response.status, payload), payload);
  }
  const cd = response.headers.get("content-disposition") || "";
  const match = cd.match(/filename="?([^"]+)"?/i);
  const filename = match ? match[1] : `turnosmed_${backupId}.tmbak`;
  return { blob: await response.blob(), filename };
}

export function apiBackupRestoreMode1(
  token: string,
  params: { backupPassword: string; recoveryKey?: string; backupId?: string; file?: File | null }
): Promise<Mode1RestoreResponse> {
  const form = new FormData();
  form.append("backup_password", params.backupPassword);
  if (params.recoveryKey?.trim()) form.append("recovery_key", params.recoveryKey.trim());
  if (params.backupId) form.append("backup_id", params.backupId);
  if (params.file) form.append("file", params.file);
  return apiRequest<Mode1RestoreResponse>("/api/v1/admin/backups/restore/mode1", {
    method: "POST",
    token,
    formData: form,
  });
}

export function apiBackupRestoreMode2Preview(
  token: string,
  params: { backupPassword: string; recoveryKey?: string; backupId?: string; file?: File | null }
): Promise<Mode2PreviewResponse> {
  const form = new FormData();
  form.append("backup_password", params.backupPassword);
  if (params.recoveryKey?.trim()) form.append("recovery_key", params.recoveryKey.trim());
  if (params.backupId) form.append("backup_id", params.backupId);
  if (params.file) form.append("file", params.file);
  return apiRequest<Mode2PreviewResponse>("/api/v1/admin/backups/restore/mode2/preview", {
    method: "POST",
    token,
    formData: form,
  });
}

export function apiBackupRestoreMode2Apply(
  token: string,
  params: { backupPassword: string; recoveryKey?: string; backupId?: string; file?: File | null }
): Promise<Mode2ApplyResponse> {
  const form = new FormData();
  form.append("backup_password", params.backupPassword);
  if (params.recoveryKey?.trim()) form.append("recovery_key", params.recoveryKey.trim());
  if (params.backupId) form.append("backup_id", params.backupId);
  if (params.file) form.append("file", params.file);
  return apiRequest<Mode2ApplyResponse>("/api/v1/admin/backups/restore/mode2/apply", {
    method: "POST",
    token,
    formData: form,
  });
}

// --- Public Booking Portal & WhatsApp Simulator ---

export function apiPublicSpecialties(): Promise<EspecialidadResponse[]> {
  return apiRequest<EspecialidadResponse[]>("/api/v1/public/specialties");
}

export function apiPublicProfessionals(specialtyId?: string): Promise<ProfesionalPublicResponse[]> {
  const qs = specialtyId ? `?id_especialidad=${encodeURIComponent(specialtyId)}` : "";
  return apiRequest<ProfesionalPublicResponse[]>(`/api/v1/public/professionals${qs}`);
}

export function apiPublicAvailability(params: {
  fecha_desde: string;
  fecha_hasta?: string;
  id_profesional?: string;
  id_especialidad?: string;
  max_slots?: number;
}): Promise<SlotDisponibleResponse[]> {
  const qs = new URLSearchParams({ fecha_desde: params.fecha_desde });
  if (params.fecha_hasta) qs.set("fecha_hasta", params.fecha_hasta);
  if (params.id_profesional) qs.set("id_profesional", params.id_profesional);
  if (params.id_especialidad) qs.set("id_especialidad", params.id_especialidad);
  if (params.max_slots) qs.set("max_slots", String(params.max_slots));
  return apiRequest<SlotDisponibleResponse[]>(`/api/v1/public/availability?${qs.toString()}`);
}

export async function apiPublicAvailabilityCalendar(params: {
  year: number;
  month: number;
  id_profesional?: string;
  id_especialidad?: string;
}): Promise<PublicCalendarMonthSummaryResponse> {
  const qs = new URLSearchParams({
    year: String(params.year),
    month: String(params.month),
  });
  if (params.id_profesional) qs.set("id_profesional", params.id_profesional);
  if (params.id_especialidad) qs.set("id_especialidad", params.id_especialidad);
  const res = await apiRequest<PublicCalendarMonthSummaryResponse | unknown>(
    `/api/v1/public/availability/calendar?${qs.toString()}`
  );
  if (res && typeof res === "object" && "days" in res && Array.isArray((res as PublicCalendarMonthSummaryResponse).days)) {
    return res as PublicCalendarMonthSummaryResponse;
  }
  return { year: params.year, month: params.month, days: [] };
}

export async function apiSchedulingCalendarSummary(
  token: string,
  params: {
    year: number;
    month: number;
    id_profesional?: string;
    id_especialidad?: string;
  }
): Promise<CalendarMonthSummaryResponse> {
  const qs = new URLSearchParams({
    year: String(params.year),
    month: String(params.month),
  });
  if (params.id_profesional) qs.set("id_profesional", params.id_profesional);
  if (params.id_especialidad) qs.set("id_especialidad", params.id_especialidad);
  const res = await apiRequest<CalendarMonthSummaryResponse | unknown>(
    `/api/v1/scheduling/calendar-summary?${qs.toString()}`,
    { token }
  );
  if (res && typeof res === "object" && "days" in res && Array.isArray((res as CalendarMonthSummaryResponse).days)) {
    return res as CalendarMonthSummaryResponse;
  }
  return { year: params.year, month: params.month, days: [] };
}

export function apiMedicoListMySchedules(token: string): Promise<AgendaResponse[]> {
  return apiRequest<AgendaResponse[]>("/api/v1/scheduling/my-schedules", { token });
}

export function apiMedicoApplyGeneralSchedule(
  token: string,
  body: {
    id_especialidad: string;
    dias_semana: number[];
    hora_inicio: string;
    hora_fin: string;
    duracion_minutos: number;
    reemplazar_existentes: boolean;
  }
): Promise<AgendaResponse[]> {
  return apiRequest<AgendaResponse[]>("/api/v1/scheduling/my-schedules/general", {
    method: "PUT",
    token,
    body,
  });
}

export function apiMedicoDeleteMySchedule(token: string, agendaId: string): Promise<void> {
  return apiRequest<void>(`/api/v1/scheduling/my-schedules/${agendaId}`, {
    method: "DELETE",
    token,
  });
}

export function apiMedicoListMyOverrides(
  token: string,
  params?: { fecha_desde?: string; fecha_hasta?: string }
): Promise<AgendaExcepcionResponse[]> {
  const qs = new URLSearchParams();
  if (params?.fecha_desde) qs.set("fecha_desde", params.fecha_desde);
  if (params?.fecha_hasta) qs.set("fecha_hasta", params.fecha_hasta);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<AgendaExcepcionResponse[]>(`/api/v1/scheduling/my-schedule-overrides${suffix}`, {
    token,
  });
}

export function apiMedicoUpsertMyOverrides(
  token: string,
  body: {
    fecha_inicio: string;
    fecha_fin?: string | null;
    solo_dias_laborables?: boolean;
    no_atiende: boolean;
    id_especialidad?: string | null;
    hora_inicio?: string | null;
    hora_fin?: string | null;
    duracion_minutos: number;
    motivo?: string | null;
  }
): Promise<AgendaExcepcionResponse[]> {
  return apiRequest<AgendaExcepcionResponse[]>("/api/v1/scheduling/my-schedule-overrides", {
    method: "POST",
    token,
    body,
  });
}

export function apiMedicoDeleteMyOverride(token: string, overrideId: string): Promise<void> {
  return apiRequest<void>(`/api/v1/scheduling/my-schedule-overrides/${overrideId}`, {
    method: "DELETE",
    token,
  });
}

export function apiPublicCreateHold(body: {
  dni: string;
  nombre_completo: string;
  telefono_whatsapp: string;
  email?: string | null;
  obra_social_prepaga?: string | null;
  nro_afiliado?: string | null;
  id_profesional: string;
  id_especialidad?: string | null;
  fecha_hora_inicio: string;
  canal_origen?: "WEB" | "WHATSAPP";
}): Promise<TurnoResponse> {
  return apiRequest<TurnoResponse>("/api/v1/public/appointments/hold", { method: "POST", body });
}

export function apiPublicConfirmHold(
  turnoId: string,
  dni: string,
  observaciones?: string
): Promise<TurnoResponse> {
  return apiRequest<TurnoResponse>(`/api/v1/public/appointments/${turnoId}/confirm-hold`, {
    method: "POST",
    body: { dni, observaciones: observaciones || null },
  });
}

export function apiPublicCancelAppointment(
  turnoId: string,
  dni: string,
  motivo?: string
): Promise<PublicCancelResponse> {
  return apiRequest<PublicCancelResponse>(`/api/v1/public/appointments/${turnoId}/cancel`, {
    method: "POST",
    body: { dni, motivo: motivo || null },
  });
}

export function apiPublicUploadAttachment(
  turnoId: string,
  params: { file: File; dni: string; categoria?: CategoriaDocumento }
): Promise<DocumentoAdjuntoResponse> {
  const form = new FormData();
  form.append("file", params.file);
  form.append("dni", params.dni);
  form.append("categoria", params.categoria ?? "ADMINISTRATIVO");
  form.append("canal", "WEB");
  return apiRequest<DocumentoAdjuntoResponse>(`/api/v1/public/appointments/${turnoId}/attachments`, {
    method: "POST",
    formData: form,
  });
}

export function apiWhatsAppSendMessage(body: {
  telefono_whatsapp: string;
  mensaje: string;
  reset_session?: boolean;
}): Promise<WhatsAppOrchestratorResponse> {
  return apiRequest<WhatsAppOrchestratorResponse>("/api/v1/whatsapp/simulator/message", {
    method: "POST",
    body,
  });
}

export function apiWhatsAppGetSession(telefono: string): Promise<HandoffTicketResponse | null> {
  return apiRequest<HandoffTicketResponse | null>(
    `/api/v1/whatsapp/simulator/session?telefono_whatsapp=${encodeURIComponent(telefono)}`
  );
}

// --- Operational Scheduling, Patients, Waiting Room & Handoff ---

export function apiListPatients(
  token: string,
  params?: { dni?: string; q?: string; limit?: number }
): Promise<PacienteResponse[]> {
  const qs = new URLSearchParams();
  if (params?.dni) qs.set("dni", params.dni);
  if (params?.q) qs.set("q", params.q);
  if (params?.limit) qs.set("limit", String(params.limit));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<PacienteResponse[]>(`/api/v1/patients${suffix}`, { token });
}

export function apiCreatePatient(
  token: string,
  body: {
    dni: string;
    nombre_completo: string;
    telefono_whatsapp: string;
    email?: string | null;
    obra_social_prepaga?: string | null;
    nro_afiliado?: string | null;
  }
): Promise<PacienteResponse> {
  return apiRequest<PacienteResponse>("/api/v1/patients", { method: "POST", token, body });
}

export function apiUpdatePatient(
  token: string,
  patientId: string,
  body: Partial<{
    nombre_completo: string;
    telefono_whatsapp: string;
    email: string | null;
    obra_social_prepaga: string | null;
    nro_afiliado: string | null;
  }>
): Promise<PacienteResponse> {
  return apiRequest<PacienteResponse>(`/api/v1/patients/${patientId}`, { method: "PATCH", token, body });
}

export function apiListAppointments(
  token: string,
  params?: { fecha?: string; id_profesional?: string; estado?: string; id_paciente?: string }
): Promise<TurnoResponse[]> {
  const qs = new URLSearchParams();
  if (params?.fecha) qs.set("fecha", params.fecha);
  if (params?.id_profesional) qs.set("id_profesional", params.id_profesional);
  if (params?.estado) qs.set("estado", params.estado);
  if (params?.id_paciente) qs.set("id_paciente", params.id_paciente);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<TurnoResponse[]>(`/api/v1/appointments${suffix}`, { token });
}

export function apiCreateInternalAppointment(
  token: string,
  body: {
    id_paciente: string;
    id_profesional: string;
    id_especialidad?: string | null;
    fecha_hora_inicio: string;
    duracion_minutos?: number;
    es_sobreturno: boolean;
    estado_inicial?: "RESERVADO" | "CONFIRMADO";
    observaciones?: string | null;
  }
): Promise<TurnoResponse> {
  return apiRequest<TurnoResponse>("/api/v1/appointments", { method: "POST", token, body });
}

export function apiTransitionAppointment(
  token: string,
  turnoId: string,
  nuevoEstado: EstadoTurno,
  observaciones?: string
): Promise<TurnoResponse> {
  return apiRequest<TurnoResponse>(`/api/v1/appointments/${turnoId}/transition`, {
    method: "POST",
    token,
    body: { nuevo_estado: nuevoEstado, observaciones: observaciones || null },
  });
}

export function apiCancelProfessionalDay(
  token: string,
  body: { id_profesional: string; fecha: string; motivo: string }
): Promise<CancelDayResponse> {
  return apiRequest<CancelDayResponse>("/api/v1/scheduling/cancel-day", { method: "POST", token, body });
}

export function apiGetWaitingRoom(
  token: string,
  params?: { fecha?: string; id_profesional?: string }
): Promise<WaitingRoomResponse> {
  const qs = new URLSearchParams();
  if (params?.fecha) qs.set("fecha", params.fecha);
  if (params?.id_profesional) qs.set("id_profesional", params.id_profesional);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<WaitingRoomResponse>(`/api/v1/waiting-room${suffix}`, { token });
}

export function apiWaitingRoomAction(
  token: string,
  turnoId: string,
  action: "check-in" | "call" | "no-show" | "finish"
): Promise<TurnoResponse> {
  return apiRequest<TurnoResponse>(`/api/v1/waiting-room/${turnoId}/${action}`, { method: "POST", token });
}

export function apiListHandoffTickets(token: string, estado?: string): Promise<HandoffTicketResponse[]> {
  const qs = estado ? `?estado_ticket=${encodeURIComponent(estado)}` : "";
  return apiRequest<HandoffTicketResponse[]>(`/api/v1/handoff/tickets${qs}`, { token });
}

export function apiTakeHandoffTicket(token: string, sessionId: string): Promise<HandoffTicketResponse> {
  return apiRequest<HandoffTicketResponse>(`/api/v1/handoff/tickets/${sessionId}/take`, {
    method: "POST",
    token,
  });
}

export function apiReplyHandoffTicket(
  token: string,
  sessionId: string,
  mensaje: string
): Promise<HandoffTicketResponse> {
  return apiRequest<HandoffTicketResponse>(`/api/v1/handoff/tickets/${sessionId}/reply`, {
    method: "POST",
    token,
    body: { mensaje },
  });
}

export function apiResolveHandoffTicket(
  token: string,
  sessionId: string,
  notaResolucion?: string
): Promise<HandoffTicketResponse> {
  return apiRequest<HandoffTicketResponse>(`/api/v1/handoff/tickets/${sessionId}/resolve`, {
    method: "POST",
    token,
    body: { nota_resolucion: notaResolucion || null },
  });
}

// --- Clinical HCE & Segregated Attachments ---

export function apiGetPatientHCE(
  token: string,
  patientId: string,
  incluirInactivos = false
): Promise<HCECompletaResponse> {
  return apiRequest<HCECompletaResponse>(
    `/api/v1/clinical/patients/${patientId}/hce?incluir_inactivos=${incluirInactivos}`,
    { token }
  );
}

export function apiCreateAllergy(
  token: string,
  patientId: string,
  body: {
    alergeno: string;
    tipo_alergia: TipoAlergia;
    severidad: SeveridadAlergia;
    reaccion_observada?: string | null;
  }
): Promise<AlergiaResponse> {
  return apiRequest<AlergiaResponse>(`/api/v1/clinical/patients/${patientId}/allergies`, {
    method: "POST",
    token,
    body,
  });
}

export function apiDeactivateAllergy(token: string, alergiaId: string): Promise<AlergiaResponse> {
  return apiRequest<AlergiaResponse>(`/api/v1/clinical/allergies/${alergiaId}/deactivate`, {
    method: "POST",
    token,
  });
}

export function apiCreateAntecedent(
  token: string,
  patientId: string,
  body: {
    categoria: CategoriaAntecedente;
    descripcion: string;
    fecha_aproximada?: string | null;
    observaciones?: string | null;
  }
): Promise<AntecedenteResponse> {
  return apiRequest<AntecedenteResponse>(`/api/v1/clinical/patients/${patientId}/antecedents`, {
    method: "POST",
    token,
    body,
  });
}

export function apiDeactivateAntecedent(token: string, antecedenteId: string): Promise<AntecedenteResponse> {
  return apiRequest<AntecedenteResponse>(`/api/v1/clinical/antecedents/${antecedenteId}/deactivate`, {
    method: "POST",
    token,
  });
}

export function apiCreateMedication(
  token: string,
  patientId: string,
  body: {
    principio_activo_o_nombre: string;
    dosis_frecuencia: string;
    fecha_inicio?: string | null;
  }
): Promise<MedicacionResponse> {
  return apiRequest<MedicacionResponse>(`/api/v1/clinical/patients/${patientId}/medications`, {
    method: "POST",
    token,
    body,
  });
}

export function apiDeactivateMedication(token: string, medicacionId: string): Promise<MedicacionResponse> {
  return apiRequest<MedicacionResponse>(`/api/v1/clinical/medications/${medicacionId}/deactivate`, {
    method: "POST",
    token,
  });
}

export function apiCreateEvolutionDraft(
  token: string,
  patientId: string,
  body: { id_turno?: string | null; motivo_consulta: string; evolucion_texto: string }
): Promise<EvolucionResponse> {
  return apiRequest<EvolucionResponse>(`/api/v1/clinical/patients/${patientId}/evolutions/draft`, {
    method: "POST",
    token,
    body,
  });
}

export function apiUpdateEvolutionDraft(
  token: string,
  entradaId: string,
  body: { motivo_consulta?: string; evolucion_texto?: string }
): Promise<EvolucionResponse> {
  return apiRequest<EvolucionResponse>(`/api/v1/clinical/evolutions/${entradaId}`, {
    method: "PUT",
    token,
    body,
  });
}

export function apiAutosaveTimeoutEvolution(
  token: string,
  patientId: string,
  body: {
    id_entrada?: string | null;
    id_turno?: string | null;
    motivo_consulta: string;
    evolucion_texto: string;
    cerrar_sesion: boolean;
  }
): Promise<{ entrada: EvolucionResponse; sesion_cerrada: boolean; detail: string }> {
  return apiRequest(`/api/v1/clinical/patients/${patientId}/evolutions/autosave-timeout`, {
    method: "POST",
    token,
    body,
    suppressUnauthorizedCallback: true,
  });
}

export function apiCloseEvolutionImmutable(token: string, entradaId: string): Promise<EvolucionResponse> {
  return apiRequest<EvolucionResponse>(`/api/v1/clinical/evolutions/${entradaId}/close`, {
    method: "POST",
    token,
  });
}

export function apiCreateEvolutionAddendum(
  token: string,
  entradaId: string,
  body: { motivo_consulta: string; evolucion_texto: string }
): Promise<EvolucionResponse> {
  return apiRequest<EvolucionResponse>(`/api/v1/clinical/evolutions/${entradaId}/addenda`, {
    method: "POST",
    token,
    body,
  });
}

export function apiListPatientAttachments(
  token: string,
  patientId: string,
  categoria?: CategoriaDocumento
): Promise<DocumentoAdjuntoResponse[]> {
  const qs = categoria ? `?categoria=${categoria}` : "";
  return apiRequest<DocumentoAdjuntoResponse[]>(`/api/v1/clinical/patients/${patientId}/attachments${qs}`, {
    token,
  });
}

export function apiUploadAttachment(
  token: string,
  patientId: string,
  params: { file: File; categoria: CategoriaDocumento; idTurno?: string | null }
): Promise<DocumentoAdjuntoResponse> {
  const form = new FormData();
  form.append("file", params.file);
  form.append("categoria", params.categoria);
  if (params.idTurno) form.append("id_turno", params.idTurno);
  return apiRequest<DocumentoAdjuntoResponse>(`/api/v1/clinical/patients/${patientId}/attachments`, {
    method: "POST",
    token,
    formData: form,
  });
}

export function apiGetAttachmentSignedUrl(
  token: string,
  documentId: string
): Promise<SignedDownloadUrlResponse> {
  return apiRequest<SignedDownloadUrlResponse>(`/api/v1/clinical/attachments/${documentId}/download-url`, {
    token,
  });
}
