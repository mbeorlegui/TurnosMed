export type RolUsuario = "ADMIN" | "MEDICO" | "RECEPCIONISTA";
export type ModoWhatsApp = "AUTOGESTION" | "HIBRIDO" | "RECEPCION";
export type MotorBot = "REGLAS" | "LLM";
export type ModoSesionWA = "BOT_REGLAS" | "BOT_LLM" | "HANDOFF_RECEPCION";
export type EstadoTicketWA = "ABIERTO" | "EN_ATENCION" | "RESUELTO" | "EXPIRADO";
export type BackupFrecuencia = "DIARIA" | "SEMANAL";
export type CanalOrigen = "RECEPCION" | "WEB" | "WHATSAPP";
export type EstadoTurno =
  | "SOLICITADO"
  | "RESERVADO"
  | "CONFIRMADO"
  | "EN_SALA_DE_ESPERA"
  | "EN_ATENCION"
  | "FINALIZADO"
  | "CANCELADO"
  | "REPROGRAMACION_PENDIENTE"
  | "AUSENTE";

export type TipoAlergia = "MEDICAMENTO" | "ALIMENTO" | "AMBIENTAL" | "OTRO";
export type SeveridadAlergia = "LEVE" | "MODERADA" | "GRAVE_ANAFILAXIA";
export type CategoriaAntecedente = "MEDICO" | "QUIRURGICO" | "FAMILIAR" | "TOXICOLOGICO";
export type EstadoEntradaHCE = "BORRADOR_PENDIENTE" | "CERRADA_INMUTABLE";
export type CategoriaDocumento = "ADMINISTRATIVO" | "CLINICO";
export type CanalAdjunto = "RECEPCION" | "WEB" | "WHATSAPP" | "MEDICO";

export interface HealthDependency {
  status: "ok" | "degraded" | "error";
  detail?: string;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  dependencies: {
    database: HealthDependency;
    storage: HealthDependency;
  };
}

// --- Auth & Security Admin ---

export interface UserPublic {
  id_usuario: string;
  email: string;
  nombre_completo: string;
  rol: RolUsuario;
  numero_matricula: string | null;
  permiso_hce_especial: boolean;
  fecha_ultimo_cambio_pwd: string;
  fecha_ultimo_2fa_exitoso: string | null;
  activo: boolean;
}

export interface AuthFlowResponse {
  status: "AUTHENTICATED" | "2FA_REQUIRED" | "PASSWORD_EXPIRED";
  message: string;
  access_token: string | null;
  token_type: string;
  challenge_token: string | null;
  password_change_token: string | null;
  user: UserPublic | null;
  timeout_inactividad_min: number | null;
  warning_inactividad_min: number | null;
  demo_totp_code: string | null;
  demo_otpauth_uri: string | null;
}

export interface SessionStatusResponse {
  authenticated: boolean;
  idle_seconds: number;
  remaining_seconds: number;
  timeout_minutes: number;
  warning_minutes: number;
  warning_active: boolean;
  ultima_actividad: string;
}

export interface ParametrosResponse {
  horas_limite_cancelacion_bot: number;
  horas_recordatorio_wa: number;
  dias_vencimiento_password: number;
  timeout_inactividad_min: number;
  modo_whatsapp: ModoWhatsApp;
  motor_bot: MotorBot;
  backup_auto_activo: boolean;
  backup_frecuencia: BackupFrecuencia;
  backup_hora_ejecucion: string;
  backup_retencion_dias: number;
  updated_at: string;
}

export interface AuditEntryAdminResponse {
  id_auditoria: string;
  fecha_hora: string;
  id_usuario: string | null;
  rol_usuario: string | null;
  accion: string;
  metadata: Record<string, unknown>;
}

export interface TelemetryLatencySummary {
  avg_ms: number;
  min_ms: number;
  max_ms: number;
  p95_ms: number;
}

export interface TelemetryEndpointStat {
  method: string;
  path: string;
  count: number;
  error_count: number;
  avg_latency_ms: number;
  max_latency_ms: number;
}

export interface TelemetryLlmModelStat {
  calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
}

export interface TelemetryLlmRecentCall {
  timestamp: string;
  provider: string;
  model: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  latency_ms: number;
  status: string;
  guardrail_triggered: boolean;
  fallback_triggered: boolean;
}

