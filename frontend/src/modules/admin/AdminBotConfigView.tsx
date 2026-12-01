import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertCircle, Bot, CheckCircle2, Save, ShieldCheck } from "lucide-react";

import { PanelSkeleton } from "../../components/Skeleton";
import { useAuth } from "../../context/AuthContext";
import { apiAdminGetParameters, apiAdminUpdateParameters } from "../../lib/api";
import type { ModoWhatsApp, MotorBot, ParametrosResponse } from "../../types/api";

export function AdminBotConfigView() {
  const { token } = useAuth();
  const [params, setParams] = useState<ParametrosResponse | null>(null);
  const [motorBot, setMotorBot] = useState<MotorBot>("REGLAS");
  const [modoWA, setModoWA] = useState<ModoWhatsApp>("HIBRIDO");
  const [cancelAmount, setCancelAmount] = useState(24);
  const [cancelUnit, setCancelUnit] = useState<"HORAS" | "DIAS">("HORAS");
  const [reminderHours, setReminderHours] = useState(48);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const loadParams = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const p = await apiAdminGetParameters(token);
      setParams(p);
      setMotorBot(p.motor_bot);
      setModoWA(p.modo_whatsapp);
      if (p.horas_limite_cancelacion_bot >= 24 && p.horas_limite_cancelacion_bot % 24 === 0 && p.horas_limite_cancelacion_bot > 24) {
        setCancelUnit("DIAS");
        setCancelAmount(p.horas_limite_cancelacion_bot / 24);
      } else {
        setCancelUnit("HORAS");
        setCancelAmount(p.horas_limite_cancelacion_bot);
      }
      setReminderHours(p.horas_recordatorio_wa);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron cargar los parámetros del bot.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadParams();
  }, [loadParams]);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    const cancelHours = cancelUnit === "DIAS" ? cancelAmount * 24 : cancelAmount;
    setSaving(true);
    setError(null);
    setSavedNotice(null);
    try {
      const updated = await apiAdminUpdateParameters(token, {
        motor_bot: motorBot,
        modo_whatsapp: modoWA,
        horas_limite_cancelacion_bot: cancelHours,
        horas_recordatorio_wa: reminderHours,
      });
      setParams(updated);
      setSavedNotice(
        `Cambios aplicados en tiempo real: Motor ${updated.motor_bot} · Modo ${updated.modo_whatsapp} · Ventana RN-06: ${updated.horas_limite_cancelacion_bot} hs.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron guardar los parámetros.");
    } finally {
      setSaving(false);
    }
  };

  if (loading || !params) {
    return (
      <div className="mx-auto max-w-4xl p-6">
        <PanelSkeleton lines={6} />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-5 p-4 sm:p-6">
      <div className="border-b border-clinical-border pb-4 dark:border-slate-800">
        <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-50">
          Configuración Bot WhatsApp (LLM / Reglas) y Reglas Operativas
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
          Conmutación en tiempo real del orquestador WhatsApp, ventana de cancelación RN-06 y recordatorios RF-04.
        </p>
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

      {savedNotice && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-lg border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-900 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-200"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{savedNotice}</span>
        </div>
      )}

      <form
        onSubmit={(e) => void handleSave(e)}
        className="space-y-6 rounded-xl border border-clinical-border bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900"
      >
        {/* Motor Selector */}
        <div>
          <label className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">
            <Bot className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
            Motor del Asistente Conversacional
          </label>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            El motor LLM aplica guardarraíl clínico RN-04 (sin acceso a HCE) y fallback automático a Reglas si hay timeout.
          </p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {(
              [
                [
                  "REGLAS",
                  "Motor por Reglas / Menú Guiado",
                  "Flujo determinístico por opciones numéricas, latencia mínima y costo cero.",
                ],
                [
                  "LLM",
                  "Asistente IA Conversacional (Groq / Ollama)",
                  "Lenguaje natural con delimitación OWASP LLM01 y guardarraíl estricto RN-04.",
                ],
              ] as [MotorBot, string, string][]
            ).map(([val, title, desc]) => (
              <button
                key={val}
                type="button"
                onClick={() => setMotorBot(val)}
                className={`rounded-lg border p-4 text-left transition ${
                  motorBot === val
                    ? "border-clinical-teal bg-teal-50/70 ring-1 ring-clinical-teal dark:border-teal-500 dark:bg-teal-950/40"
                    : "border-clinical-border hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800/50"
                }`}
              >
                <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</div>
                <div className="mt-1 text-xs text-slate-600 dark:text-slate-300">{desc}</div>
              </button>
            ))}
          </div>
        </div>

        {/* Operation Mode */}
        <div className="border-t border-clinical-border pt-5 dark:border-slate-800">
          <label className="block text-sm font-semibold text-slate-900 dark:text-slate-100">
            Modo de Operación WhatsApp
          </label>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            {(
              [
                ["AUTOGESTION", "Autogestión", "El bot resuelve reservas, consultas y cancelaciones."],
                ["HIBRIDO", "Híbrido (Recomendado)", "Bot + derivación automática a Recepción ante excepciones."],
                ["RECEPCION", "Solo Recepción", "Deriva toda conversación directamente a la bandeja humana."],
              ] as [ModoWhatsApp, string, string][]
            ).map(([val, title, desc]) => (
              <button
                key={val}
                type="button"
                onClick={() => setModoWA(val)}
                className={`rounded-lg border p-3.5 text-left transition ${
                  modoWA === val
                    ? "border-clinical-teal bg-teal-50/70 ring-1 ring-clinical-teal dark:border-teal-500 dark:bg-teal-950/40"
                    : "border-clinical-border hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800/50"
                }`}
              >
                <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</div>
                <div className="mt-1 text-xs text-slate-600 dark:text-slate-300">{desc}</div>
              </button>
            ))}
          </div>
        </div>

        {/* RN-06 & RF-04 Windows */}
        <div className="grid gap-5 border-t border-clinical-border pt-5 dark:border-slate-800 sm:grid-cols-2">
          <div>
            <label htmlFor="rn06-val" className="block text-sm font-semibold text-slate-900 dark:text-slate-100">
              Ventana Límite de Cancelación Automática (RN-06)
            </label>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Cancelaciones dentro de este umbral bloquean baja automática y derivan a Recepción.
            </p>
            <div className="mt-2.5 flex gap-2">
              <input
                id="rn06-val"
                type="number"
                min={0}
                max={cancelUnit === "DIAS" ? 30 : 720}
                required
                value={cancelAmount}
                onChange={(e) => setCancelAmount(Math.max(0, Number(e.target.value)))}
                className="w-28 rounded-lg border border-clinical-border bg-white px-3 py-2 text-sm font-semibold tabular-nums dark:border-slate-700 dark:bg-slate-950"
              />
              <select
                aria-label="Unidad ventana RN-06"
                value={cancelUnit}
                onChange={(e) => setCancelUnit(e.target.value as "HORAS" | "DIAS")}
                className="rounded-lg border border-clinical-border bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="HORAS">Horas</option>
                <option value="DIAS">Días</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="rf04-val" className="block text-sm font-semibold text-slate-900 dark:text-slate-100">
              Anticipación de Recordatorio WhatsApp (RF-04)
            </label>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Horas previas al turno para envío de recordatorio automático idempotente.
            </p>
            <div className="mt-2.5 flex items-center gap-2">
              <input
                id="rf04-val"
                type="number"
                min={1}
                max={168}
                required
                value={reminderHours}
                onChange={(e) => setReminderHours(Math.max(1, Number(e.target.value)))}
                className="w-28 rounded-lg border border-clinical-border bg-white px-3 py-2 text-sm font-semibold tabular-nums dark:border-slate-700 dark:bg-slate-950"
              />
              <span className="text-sm font-medium text-slate-600 dark:text-slate-300">Horas</span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-clinical-border pt-4 dark:border-slate-800">
          <div className="inline-flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
            <ShieldCheck className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
            Guardarraíl RN-04 activo: el asistente nunca accede a la HCE.
          </div>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-lg bg-clinical-teal px-5 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-600 dark:hover:bg-teal-500"
          >
            <Save className="h-4 w-4" aria-hidden="true" />
            {saving ? "Guardando..." : "Guardar Cambios"}
          </button>
        </div>
      </form>
    </div>
  );
}
