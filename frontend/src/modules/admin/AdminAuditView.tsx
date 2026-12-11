import { useCallback, useEffect, useState } from "react";
import { Activity, AlertCircle, FileSearch, RefreshCw, ShieldCheck } from "lucide-react";

import { TableSkeleton } from "../../components/Skeleton";
import { useAuth } from "../../context/AuthContext";
import { apiAdminAuditLog, apiAdminTelemetry } from "../../lib/api";
import { formatDateTimeAR } from "../../lib/format";
import type { AdminTelemetryResponse, AuditEntryAdminResponse } from "../../types/api";

export function AdminAuditView() {
  const { token } = useAuth();
  const [audit, setAudit] = useState<AuditEntryAdminResponse[]>([]);
  const [telemetry, setTelemetry] = useState<AdminTelemetryResponse | null>(null);
  const [actionFilter, setActionFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [aud, tel] = await Promise.all([
        apiAdminAuditLog(token, actionFilter.trim() || undefined, 100),
        apiAdminTelemetry(token, 25),
      ]);
      setAudit(aud);
      setTelemetry(tel);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cargar la auditoría técnica.");
    } finally {
      setLoading(false);
    }
  }, [token, actionFilter]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const metrics = telemetry?.metrics as
    | {
        http?: {
          total_requests?: number;
          error_requests?: number;
          avg_latency_ms?: number;
          status_classes?: Record<string, number>;
          latency?: { avg_ms?: number; min_ms?: number; max_ms?: number; p95_ms?: number };
        };
        llm?: {
          total_calls?: number;
          total_tokens?: number;
          fallback_count?: number;
          fallback_triggers?: number;
        };
      }
    | undefined;

  const httpStatusClasses = metrics?.http?.status_classes;
  const httpErrorCount =
    typeof metrics?.http?.error_requests === "number"
      ? metrics.http.error_requests
      : (httpStatusClasses?.["4xx"] ?? 0) + (httpStatusClasses?.["5xx"] ?? 0);
  const httpAvgLatencyMs =
    metrics?.http?.latency?.avg_ms ?? metrics?.http?.avg_latency_ms ?? 0;
  const llmFallbackCount =
    metrics?.llm?.fallback_triggers ?? metrics?.llm?.fallback_count ?? 0;

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-clinical-border pb-4 dark:border-slate-800">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-50">
            Auditoría Técnica y Telemetría (Sin Datos de Pacientes)
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            Registro inmutable de eventos de seguridad, bloqueos 403 (CA-03) y métricas sanitizadas HTTP/LLM (Ley 25.326).
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadData()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-clinical-border bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
          Actualizar
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-clinical-danger-soft px-4 py-3 text-sm text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {/* Telemetry Summary Strip */}
      {telemetry && (
        <section className="rounded-xl border border-clinical-border bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-clinical-border pb-3 dark:border-slate-800">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">
              <Activity className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
              Telemetría Operativa en Vivo
            </div>
            <span className="inline-flex items-center gap-1 text-xs text-teal-700 dark:text-teal-300">
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              {telemetry.privacy_notice}
            </span>
          </div>

          <dl className="mt-3 grid grid-cols-2 gap-4 text-xs sm:grid-cols-3 lg:grid-cols-6">
            <div>
              <dt className="text-slate-500">Requests HTTP</dt>
              <dd className="mt-0.5 font-mono text-base font-bold tabular-nums text-slate-900 dark:text-slate-100">
                {metrics?.http?.total_requests ?? 0}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Errores HTTP</dt>
              <dd className="mt-0.5 font-mono text-base font-bold tabular-nums text-slate-900 dark:text-slate-100">
                {httpErrorCount}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Latencia Promedio</dt>
              <dd className="mt-0.5 font-mono text-base font-bold tabular-nums text-slate-900 dark:text-slate-100">
                {Number(httpAvgLatencyMs).toFixed(1)} ms
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Llamadas LLM</dt>
              <dd className="mt-0.5 font-mono text-base font-bold tabular-nums text-slate-900 dark:text-slate-100">
                {metrics?.llm?.total_calls ?? 0}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Tokens IA</dt>
              <dd className="mt-0.5 font-mono text-base font-bold tabular-nums text-slate-900 dark:text-slate-100">
                {metrics?.llm?.total_tokens ?? 0}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Fallbacks LLM</dt>
              <dd className="mt-0.5 font-mono text-base font-bold tabular-nums text-slate-900 dark:text-slate-100">
                {llmFallbackCount}
              </dd>
            </div>
          </dl>
        </section>
      )}

      {/* Audit Log Filter & Table */}
      <section className="overflow-hidden rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-clinical-border px-4 py-3 dark:border-slate-800">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">
            <FileSearch className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
            Eventos de Auditoría ({audit.length})
          </div>
          <select
            aria-label="Filtrar acción de auditoría"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            className="rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="">Todas las acciones</option>
            <option value="INTENTO_403">INTENTO_403 (Segregación CA-03)</option>
            <option value="LOGIN_2FA_EXITOSO">LOGIN_2FA_EXITOSO</option>
            <option value="LOGIN_EXITOSO_MISMO_DIA">LOGIN_EXITOSO_MISMO_DIA</option>
            <option value="LOGIN_FALLIDO">LOGIN_FALLIDO</option>
            <option value="2FA_FALLIDO">2FA_FALLIDO</option>
            <option value="LOGOUT">LOGOUT</option>
            <option value="SESION_EXPIRADA_TIMEOUT">SESION_EXPIRADA_TIMEOUT</option>
            <option value="CAMBIO_PASSWORD_EXITOSO">CAMBIO_PASSWORD_EXITOSO</option>
            <option value="ADMIN_CREAR_USUARIO">ADMIN_CREAR_USUARIO</option>
            <option value="ADMIN_ACTUALIZAR_USUARIO">ADMIN_ACTUALIZAR_USUARIO</option>
            <option value="ADMIN_ACTUALIZAR_PARAMETROS">ADMIN_ACTUALIZAR_PARAMETROS</option>
            <option value="LEER_HCE">LEER_HCE</option>
            <option value="CERRAR_EVOLUCION_INMUTABLE">CERRAR_EVOLUCION_INMUTABLE</option>
            <option value="CREAR_ADENDA_HCE">CREAR_ADENDA_HCE</option>
            <option value="AUTOGUARDADO_TIMEOUT_H01">AUTOGUARDADO_TIMEOUT_H01</option>
            <option value="DESCARGAR_ADJUNTO_CLINICO">DESCARGAR_ADJUNTO_CLINICO</option>
            <option value="CANCELAR_JORNADA_H03">CANCELAR_JORNADA_H03</option>
            <option value="BACKUP_MANUAL">BACKUP_MANUAL</option>
            <option value="BACKUP_AUTOMATICO">BACKUP_AUTOMATICO</option>
            <option value="RESTAURAR_BACKUP_MODO1">RESTAURAR_BACKUP_MODO1</option>
            <option value="RESTAURAR_BACKUP_MODO2">RESTAURAR_BACKUP_MODO2</option>
          </select>
        </div>

        {loading ? (
          <TableSkeleton rows={6} cols={4} />
        ) : audit.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-500">
            Sin eventos de auditoría para el filtro seleccionado.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-clinical-border bg-slate-50 uppercase tracking-wide text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                  <th className="px-4 py-2.5">Fecha y Hora</th>
                  <th className="px-4 py-2.5">Acción</th>
                  <th className="px-4 py-2.5">Rol</th>
                  <th className="px-4 py-2.5">Metadatos Técnicos (Sin PII)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-clinical-border dark:divide-slate-800">
                {audit.map((ev) => (
                  <tr key={ev.id_auditoria}>
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono tabular-nums text-slate-600 dark:text-slate-300">
                      {formatDateTimeAR(ev.fecha_hora)}
                    </td>
                    <td className="px-4 py-2.5 font-mono font-semibold text-slate-900 dark:text-slate-100">
                      {ev.accion}
                    </td>
                    <td className="px-4 py-2.5">{ev.rol_usuario ?? "SISTEMA"}</td>
                    <td className="max-w-md truncate px-4 py-2.5 font-mono text-[11px] text-slate-600 dark:text-slate-400">
                      {JSON.stringify(ev.metadata)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