export interface TelemetryMetricsSnapshot {
  started_at?: string;
  uptime_seconds?: number;
  http?: {
    total_requests?: number;
    error_requests?: number;
    rate_limited_requests?: number;
    requests_per_minute?: number;
    status_classes?: Record<string, number>;
    status_codes?: Record<string, number>;
    latency?: TelemetryLatencySummary;
    top_endpoints?: TelemetryEndpointStat[];
  };
  llm?: {
    total_calls?: number;
    error_calls?: number;
    guardrail_blocks?: number;
    fallback_triggers?: number;
    prompt_tokens?: number;
    completion_tokens?: number;
    total_tokens?: number;
    avg_tokens_per_call?: number;
    by_provider?: Record<string, number>;
    by_model?: Record<string, TelemetryLlmModelStat>;
    recent_calls?: TelemetryLlmRecentCall[];
    latency?: TelemetryLatencySummary;
  };
}

export interface ServerMetricsSnapshot {
  hostname?: string;
  os?: string;
  architecture?: string;
  python_version?: string;
  pid?: number;
  cpu_count?: number;
  cpu_percent?: number | null;
  process_cpu_seconds?: number;
  load_avg?: { "1m": number; "5m": number; "15m": number } | null;
  active_threads?: number;
  memory?: {
    process_rss_mb?: number | null;
    system_total_mb?: number | null;
    system_available_mb?: number | null;
    system_used_mb?: number | null;
    system_used_percent?: number | null;
  };
  disk?: {
    total_gb?: number | null;
    used_gb?: number | null;
    free_gb?: number | null;
    used_percent?: number | null;
  };
  db_pool?: {
    pool_type?: string;
    size?: number | null;
    checked_in?: number | null;
    checked_out?: number | null;
    overflow?: number | null;
  };
}

export interface DependencyHealthStatus {
  status?: string;
  latency_ms?: number;
  error?: string;
  endpoint?: string;
  bucket?: string;
  [key: string]: unknown;
}

export interface RuntimeMetricsSnapshot {
  service?: string;
  version?: string;
  environment?: string;
  demo_mode?: boolean;
  llm_provider?: string;
  llm_model?: string;
  rate_limit_per_ip_per_min?: number;
  rate_limit_per_user_per_min?: number;
  rate_limit_auth_per_ip_per_min?: number;
}

export interface AdminTelemetryResponse {
  metrics: TelemetryMetricsSnapshot;
  server?: ServerMetricsSnapshot;
  dependencies?: {
    postgresql?: DependencyHealthStatus;
    object_storage?: DependencyHealthStatus;
  };
  runtime?: RuntimeMetricsSnapshot;
  recent_events: Array<Record<string, unknown>>;
  privacy_notice: string;
}

export interface AdminTelemetryResetResponse {
  detail: string;
  reset_at: string;
}

export interface RecoveryKeyStatusResponse {
  initialized: boolean;
  fingerprint: string | null;
  emitted_at: string | null;
  auto_backup_password_configured: boolean;
}

export interface RecoveryKeyInitResponse {
  recovery_key: string;
  fingerprint: string;
  emitted_at: string;
  warning: string;
}

export interface BackupHistoryItemResponse {
  id_backup: string;
  fecha_hora: string;
  tipo: "AUTOMATICO" | "MANUAL";
  ruta_boveda: string;
  hash_hmac: string;
  tamano_bytes: number;
  estado: "COMPLETADO" | "FALLIDO" | "RESTAURADO";
  ejecutado_por: string | null;
}

export interface BackupExecutionResponse extends BackupHistoryItemResponse {
  conteos_por_tabla: Record<string, number>;
  adjuntos_empaquetados: number;
}

export interface ScheduledBackupRunResponse {
  executed: boolean;
  reason: string;
  backup: BackupExecutionResponse | null;
  purged_by_retention: number;
}

export interface Mode1RestoreResponse {
  backup_id: string;
  unwrapped_via: string;
  hmac_verified: boolean;
  registros_restaurados_por_tabla: Record<string, number>;
  adjuntos_restaurados: number;
  detail: string;
}

export interface Mode2TableDiffResponse {
  tabla: string;
  total_en_backup: number;
  faltantes_a_insertar: number;
  desactualizados_a_reparar: number;
  preservados_mas_recientes: number;
  omitidos_por_inmutabilidad_rn03: number;
}

export interface Mode2PreviewResponse {
  backup_id: string;
  backup_created_at: string;
  hmac_verified: boolean;
  unwrapped_via: string;
  tablas: Mode2TableDiffResponse[];
  total_faltantes_a_insertar: number;
  total_desactualizados_a_reparar: number;
  total_preservados_mas_recientes: number;
  adjuntos_faltantes_a_restaurar: number;
  privacy_notice: string;
}

