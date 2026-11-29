import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Database,
  ExternalLink,
  HardDrive,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";

import { API_BASE_URL, fetchHealth } from "./lib/api";
import type { HealthResponse } from "./types/api";

function StatusBadge({ status }: { status: string }) {
  const isOk = status === "ok";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
        isOk
          ? "bg-teal-50 text-teal-800 ring-1 ring-inset ring-teal-200"
          : "bg-amber-50 text-amber-800 ring-1 ring-inset ring-amber-200"
      }`}
    >
      {isOk ? (
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
      ) : (
        <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
      )}
      {isOk ? "Operativo" : status}
    </span>
  );
}

export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHealth = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchHealth();
      setHealth(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "No se pudo conectar con la API de TurnosMed."
      );
      setHealth(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadHealth();
  }, [loadHealth]);

  return (
    <div className="min-h-screen bg-clinical-surface text-slate-900">
      <header className="bg-clinical-navy text-white border-b border-slate-800">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-clinical-teal text-sm font-bold tracking-tight text-white">
              TM
            </div>
            <div>
              <div className="text-base font-semibold leading-tight">TurnosMed</div>
              <p className="text-xs text-slate-300">
                Sistema de Turnos Multicanal, Sala de Espera e Historia Clínica Electrónica
              </p>
            </div>
          </div>

          <nav className="flex items-center gap-3 text-sm" aria-label="Accesos técnicos">
            <a
              href={`${API_BASE_URL}/docs`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-md bg-slate-800 px-3 py-1.5 font-medium text-slate-100 transition hover:bg-slate-700"
            >
              Swagger /docs
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
            <a
              href={`${API_BASE_URL}/api/metrics`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 px-3 py-1.5 font-medium text-slate-200 transition hover:bg-slate-800"
            >
              Métricas
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-10">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-clinical-border pb-6">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Estructura Base del Monolito Modular
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-600">
              Entorno inicial listo para verificación de conectividad entre Frontend, FastAPI,
              PostgreSQL y Object Storage privado (S3/MinIO). Las vistas operativas por rol se
              incorporan en la Fase 8.
            </p>
          </div>

          <button
            type="button"
            onClick={() => void loadHealth()}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-md bg-clinical-teal px-4 py-2 text-sm font-medium text-white transition hover:bg-teal-800 disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
            Verificar estado
          </button>
        </div>

        <section className="mt-8 rounded-lg border border-clinical-border bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-clinical-border px-6 py-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Activity className="h-4 w-4 text-clinical-teal" aria-hidden="true" />
              Diagnóstico del servicio ({API_BASE_URL}/api/health)
            </div>
            {health && <StatusBadge status={health.status} />}
          </div>

          {loading && (
            <div className="px-6 py-8 text-sm text-slate-600">
              Consultando disponibilidad del backend y dependencias...
            </div>
          )}

          {!loading && error && (
            <div
              role="alert"
              className="flex items-start gap-3 bg-clinical-danger-soft px-6 py-5 text-sm text-clinical-danger"
            >
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
              <div>
                <p className="font-semibold">Backend inaccesible</p>
                <p className="mt-0.5 text-red-800">{error}</p>
                <p className="mt-2 text-xs text-red-700">
                  Verificá que el entorno esté iniciado con{" "}
                  <code className="rounded bg-red-100 px-1.5 py-0.5 font-mono">
                    docker compose up --build
                  </code>
                  .
                </p>
              </div>
            </div>
          )}

          {!loading && health && (
            <dl className="divide-y divide-clinical-border text-sm">
              <div className="grid grid-cols-1 gap-2 px-6 py-4 sm:grid-cols-3">
                <dt className="flex items-center gap-2 font-medium text-slate-600">
                  <Database className="h-4 w-4 text-slate-500" aria-hidden="true" />
                  PostgreSQL (Base Principal)
                </dt>
                <dd className="flex items-center gap-3 sm:col-span-2">
                  <StatusBadge status={health.dependencies.postgresql.status} />
                  <span className="tabular-nums text-slate-600">
                    {health.dependencies.postgresql.latency_ms} ms
                  </span>
                </dd>
              </div>

              <div className="grid grid-cols-1 gap-2 px-6 py-4 sm:grid-cols-3">
                <dt className="flex items-center gap-2 font-medium text-slate-600">
                  <HardDrive className="h-4 w-4 text-slate-500" aria-hidden="true" />
                  Object Storage (S3 / MinIO)
                </dt>
                <dd className="flex flex-wrap items-center gap-3 sm:col-span-2">
                  <StatusBadge status={health.dependencies.object_storage.status} />
                  <span className="tabular-nums text-slate-600">
                    {health.dependencies.object_storage.latency_ms} ms
                  </span>
                  {health.dependencies.object_storage.buckets && (
                    <span className="text-xs text-slate-500">
                      adjuntos: {health.dependencies.object_storage.buckets.attachments} · backups:{" "}
                      {health.dependencies.object_storage.buckets.backups}
                    </span>
                  )}
                </dd>
              </div>

              <div className="grid grid-cols-1 gap-2 px-6 py-4 sm:grid-cols-3">
                <dt className="flex items-center gap-2 font-medium text-slate-600">
                  <ShieldCheck className="h-4 w-4 text-slate-500" aria-hidden="true" />
                  Dominios Montados
                </dt>
                <dd className="flex flex-wrap gap-2 sm:col-span-2">
                  {health.domains.map((domain) => (
                    <code
                      key={domain}
                      className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-800"
                    >
                      {domain}
                    </code>
                  ))}
                </dd>
              </div>

              <div className="grid grid-cols-1 gap-2 px-6 py-4 sm:grid-cols-3">
                <dt className="font-medium text-slate-600">Entorno y Proveedor IA</dt>
                <dd className="text-slate-700 sm:col-span-2">
                  <span className="font-medium">{health.environment}</span> · LLM:{" "}
                  <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs">
                    {health.llm_provider} ({health.llm_model})
                  </code>{" "}
                  · DEMO_MODE:{" "}
                  <span className="font-medium">{health.demo_mode ? "activo" : "desactivado"}</span>
                </dd>
              </div>
            </dl>
          )}
        </section>
      </main>
    </div>
  );
}
