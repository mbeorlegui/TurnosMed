import { startTransition, useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Cpu,
  Database,
  Gauge,
  HardDrive,
  MemoryStick,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Server,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Terminal,
  Zap,
} from "lucide-react";

import { PanelSkeleton } from "../../components/Skeleton";
import { useAuth } from "../../context/AuthContext";
import { apiAdminResetTelemetry, apiAdminTelemetry } from "../../lib/api";
import { formatDateTimeAR } from "../../lib/format";
import type { AdminTelemetryResponse } from "../../types/api";

function formatUptime(seconds: number | undefined): string {
  if (typeof seconds !== "number" || !Number.isFinite(seconds) || seconds < 0) return "—";
  const total = Math.floor(seconds);
  const days = Math.floor(total / 86400);
  const hours = Math.floor((total % 86400) / 3600);
  const mins = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  if (days > 0) return `${days}d ${hours}h ${mins}m`;
  if (hours > 0) return `${hours}h ${mins}m ${secs}s`;
  if (mins > 0) return `${mins}m ${secs}s`;
  return `${secs}s`;
}

function formatNum(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return value.toLocaleString("es-AR");
}

function formatMb(mb: number | null | undefined): string {
  if (typeof mb !== "number" || !Number.isFinite(mb)) return "N/D";
  if (mb >= 1024) return `${(mb / 1024).toFixed(2)} GB`;
  return `${mb.toFixed(1)} MB`;
}

function usageBarColor(percent: number | null | undefined): string {
  if (typeof percent !== "number") return "bg-slate-400";
  if (percent >= 85) return "bg-red-500";
  if (percent >= 70) return "bg-amber-500";
  return "bg-clinical-teal dark:bg-teal-500";
}

function methodBadgeClass(method: string): string {
  switch (method.toUpperCase()) {
    case "GET":
      return "bg-sky-100 text-sky-800 dark:bg-sky-950/70 dark:text-sky-300";
    case "POST":
      return "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300";
    case "PUT":
    case "PATCH":
      return "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300";
    case "DELETE":
      return "bg-red-100 text-red-800 dark:bg-red-950/70 dark:text-red-300";
    default:
      return "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300";
  }
}