export interface Mode2ApplyResponse {
  backup_id: string;
  hmac_verified: boolean;
  registros_insertados: number;
  registros_reparados: number;
  registros_preservados_mas_recientes: number;
  adjuntos_restaurados: number;
  tablas: Mode2TableDiffResponse[];
  detail: string;
}

// --- Scheduling, Patients, Waiting Room & WhatsApp ---

export interface EspecialidadResponse {
  id_especialidad: string;
  nombre: string;
  descripcion: string | null;
  activa: boolean;
}

export interface ProfesionalPublicResponse {
  id_usuario: string;
  nombre_completo: string;
  numero_matricula: string;
  especialidades: EspecialidadResponse[];
}

export interface AgendaResponse {
  id_agenda: string;
  id_profesional: string;
  profesional_nombre: string | null;
  id_especialidad: string;
  especialidad_nombre: string | null;
  dia_semana: number;
  hora_inicio: string;
  hora_fin: string;
  duracion_minutos: number;
  activa: boolean;
  updated_at: string;
}

export interface PacienteResponse {
  id_paciente: string;
  dni: string;
  nombre_completo: string;
  telefono_whatsapp: string;
  email: string | null;
  obra_social_prepaga: string | null;
  nro_afiliado: string | null;
  fecha_alta: string;
  updated_at: string;
}

export interface SlotDisponibleResponse {
  id_profesional: string;
  profesional_nombre: string;
  id_especialidad: string;
  especialidad: string;
  fecha_hora_inicio: string;
  duracion_minutos: number;
}

export interface CalendarDaySummary {
  fecha: string;
  turnos_ocupados: number;
  turnos_totales: number;
  slots_libres: number;
  tiene_agenda: boolean;
  bloqueado: boolean;
  horario_especial?: boolean;
}

export interface AgendaExcepcionResponse {
  id_excepcion: string;
  id_profesional: string;
  profesional_nombre: string | null;
  id_especialidad: string | null;
  especialidad_nombre: string | null;
  fecha: string;
  no_atiende: boolean;
  hora_inicio: string | null;
  hora_fin: string | null;
  duracion_minutos: number;
  motivo: string | null;
  updated_at: string;
}

export interface CalendarMonthSummaryResponse {
  year: number;
  month: number;
  days: CalendarDaySummary[];
}

export interface PublicCalendarDaySummary {
  fecha: string;
  slots_libres: number;
  tiene_agenda: boolean;
}

export interface PublicCalendarMonthSummaryResponse {
  year: number;
  month: number;
  days: PublicCalendarDaySummary[];
}

export interface TurnoResponse {
  id_turno: string;
  id_paciente: string;
  paciente_dni: string;
  paciente_nombre: string;
  id_profesional: string;
  profesional_nombre: string;
  id_especialidad: string | null;
  especialidad_nombre: string | null;
  fecha_hora_inicio: string;
  duracion_minutos: number;
  es_sobreturno: boolean;
  canal_origen: CanalOrigen;
  estado: EstadoTurno;
  hora_llegada_sala: string | null;
  bloqueo_expira_en: string | null;
  observaciones: string | null;
  created_at: string;
  updated_at: string;
}

export interface WaitingRoomEntryResponse {
  id_turno: string;
  id_paciente: string;
  paciente_dni: string;
  paciente_nombre: string;
  obra_social_prepaga: string | null;
  id_profesional: string;
  profesional_nombre: string;
  especialidad_nombre: string | null;
  fecha_hora_inicio: string;
  es_sobreturno: boolean;
  estado: EstadoTurno;
  hora_llegada_sala: string | null;
  minutos_espera: number;
}

export interface WaitingRoomResponse {
  fecha: string;
  en_sala_de_espera: WaitingRoomEntryResponse[];
  en_atencion: WaitingRoomEntryResponse[];
}

export interface CancelDayResponse {
  id_profesional: string;
  profesional_nombre: string;
  fecha: string;
  id_bloqueo_creado: string;
  turnos_afectados: number;
  notificaciones_prioritarias: Array<{
    id_turno: string;
    id_paciente: string;
    paciente_nombre: string;
    telefono_whatsapp: string;
    handoff_session_id: string;
    mensaje_whatsapp_enviado: string;
  }>;
}

export interface PublicCancelResponse {
  cancelled_automatically: boolean;
  estado: string;
  handoff_created: boolean;
  handoff_session_id: string | null;
  detail: string;
}

export interface WhatsAppOrchestratorResponse {
  id_sesion: string;
  telefono_whatsapp: string;
  modo_operacion: ModoWhatsApp;
  motor_configurado: MotorBot;
  modo_actual: ModoSesionWA;
  estado_ticket: EstadoTicketWA;
  paciente_identificado: boolean;
  paciente_nombre: string | null;
  respuesta: string;
  quick_options: string[];
  handoff_triggered: boolean;
  guardrail_triggered: boolean;
  fallback_triggered: boolean;
  llm_usage: Record<string, unknown> | null;
}

export interface ChatMessageEntry {
  sender?: string;
  role?: string;
  text: string;
  ts?: string;
}

export interface HandoffTicketResponse {
  id_sesion: string;
  id_paciente: string | null;
  paciente_dni: string | null;
  paciente_nombre: string | null;
  telefono_whatsapp: string;
  modo_actual: ModoSesionWA;
  estado_ticket: EstadoTicketWA;
  es_alerta_cancelacion_tardia: boolean;
  id_recepcionista_asignado: string | null;
  recepcionista_nombre: string | null;
  resumen_contexto: {
    dni?: string;
    nombre?: string;
    motivo?: string;
    motivo_handoff?: string;
    mensajes?: ChatMessageEntry[];
    [key: string]: unknown;
  };
  created_at: string;
  updated_at: string;
}

// --- Clinical HCE & Attachments ---

export interface AlergiaResponse {
  id_alergia: string;
  id_paciente: string;
  alergeno: string;
  tipo_alergia: TipoAlergia;
  severidad: SeveridadAlergia;
  reaccion_observada: string | null;
  fecha_registro: string;
  id_profesional_registra: string;
  profesional_registra_nombre: string | null;
  activo: boolean;
  id_profesional_desactiva: string | null;
  fecha_desactivacion: string | null;
  updated_at: string;
}

export interface AntecedenteResponse {
  id_antecedente: string;
  id_paciente: string;
  categoria: CategoriaAntecedente;
  descripcion: string;
  fecha_aproximada: string | null;
  observaciones: string | null;
  fecha_registro: string;
  id_profesional_registra: string;
  profesional_registra_nombre: string | null;
  activo: boolean;
  id_profesional_desactiva: string | null;
  fecha_desactivacion: string | null;
  updated_at: string;
}

export interface MedicacionResponse {
  id_medicacion: string;
  id_paciente: string;
  principio_activo_o_nombre: string;
  dosis_frecuencia: string;
  fecha_inicio: string | null;
  fecha_registro: string;
  id_profesional_registra: string;
  profesional_registra_nombre: string | null;
  activo: boolean;
  id_profesional_desactiva: string | null;
  fecha_desactivacion: string | null;
  updated_at: string;
}

export interface EvolucionResponse {
  id_entrada: string;
  id_paciente: string;
  id_profesional: string;
  profesional_nombre: string | null;
  id_turno: string | null;
  estado_entrada: EstadoEntradaHCE;
  motivo_consulta: string;
  evolucion_texto: string;
  matricula_profesional_firma: string | null;
  id_entrada_padre: string | null;
  fecha_hora_registro: string;
  updated_at: string;
  adendas: EvolucionResponse[];
}

export interface DocumentoAdjuntoResponse {
  id_documento: string;
  id_paciente: string;
  id_turno: string | null;
  categoria: CategoriaDocumento;
  nombre_archivo_original: string;
  mime_type: string;
  tamano_bytes: number;
  subido_por_canal: CanalAdjunto;
  created_at: string;
  updated_at: string;
}

export interface SignedDownloadUrlResponse {
  id_documento: string;
  categoria: CategoriaDocumento;
  nombre_archivo_original: string;
  mime_type: string;
  signed_url: string;
  expires_in_seconds: number;
}

export interface HCECompletaResponse {
  solo_lectura: boolean;
  paciente: {
    id_paciente: string;
    dni: string;
    nombre_completo: string;
    obra_social_prepaga: string | null;
    nro_afiliado: string | null;
  };
  tiene_alergia_grave: boolean;
  banner_alergias: AlergiaResponse[];
  alergias: AlergiaResponse[];
  antecedentes: AntecedenteResponse[];
  medicacion_habitual: MedicacionResponse[];
  borradores_pendientes: EvolucionResponse[];
  evoluciones: EvolucionResponse[];
  adjuntos_clinicos: DocumentoAdjuntoResponse[];
}