export function AdminMetricsDashboardView() {
  const { token } = useAuth();
  const [data, setData] = useState<AdminTelemetryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [eventFilter, setEventFilter] = useState<"ALL" | "http.request" | "llm.inference">("ALL");
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);

  const loadTelemetry = useCallback(
    async (silent = false) => {
      if (!token) return;
      if (silent) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setError(null);
      try {
        const res = await apiAdminTelemetry(token, 50);
        startTransition(() => {
          setData(res);
          setLastUpdated(new Date().toISOString());
        });
      } catch (err) {
        setError(err instanceof Error ? err.message : "No se pudieron cargar las métricas del sistema.");
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [token]
  );

  useEffect(() => {
    void loadTelemetry(false);
  }, [loadTelemetry]);

  useEffect(() => {
    if (!autoRefresh) return;
    const id = window.setInterval(() => {
      if (typeof document !== "undefined" && document.visibilityState === "hidden") return;
      void loadTelemetry(true);
    }, 10_000);
    return () => window.clearInterval(id);
  }, [autoRefresh, loadTelemetry]);

  const handleResetTelemetry = async () => {
    if (!token) return;
    setResetting(true);
    setError(null);
    setFeedback(null);
    try {
      const res = await apiAdminResetTelemetry(token);
      setFeedback(res.detail);
      setConfirmReset(false);
      await loadTelemetry(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron reiniciar los contadores.");
    } finally {
      setResetting(false);
    }
  };

  const http = data?.metrics?.http;
  const llm = data?.metrics?.llm;
  const server = data?.server;
  const deps = data?.dependencies;
  const runtime = data?.runtime;

  const dbOk = deps?.postgresql?.status === "ok";
  const storageOk = deps?.object_storage?.status === "ok";
  const overallHealthy = dbOk && storageOk;

  const promptTokens = llm?.prompt_tokens ?? 0;
  const completionTokens = llm?.completion_tokens ?? 0;
  const totalTokens = llm?.total_tokens ?? promptTokens + completionTokens;
  const promptPct = totalTokens > 0 ? Math.round((promptTokens / totalTokens) * 100) : 0;
  const completionPct = totalTokens > 0 ? 100 - promptPct : 0;

  const totalHttp = http?.total_requests ?? 0;
  const statusClasses = http?.status_classes ?? {};
  const count2xx = statusClasses["2xx"] ?? 0;
  const count3xx = statusClasses["3xx"] ?? 0;
  const count4xx = statusClasses["4xx"] ?? 0;
  const count5xx = statusClasses["5xx"] ?? 0;
  const errorRequests = http?.error_requests ?? count4xx + count5xx;
  const errorRate = totalHttp > 0 ? ((errorRequests / totalHttp) * 100).toFixed(1) : "0.0";

  const recentLlmCalls = llm?.recent_calls ?? [];
  const maxCallTokens = useMemo(
    () => Math.max(1, ...recentLlmCalls.map((c) => c.total_tokens || 0)),
    [recentLlmCalls]
  );

  const modelEntries = useMemo(() => Object.entries(llm?.by_model ?? {}), [llm?.by_model]);
  const providerEntries = useMemo(() => Object.entries(llm?.by_provider ?? {}), [llm?.by_provider]);
  const statusCodeEntries = useMemo(
    () => Object.entries(http?.status_codes ?? {}).sort(([a], [b]) => a.localeCompare(b)),
    [http?.status_codes]
  );

  const filteredEvents = useMemo(() => {
    const events = data?.recent_events ?? [];
    if (eventFilter === "ALL") return events;
    return events.filter((ev) => ev.event === eventFilter);
  }, [data?.recent_events, eventFilter]);

  return (
    <div className="mx-auto max-w-7xl space-y-5 p-4 sm:p-6">
      {/* Header & Controls */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-clinical-border pb-4 dark:border-slate-800">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-50">
              Métricas del Sistema y Servidor
            </h1>
            {data && (
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                  overallHealthy
                    ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300"
                    : "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300"
                }`}
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    overallHealthy ? "bg-emerald-500 animate-pulse" : "bg-amber-500"
                  }`}
                />
                {overallHealthy ? "Sistema Operativo" : "Dependencia Degradada"}
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            Control técnico exclusivo para Administrador: consumo de tokens IA, tráfico HTTP, recursos del servidor y salud de servicios (CA-03 · Sin PII).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setAutoRefresh((v) => !v)}
            aria-pressed={autoRefresh}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold transition-colors ${
              autoRefresh
                ? "border-teal-300 bg-teal-50 text-teal-800 hover:bg-teal-100 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-200"
                : "border-clinical-border bg-white text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            }`}
          >
            {autoRefresh ? (
              <Pause className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {autoRefresh ? "Auto 10s: ON" : "Auto 10s: OFF"}
          </button>

          <button
            type="button"
            onClick={() => void loadTelemetry(true)}
            disabled={refreshing || loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-clinical-border bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${refreshing || loading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            Actualizar
          </button>

          {!confirmReset ? (
            <button
              type="button"
              onClick={() => setConfirmReset(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reiniciar contadores
            </button>
          ) : (
            <div className="inline-flex items-center gap-1.5 rounded-lg border border-red-300 bg-red-50 px-2.5 py-1.5 text-xs dark:border-red-800 dark:bg-red-950/60">
              <span className="font-medium text-red-800 dark:text-red-200">¿Confirmar reinicio?</span>
              <button
                type="button"
                disabled={resetting}
                onClick={() => void handleResetTelemetry()}
                className="rounded bg-red-600 px-2 py-0.5 font-semibold text-white hover:bg-red-700 disabled:opacity-60"
              >
                {resetting ? "..." : "Sí, reiniciar"}
              </button>
              <button
                type="button"
                onClick={() => setConfirmReset(false)}
                className="rounded px-2 py-0.5 font-medium text-slate-600 hover:bg-white/70 dark:text-slate-300"
              >
                Cancelar
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Feedback & Error Alerts */}
      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-clinical-danger-soft px-4 py-3 text-sm text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {feedback && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{feedback}</span>
        </div>
      )}

      {loading && !data ? (
        <PanelSkeleton lines={8} />
      ) : (
        data && (
          <>
            {/* Privacy & Runtime Strip */}
            <section className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-clinical-border bg-white px-4 py-3 text-xs shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-slate-600 dark:text-slate-300">
                <span>
                  <strong className="text-slate-900 dark:text-slate-100">Servicio:</strong>{" "}
                  {runtime?.service ?? "TurnosMed"} v{runtime?.version ?? "—"} ({runtime?.environment ?? "—"})
                </span>
                <span>
                  <strong className="text-slate-900 dark:text-slate-100">Uptime:</strong>{" "}
                  <span className="font-mono tabular-nums">{formatUptime(data.metrics?.uptime_seconds)}</span>
                </span>
                <span>
                  <strong className="text-slate-900 dark:text-slate-100">Motor LLM:</strong>{" "}
                  <span className="font-mono">
                    {runtime?.llm_provider ?? "—"} / {runtime?.llm_model ?? "—"}
                  </span>
                </span>
                {lastUpdated && (
                  <span>
                    <strong className="text-slate-900 dark:text-slate-100">Actualizado:</strong>{" "}
                    <span className="font-mono tabular-nums">{formatDateTimeAR(lastUpdated)}</span>
                  </span>
                )}
              </div>
              <span className="inline-flex items-center gap-1 font-medium text-teal-700 dark:text-teal-300">
                <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                {data.privacy_notice}
              </span>
            </section>

            {/* ROW 1: AI & TOKEN CONSUMPTION */}
            <section className="rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-clinical-border pb-3 dark:border-slate-800">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                  <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100">
                    Consumo de Tokens e Inferencia IA (WhatsApp LLM)
                  </h2>
                </div>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  Guardarraíl clínico RN-04 activo · Contadores en memoria desde inicio del proceso
                </span>
              </div>

              {/* LLM KPI Grid */}
              <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                    <span>Tokens Totales</span>
                    <Zap className="h-3.5 w-3.5 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                  </div>
                  <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-slate-900 dark:text-slate-50">
                    {formatNum(totalTokens)}
                  </div>
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                    <div
                      className="flex h-full w-full"
                      aria-label={`Prompt ${promptPct}%, Completion ${completionPct}%`}
                    >
                      <div
                        className="bg-clinical-teal dark:bg-teal-500"
                        style={{ width: `${promptPct}%` }}
                      />
                      <div
                        className="bg-sky-500 dark:bg-sky-400"
                        style={{ width: `${completionPct}%` }}
                      />
                    </div>
                  </div>
                  <div className="mt-1.5 flex items-center justify-between text-[11px] font-mono tabular-nums text-slate-600 dark:text-slate-400">
                    <span>Prompt: {formatNum(promptTokens)} ({promptPct}%)</span>
                    <span>Salida: {formatNum(completionTokens)} ({completionPct}%)</span>
                  </div>
                </div>

                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                    <span>Llamadas LLM</span>
                    <Activity className="h-3.5 w-3.5 text-sky-600 dark:text-sky-400" aria-hidden="true" />
                  </div>
                  <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-slate-900 dark:text-slate-50">
                    {formatNum(llm?.total_calls ?? 0)}
                  </div>
                  <div className="mt-2 space-y-0.5 text-[11px] font-mono tabular-nums text-slate-600 dark:text-slate-400">
                    <div>Promedio: {llm?.avg_tokens_per_call ?? 0} tok/llamada</div>
                    <div>
                      Latencia: avg {(llm?.latency?.avg_ms ?? 0).toFixed(1)} ms · p95{" "}
                      {(llm?.latency?.p95_ms ?? 0).toFixed(1)} ms
                    </div>
                  </div>
                </div>

                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                    <span>Bloqueos Guardarraíl (RN-04)</span>
                    <ShieldAlert className="h-3.5 w-3.5 text-amber-600 dark:text-amber-400" aria-hidden="true" />
                  </div>
                  <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-slate-900 dark:text-slate-50">
                    {formatNum(llm?.guardrail_blocks ?? 0)}
                  </div>
                  <div className="mt-2 text-[11px] text-slate-600 dark:text-slate-400">
                    Derivaciones clínicas automáticas a Recepción (sin acceso a HCE).
                  </div>
                </div>

                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                    <span>Errores y Fallbacks a Reglas</span>
                    <AlertCircle className="h-3.5 w-3.5 text-red-500" aria-hidden="true" />
                  </div>
                  <div className="mt-1 flex items-baseline gap-2 font-mono text-2xl font-bold tabular-nums text-slate-900 dark:text-slate-50">
                    <span>{formatNum(llm?.fallback_triggers ?? 0)}</span>
                    <span className="text-xs font-normal text-slate-500 dark:text-slate-400">fallbacks</span>
                  </div>
                  <div className="mt-2 text-[11px] font-mono tabular-nums text-slate-600 dark:text-slate-400">
                    Errores de proveedor: {formatNum(llm?.error_calls ?? 0)}
                  </div>
                </div>
              </div>

              {/* LLM Visual Chart + Provider/Model Breakdown */}
              <div className="mt-5 grid grid-cols-1 gap-4 lg:grid-cols-2">
                {/* Recent Token Usage Bar Chart */}
                <div className="rounded-lg border border-clinical-border p-3.5 dark:border-slate-800">
                  <div className="flex items-center justify-between text-xs font-semibold text-slate-800 dark:text-slate-200">
                    <span>Tokens por inferencia reciente (últimas {recentLlmCalls.length})</span>
                    <div className="flex items-center gap-3 text-[11px] font-normal text-slate-500">
                      <span className="inline-flex items-center gap-1">
                        <span className="h-2 w-2 rounded-sm bg-clinical-teal dark:bg-teal-500" />
                        Prompt
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <span className="h-2 w-2 rounded-sm bg-sky-500" />
                        Completion
                      </span>
                    </div>
                  </div>

                  {recentLlmCalls.length === 0 ? (
                    <div className="flex h-36 items-center justify-center text-xs text-slate-500 dark:text-slate-400">
                      Aún no se registraron llamadas LLM en esta sesión del servidor.
                    </div>
                  ) : (
                    <div
                      className="mt-3 flex h-36 items-end gap-1.5 overflow-x-auto pb-1"
                      role="img"
                      aria-label="Gráfico de barras de consumo de tokens en las últimas llamadas LLM"
                    >
                      {recentLlmCalls.map((call, idx) => {
                        const heightPct = Math.max(8, Math.round((call.total_tokens / maxCallTokens) * 100));
                        const pShare =
                          call.total_tokens > 0
                            ? Math.round((call.prompt_tokens / call.total_tokens) * 100)
                            : 50;
                        return (
                          <div
                            key={`${call.timestamp}-${idx}`}
                            title={`${formatDateTimeAR(call.timestamp)} | ${call.provider}/${call.model} | Total: ${call.total_tokens} tok (P:${call.prompt_tokens} / C:${call.completion_tokens}) | ${call.latency_ms} ms`}
                            className="group flex h-full min-w-[14px] flex-1 flex-col items-center justify-end"
                          >
                            <div
                              className="flex w-full max-w-[28px] flex-col-reverse overflow-hidden rounded-t bg-slate-200 transition-opacity group-hover:opacity-85 dark:bg-slate-800"
                              style={{ height: `${heightPct}%` }}
                            >
                              <div
                                className="w-full bg-clinical-teal dark:bg-teal-500"
                                style={{ height: `${pShare}%` }}
                              />
                              <div
                                className="w-full bg-sky-500 dark:bg-sky-400"
                                style={{ height: `${100 - pShare}%` }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* Breakdown by Model / Provider */}
                <div className="rounded-lg border border-clinical-border p-3.5 dark:border-slate-800">
                  <div className="flex items-center justify-between text-xs font-semibold text-slate-800 dark:text-slate-200">
                    <span>Desglose por Modelo y Proveedor</span>
                    {providerEntries.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {providerEntries.map(([prov, count]) => (
                          <span
                            key={prov}
                            className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                          >
                            {prov}: {count}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  {modelEntries.length === 0 ? (
                    <div className="flex h-36 items-center justify-center text-xs text-slate-500 dark:text-slate-400">
                      Sin consumo registrado por modelo todavía.
                    </div>
                  ) : (
                    <div className="mt-3 overflow-x-auto">
                      <table className="min-w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-clinical-border text-[11px] uppercase text-slate-500 dark:border-slate-800">
                            <th className="py-1.5 pr-3">Modelo</th>
                            <th className="py-1.5 px-2 text-right">Llamadas</th>
                            <th className="py-1.5 px-2 text-right">Prompt</th>
                            <th className="py-1.5 px-2 text-right">Salida</th>
                            <th className="py-1.5 pl-2 text-right">Total</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-clinical-border font-mono tabular-nums dark:divide-slate-800">
                          {modelEntries.map(([modelName, stats]) => (
                            <tr key={modelName}>
                              <td className="py-2 pr-3 font-sans font-medium text-slate-800 dark:text-slate-200">
                                {modelName}
                              </td>
                              <td className="py-2 px-2 text-right">{formatNum(stats.calls)}</td>
                              <td className="py-2 px-2 text-right text-slate-600 dark:text-slate-400">
                                {formatNum(stats.prompt_tokens)}
                              </td>
                              <td className="py-2 px-2 text-right text-slate-600 dark:text-slate-400">
                                {formatNum(stats.completion_tokens)}
                              </td>
                              <td className="py-2 pl-2 text-right font-bold text-slate-900 dark:text-slate-100">
                                {formatNum(stats.total_tokens)}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            </section>

            {/* ROW 2: SERVER RESOURCES & DEPENDENCIES */}
            <section className="cv-auto-section rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-clinical-border pb-3 dark:border-slate-800">
                <div className="flex items-center gap-2">
                  <Server className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                  <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100">
                    Uso del Servidor, Recursos e Infraestructura
                  </h2>
                </div>
                <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                  {server?.hostname ?? "host"} · {server?.os ?? "OS"} · Python {server?.python_version ?? "—"} · PID{" "}
                  {server?.pid ?? "—"}
                </span>
              </div>

              <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
                {/* CPU Card */}
                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="flex items-center justify-between text-xs font-semibold text-slate-700 dark:text-slate-300">
                    <span className="inline-flex items-center gap-1.5">
                      <Cpu className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                      CPU y Carga
                    </span>
                    <span className="font-mono tabular-nums text-slate-500">
                      {server?.cpu_count ?? "—"} vCPU
                    </span>
                  </div>
                  <div className="mt-2 font-mono text-2xl font-bold tabular-nums text-slate-900 dark:text-slate-50">
                    {typeof server?.cpu_percent === "number" ? `${server.cpu_percent.toFixed(1)}%` : "N/D"}
                  </div>
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                    <div
                      className={`h-full w-full origin-left transition-transform duration-300 ${usageBarColor(server?.cpu_percent)}`}
                      style={{ transform: `scaleX(${Math.min(1, Math.max(0, (server?.cpu_percent ?? 0) / 100))})` }}
                    />
                  </div>
                  <div className="mt-2.5 space-y-1 text-[11px] font-mono tabular-nums text-slate-600 dark:text-slate-400">
                    <div>
                      Load Avg:{" "}
                      {server?.load_avg
                        ? `${server.load_avg["1m"]} / ${server.load_avg["5m"]} / ${server.load_avg["15m"]}`
                        : "N/D (host no-POSIX)"}
                    </div>
                    <div>
                      CPU Proceso: {server?.process_cpu_seconds ?? 0}s · Hilos activos:{" "}
                      {server?.active_threads ?? "—"}
                    </div>
                  </div>
                </div>

                {/* RAM Card */}
                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="flex items-center justify-between text-xs font-semibold text-slate-700 dark:text-slate-300">
                    <span className="inline-flex items-center gap-1.5">
                      <MemoryStick className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                      Memoria RAM
                    </span>
                    <span className="font-mono tabular-nums text-slate-500">
                      RSS: {formatMb(server?.memory?.process_rss_mb)}
                    </span>
                  </div>
                  <div className="mt-2 font-mono text-2xl font-bold tabular-nums text-slate-900 dark:text-slate-50">
                    {typeof server?.memory?.system_used_percent === "number"
                      ? `${server.memory.system_used_percent.toFixed(1)}%`
                      : formatMb(server?.memory?.process_rss_mb)}
                  </div>
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                    <div
                      className={`h-full w-full origin-left transition-transform duration-300 ${usageBarColor(server?.memory?.system_used_percent)}`}
                      style={{ transform: `scaleX(${Math.min(1, Math.max(0, (server?.memory?.system_used_percent ?? 0) / 100))})` }}
                    />
                  </div>
                  <div className="mt-2.5 space-y-1 text-[11px] font-mono tabular-nums text-slate-600 dark:text-slate-400">
                    <div>
                      Usada: {formatMb(server?.memory?.system_used_mb)} /{" "}
                      {formatMb(server?.memory?.system_total_mb)}
                    </div>
                    <div>Disponible: {formatMb(server?.memory?.system_available_mb)}</div>
                  </div>
                </div>

                {/* Disk Card */}
                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/60">
                  <div className="flex items-center justify-between text-xs font-semibold text-slate-700 dark:text-slate-300">
                    <span className="inline-flex items-center gap-1.5">
                      <HardDrive className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                      Almacenamiento (Disco)
                    </span>
                    <span className="font-mono tabular-nums text-slate-500">
                      {typeof server?.disk?.free_gb === "number" ? `${server.disk.free_gb} GB libres` : "—"}
                    </span>
                  </div>
                  <div className="mt-2 font-mono text-2xl font-bold tabular-nums text-slate-900 dark:text-slate-50">
                    {typeof server?.disk?.used_percent === "number"
                      ? `${server.disk.used_percent.toFixed(1)}%`
                      : "N/D"}
                  </div>
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                    <div
                      className={`h-full w-full origin-left transition-transform duration-300 ${usageBarColor(server?.disk?.used_percent)}`}
                      style={{ transform: `scaleX(${Math.min(1, Math.max(0, (server?.disk?.used_percent ?? 0) / 100))})` }}
                    />
                  </div>
                  <div className="mt-2.5 space-y-1 text-[11px] font-mono tabular-nums text-slate-600 dark:text-slate-400">
                    <div>
                      Ocupado: {server?.disk?.used_gb ?? "—"} GB / {server?.disk?.total_gb ?? "—"} GB
                    </div>
                    <div>Arquitectura: {server?.architecture ?? "—"}</div>
                  </div>
                </div>
              </div>

              {/* Dependencies & Quotas Strip */}
              <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
                {/* PostgreSQL */}
                <div className="flex items-start justify-between gap-3 rounded-lg border border-clinical-border p-3.5 dark:border-slate-800">
                  <div className="space-y-1">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-900 dark:text-slate-100">
                      <Database className="h-3.5 w-3.5 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                      PostgreSQL
                    </div>
                    <div className="font-mono text-[11px] tabular-nums text-slate-600 dark:text-slate-400">
                      Latencia: {deps?.postgresql?.latency_ms ?? "—"} ms
                    </div>
                    <div className="font-mono text-[11px] tabular-nums text-slate-500 dark:text-slate-400">
                      Pool ({server?.db_pool?.pool_type ?? "—"}):{" "}
                      {server?.db_pool?.checked_out ?? "—"} activas / {server?.db_pool?.size ?? "—"} tam ·{" "}
                      overflow {server?.db_pool?.overflow ?? "—"}
                    </div>
                  </div>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ${
                      dbOk
                        ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300"
                        : "bg-red-100 text-red-800 dark:bg-red-950/70 dark:text-red-300"
                    }`}
                  >
                    {deps?.postgresql?.status ?? "unknown"}
                  </span>
                </div>

                {/* Object Storage */}
                <div className="flex items-start justify-between gap-3 rounded-lg border border-clinical-border p-3.5 dark:border-slate-800">
                  <div className="space-y-1">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-900 dark:text-slate-100">
                      <HardDrive className="h-3.5 w-3.5 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                      Object Storage (S3 / MinIO)
                    </div>
                    <div className="font-mono text-[11px] tabular-nums text-slate-600 dark:text-slate-400">
                      Latencia: {deps?.object_storage?.latency_ms ?? "—"} ms
                    </div>
                    <div className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                      Adjuntos privados y bóveda de backups cifrados
                    </div>
                  </div>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ${
                      storageOk
                        ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300"
                        : "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300"
                    }`}
                  >
                    {deps?.object_storage?.status ?? "unknown"}
                  </span>
                </div>

                {/* Rate Limits OWASP API4 */}
                <div className="flex items-start justify-between gap-3 rounded-lg border border-clinical-border p-3.5 dark:border-slate-800">
                  <div className="space-y-1">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-900 dark:text-slate-100">
                      <Gauge className="h-3.5 w-3.5 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                      Cuotas Rate Limit (OWASP API4)
                    </div>
                    <div className="font-mono text-[11px] tabular-nums text-slate-600 dark:text-slate-400">
                      IP: {runtime?.rate_limit_per_ip_per_min ?? "—"}/min · Usuario:{" "}
                      {runtime?.rate_limit_per_user_per_min ?? "—"}/min
                    </div>
                    <div className="font-mono text-[11px] tabular-nums text-slate-500 dark:text-slate-400">
                      Auth estricto: {runtime?.rate_limit_auth_per_ip_per_min ?? "—"}/min · Bloqueos 429:{" "}
                      {formatNum(http?.rate_limited_requests ?? 0)}
                    </div>
                  </div>
                </div>
              </div>
            </section>

            {/* ROW 3: HTTP TRAFFIC & TOP ENDPOINTS */}
            <section className="cv-auto-section rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-clinical-border pb-3 dark:border-slate-800">
                <div className="flex items-center gap-2">
                  <Activity className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                  <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100">
                    Tráfico HTTP, Latencias y Endpoints
                  </h2>
                </div>
                <span className="font-mono text-xs tabular-nums text-slate-500 dark:text-slate-400">
                  min {(http?.latency?.min_ms ?? 0).toFixed(1)} ms · avg{" "}
                  {(http?.latency?.avg_ms ?? 0).toFixed(1)} ms · p95 {(http?.latency?.p95_ms ?? 0).toFixed(1)}{" "}
                  ms · max {(http?.latency?.max_ms ?? 0).toFixed(1)} ms
                </span>
              </div>

              <dl className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-5">
                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500">Requests Totales</dt>
                  <dd className="mt-1 font-mono text-xl font-bold tabular-nums text-slate-900 dark:text-slate-100">
                    {formatNum(totalHttp)}
                  </dd>
                </div>
                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500">Requests / min</dt>
                  <dd className="mt-1 font-mono text-xl font-bold tabular-nums text-slate-900 dark:text-slate-100">
                    {formatNum(http?.requests_per_minute ?? 0)}
                  </dd>
                </div>
                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500">Errores (4xx + 5xx)</dt>
                  <dd className="mt-1 font-mono text-xl font-bold tabular-nums text-slate-900 dark:text-slate-100">
                    {formatNum(errorRequests)}{" "}
                    <span className="text-xs font-normal text-slate-500">({errorRate}%)</span>
                  </dd>
                </div>
                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500">Latencia Promedio</dt>
                  <dd className="mt-1 font-mono text-xl font-bold tabular-nums text-slate-900 dark:text-slate-100">
                    {(http?.latency?.avg_ms ?? 0).toFixed(1)} ms
                  </dd>
                </div>
                <div className="rounded-lg border border-clinical-border bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <dt className="text-xs text-slate-500">Latencia p95</dt>
                  <dd className="mt-1 font-mono text-xl font-bold tabular-nums text-slate-900 dark:text-slate-100">
                    {(http?.latency?.p95_ms ?? 0).toFixed(1)} ms
                  </dd>
                </div>
              </dl>

              {/* Status Class Distribution Bar */}
              <div className="mt-4">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600 dark:text-slate-300">
                  <span className="font-semibold">Distribución de Códigos de Estado HTTP</span>
                  <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] tabular-nums">
                    {statusCodeEntries.length === 0 ? (
                      <span className="text-slate-400">Sin códigos registrados</span>
                    ) : (
                      statusCodeEntries.map(([code, count]) => (
                        <span
                          key={code}
                          className={`rounded px-1.5 py-0.5 font-semibold ${
                            code.startsWith("2")
                              ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300"
                              : code.startsWith("4")
                                ? "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300"
                                : code.startsWith("5")
                                  ? "bg-red-100 text-red-800 dark:bg-red-950/70 dark:text-red-300"
                                  : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                          }`}
                        >
                          {code}: {count}
                        </span>
                      ))
                    )}
                  </div>
                </div>
                <div className="mt-2 flex h-2.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                  {totalHttp > 0 && (
                    <>
                      <div
                        className="bg-emerald-500"
                        style={{ width: `${(count2xx / totalHttp) * 100}%` }}
                        title={`2xx: ${count2xx}`}
                      />
                      <div
                        className="bg-sky-500"
                        style={{ width: `${(count3xx / totalHttp) * 100}%` }}
                        title={`3xx: ${count3xx}`}
                      />
                      <div
                        className="bg-amber-500"
                        style={{ width: `${(count4xx / totalHttp) * 100}%` }}
                        title={`4xx: ${count4xx}`}
                      />
                      <div
                        className="bg-red-500"
                        style={{ width: `${(count5xx / totalHttp) * 100}%` }}
                        title={`5xx: ${count5xx}`}
                      />
                    </>
                  )}
                </div>
              </div>

              {/* Top Endpoints Table */}
              {(http?.top_endpoints?.length ?? 0) > 0 && (
                <div className="mt-5 overflow-x-auto">
                  <h3 className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-300">
                    Top Endpoints por Volumen
                  </h3>
                  <table className="min-w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-clinical-border text-[11px] uppercase text-slate-500 dark:border-slate-800">
                        <th className="py-2 pr-3">Método</th>
                        <th className="py-2 px-3">Ruta</th>
                        <th className="py-2 px-3 text-right">Requests</th>
                        <th className="py-2 px-3 text-right">Errores</th>
                        <th className="py-2 px-3 text-right">Avg (ms)</th>
                        <th className="py-2 pl-3 text-right">Max (ms)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-clinical-border font-mono tabular-nums dark:divide-slate-800">
                      {http!.top_endpoints!.map((ep) => (
                        <tr key={`${ep.method}-${ep.path}`}>
                          <td className="py-2 pr-3">
                            <span
                              className={`inline-block rounded px-1.5 py-0.5 text-[10px] font-bold ${methodBadgeClass(
                                ep.method
                              )}`}
                            >
                              {ep.method}
                            </span>
                          </td>
                          <td className="py-2 px-3 text-slate-800 dark:text-slate-200">{ep.path}</td>
                          <td className="py-2 px-3 text-right font-semibold">{formatNum(ep.count)}</td>
                          <td
                            className={`py-2 px-3 text-right ${
                              ep.error_count > 0 ? "font-semibold text-amber-600 dark:text-amber-400" : "text-slate-400"
                            }`}
                          >
                            {formatNum(ep.error_count)}
                          </td>
                          <td className="py-2 px-3 text-right">{ep.avg_latency_ms.toFixed(1)}</td>
                          <td className="py-2 pl-3 text-right text-slate-500">{ep.max_latency_ms.toFixed(1)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {/* ROW 4: LIVE SANITIZED TECHNICAL EVENTS STREAM */}
            <section className="cv-auto-section overflow-hidden rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-clinical-border px-5 py-3.5 dark:border-slate-800">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-slate-100">
                  <Terminal className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                  Trazas Técnicas en Vivo ({filteredEvents.length})
                </div>

                <div className="inline-flex rounded-lg border border-clinical-border bg-slate-50 p-0.5 text-xs dark:border-slate-700 dark:bg-slate-950">
                  {(
                    [
                      { key: "ALL", label: "Todos" },
                      { key: "http.request", label: "HTTP" },
                      { key: "llm.inference", label: "LLM / IA" },
                    ] as const
                  ).map((tab) => (
                    <button
                      key={tab.key}
                      type="button"
                      onClick={() => startTransition(() => setEventFilter(tab.key))}
                      className={`rounded-md px-2.5 py-1 font-semibold transition-colors ${
                        eventFilter === tab.key
                          ? "bg-clinical-teal text-white dark:bg-teal-700"
                          : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>
              </div>

              {filteredEvents.length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-500 dark:text-slate-400">
                  No hay trazas técnicas registradas para el filtro seleccionado.
                </div>
              ) : (
                <div className="max-h-96 divide-y divide-clinical-border overflow-y-auto dark:divide-slate-800">
                  {filteredEvents.slice(0, 30).map((ev, index) => {
                    const eventType = String(ev.event ?? "event");
                    const timestamp = typeof ev.timestamp === "string" ? ev.timestamp : "";
                    const requestId = typeof ev.request_id === "string" ? ev.request_id : "";
                    const httpInfo = ev.http as
                      | { method?: string; path?: string; status_code?: number; latency_ms?: number }
                      | undefined;
                    const aiInfo = ev.ai_usage as
                      | {
                          provider?: string;
                          model?: string;
                          prompt_tokens?: number;
                          completion_tokens?: number;
                          latency_ms?: number;
                          status?: string;
                          guardrail_triggered?: boolean;
                          fallback_triggered?: boolean;
                        }
                      | undefined;

                    return (
                      <div
                        key={`${timestamp}-${requestId}-${index}`}
                        className="cv-auto-row flex flex-wrap items-center justify-between gap-2 px-5 py-2.5 text-xs hover:bg-slate-50/70 dark:hover:bg-slate-800/40"
                      >
                        <div className="flex flex-wrap items-center gap-2 min-w-0">
                          <span className="font-mono text-[11px] tabular-nums text-slate-500">
                            {timestamp ? formatDateTimeAR(timestamp) : "—"}
                          </span>
                          <span
                            className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                              eventType === "llm.inference"
                                ? "bg-purple-100 text-purple-800 dark:bg-purple-950/70 dark:text-purple-300"
                                : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                            }`}
                          >
                            {eventType}
                          </span>
                          {httpInfo && (
                            <span className="font-mono text-slate-800 dark:text-slate-200 truncate">
                              <strong>{httpInfo.method}</strong> {httpInfo.path} →{" "}
                              <span
                                className={
                                  (httpInfo.status_code ?? 200) >= 400
                                    ? "font-bold text-amber-600 dark:text-amber-400"
                                    : "font-bold text-emerald-600 dark:text-emerald-400"
                                }
                              >
                                {httpInfo.status_code}
                              </span>{" "}
                              ({httpInfo.latency_ms} ms)
                            </span>
                          )}
                          {aiInfo && (
                            <span className="font-mono text-slate-800 dark:text-slate-200">
                              {aiInfo.provider}/{aiInfo.model} ·{" "}
                              <strong>
                                {(aiInfo.prompt_tokens ?? 0) + (aiInfo.completion_tokens ?? 0)} tok
                              </strong>{" "}
                              ({aiInfo.latency_ms ?? 0} ms)
                              {aiInfo.guardrail_triggered && (
                                <span className="ml-1.5 rounded bg-amber-100 px-1 py-0.5 text-[10px] font-bold text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                                  RN-04
                                </span>
                              )}
                              {aiInfo.fallback_triggered && (
                                <span className="ml-1.5 rounded bg-red-100 px-1 py-0.5 text-[10px] font-bold text-red-800 dark:bg-red-950 dark:text-red-300">
                                  FALLBACK
                                </span>
                              )}
                            </span>
                          )}
                        </div>
                        {requestId && (
                          <span className="font-mono text-[10px] text-slate-400">
                            req:{requestId.slice(0, 8)}
                          </span>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </>
        )
      )}
    </div>
  );
}
