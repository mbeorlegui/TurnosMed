import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  Bot,
  CalendarCheck,
  Lock,
  MessageSquare,
  Moon,
  RefreshCw,
  RotateCcw,
  Send,
  ShieldAlert,
  Sun,
} from "lucide-react";

import { useTheme } from "../../context/ThemeContext";
import { apiWhatsAppGetSession, apiWhatsAppSendMessage } from "../../lib/api";
import { formatTimeAR } from "../../lib/format";
import type { ChatMessageEntry, WhatsAppOrchestratorResponse } from "../../types/api";

const QUICK_SCENARIOS = [
  "Hola",
  "28451990 María López",
  "Quiero sacar un turno",
  "Tengo fiebre y dolor fuerte en el pecho",
  "Quiero hablar con recepción",
];

interface ArchivedChatBlock {
  resetAt: string;
  patientName: string | null;
  messages: ChatMessageEntry[];
}

function normalizeMessage(entry: ChatMessageEntry | string): ChatMessageEntry {
  if (typeof entry === "string") {
    return { sender: "paciente", text: entry };
  }
  return entry;
}

function renderMessageBubble(
  m: ChatMessageEntry,
  idx: string | number,
  patientDisplayName: string | null
) {
  const rawSender = (m.sender ?? m.role ?? "").trim();
  const lower = rawSender.toLowerCase();
  const isPatient = lower === "paciente" || lower === "patient" || lower === "user";
  const isReception = lower.startsWith("recepcion") || lower === "reception";
  const receptionAuthor = rawSender.includes(":")
    ? rawSender.split(":").slice(1).join(":").trim()
    : "";
  const senderLabel = isPatient
    ? patientDisplayName
      ? `${patientDisplayName} (Paciente)`
      : "Vos (Paciente)"
    : isReception
      ? receptionAuthor
        ? `Recepción · ${receptionAuthor}`
        : "Recepción Humana"
      : "Asistente de Turnos";

  return (
    <div key={idx} className={`flex flex-col ${isPatient ? "items-end" : "items-start"}`}>
      <div
        className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-sm whitespace-pre-wrap break-words ${
          isPatient
            ? "bg-clinical-teal text-white dark:bg-teal-700"
            : isReception
              ? "border border-indigo-200 bg-indigo-50 text-indigo-950 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-100"
              : "border border-clinical-border bg-slate-50 text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
        }`}
      >
        <div
          className={`mb-0.5 text-[10px] font-semibold uppercase ${
            isPatient
              ? "text-teal-50"
              : isReception
                ? "text-indigo-800 dark:text-indigo-200"
                : "text-slate-600 dark:text-slate-300"
          }`}
        >
          {senderLabel}
        </div>
        {m.text}
      </div>
    </div>
  );
}

export function WhatsAppSimulatorPage() {
  const { isDark, toggleTheme } = useTheme();
  const [phone, setPhone] = useState("+5491155550101");
  const [input, setInput] = useState("");
  const [archivedBlocks, setArchivedBlocks] = useState<ArchivedChatBlock[]>([]);
  const [messages, setMessages] = useState<ChatMessageEntry[]>([]);
  const [patientDisplayName, setPatientDisplayName] = useState<string | null>(null);
  const [lastMeta, setLastMeta] = useState<WhatsAppOrchestratorResponse | null>(null);
  const [sending, setSending] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const syncSession = useCallback(async () => {
    if (!phone.trim()) return;
    setSyncing(true);
    setError(null);
    try {
      const session = await apiWhatsAppGetSession(phone.trim());
      setPatientDisplayName(session?.paciente_nombre ?? null);
      if (session?.resumen_contexto?.mensajes) {
        const rawList = session.resumen_contexto.mensajes as Array<ChatMessageEntry | string>;
        setMessages(rawList.map(normalizeMessage));
      } else {
        setMessages([]);
        setLastMeta(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo consultar la sesión activa.");
    } finally {
      setSyncing(false);
    }
  }, [phone]);

  useEffect(() => {
    void syncSession();
  }, [syncSession]);

  useEffect(() => {
    if (archivedBlocks.length === 0 && messages.length === 0 && !sending) return;
    bottomRef.current?.scrollIntoView?.({ behavior: "smooth" });
  }, [archivedBlocks, messages, sending]);

  const sendText = async (text: string, resetSession = false) => {
    const trimmed = text.trim();
    if (!trimmed && !resetSession) return;

    setSending(true);
    setError(null);
    if (resetSession) {
      if (messages.length > 0) {
        const resetTime = formatTimeAR(new Date().toISOString());
        setArchivedBlocks((prev) => [
          ...prev,
          {
            resetAt: resetTime,
            patientName: patientDisplayName,
            messages,
          },
        ]);
      }
      setMessages([]);
      setPatientDisplayName(null);
    } else {
      setMessages((prev) => [...prev, { sender: "paciente", text: trimmed }]);
      setInput("");
    }

    try {
      const res = await apiWhatsAppSendMessage({
        telefono_whatsapp: phone.trim(),
        mensaje: trimmed || "Hola",
        reset_session: resetSession,
      });
      setLastMeta(res);
      if (res.paciente_nombre) {
        setPatientDisplayName(res.paciente_nombre);
      }
      const session = await apiWhatsAppGetSession(phone.trim());
      if (session?.paciente_nombre) {
        setPatientDisplayName(session.paciente_nombre);
      }
      if (session?.resumen_contexto?.mensajes) {
        const rawList = session.resumen_contexto.mensajes as Array<ChatMessageEntry | string>;
        setMessages(rawList.map(normalizeMessage));
      } else {
        setMessages((prev) => [...prev, { sender: "bot", text: res.respuesta }]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo contactar al orquestador de WhatsApp.");
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void sendText(input, false);
  };

  const hasAnyMessages = archivedBlocks.length > 0 || messages.length > 0;

  return (
    <div className="flex min-h-screen flex-col bg-clinical-surface text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="border-b border-slate-800 bg-clinical-navy text-white dark:bg-slate-900">
        <div className="mx-auto flex h-14 max-w-5xl items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-clinical-teal text-xs font-bold text-white">
              TM
            </div>
            <span className="truncate text-sm font-semibold">
              TurnosMed<span className="hidden sm:inline"> · Simulador WhatsApp Híbrido</span>
            </span>
          </div>

          <nav className="flex shrink-0 items-center gap-2 text-xs sm:text-sm" aria-label="Navegación pública">
            <Link
              to="/reservar"
              aria-label="Abrir Portal Web"
              className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-md border border-slate-700 px-2.5 py-1.5 font-medium text-slate-200 hover:bg-slate-800 sm:px-3"
            >
              <CalendarCheck className="h-3.5 w-3.5 text-teal-300" aria-hidden="true" />
              <span className="hidden sm:inline">Portal Web</span>
            </Link>
            <Link
              to="/login"
              className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-md bg-slate-800 px-2.5 py-1.5 font-medium text-slate-100 hover:bg-slate-700 sm:px-3"
            >
              <Lock className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Personal</span>
            </Link>
            <button
              type="button"
              onClick={toggleTheme}
              aria-pressed={isDark}
              aria-label={isDark ? "Cambiar a modo claro" : "Cambiar a modo nocturno"}
              className="inline-flex items-center justify-center rounded-md border border-slate-700 bg-slate-800/80 p-1.5 text-slate-100 hover:bg-slate-700"
            >
              {isDark ? (
                <Sun className="h-4 w-4 text-amber-300" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4 text-teal-300" aria-hidden="true" />
              )}
            </button>
          </nav>
        </div>
      </header>

      <main className="mx-auto grid w-full max-w-5xl flex-1 gap-5 px-4 py-6 sm:px-6 lg:grid-cols-12">
        {/* Chat Column */}
        <section className="flex flex-col overflow-hidden rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-clinical-border bg-slate-50 px-4 py-3 dark:border-slate-800 dark:bg-slate-950/60">
            <div className="flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
              <h1 className="text-sm font-bold text-slate-900 dark:text-slate-50">
                Asistente WhatsApp TurnosMed
              </h1>
            </div>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={syncing}
                onClick={() => void syncSession()}
                className="inline-flex items-center gap-1 rounded-md border border-clinical-border bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
              >
                <RefreshCw className={`h-3 w-3 ${syncing ? "animate-spin" : ""}`} aria-hidden="true" />
                Sincronizar
              </button>
              <button
                type="button"
                disabled={sending}
                onClick={() => void sendText("Hola", true)}
                className="inline-flex items-center gap-1 rounded-md border border-clinical-border bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
              >
                <RotateCcw className="h-3 w-3" aria-hidden="true" />
                Reiniciar
              </button>
            </div>
          </div>

          {/* Live Orchestrator Telemetry Bar */}
          {lastMeta && (
            <div className="flex flex-wrap items-center gap-2 border-b border-clinical-border bg-teal-50/40 px-4 py-2 text-[11px] dark:border-slate-800 dark:bg-teal-950/20">
              <span className="inline-flex items-center gap-1 rounded bg-white px-2 py-0.5 font-semibold text-slate-800 ring-1 ring-inset ring-slate-200 dark:bg-slate-900 dark:text-slate-200 dark:ring-slate-700">
                <Bot className="h-3 w-3 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                Motor: {lastMeta.motor_configurado}
              </span>
              <span className="rounded bg-white px-2 py-0.5 font-medium text-slate-700 ring-1 ring-inset ring-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-700">
                Modo: {lastMeta.modo_operacion}
              </span>
              <span className="rounded bg-white px-2 py-0.5 font-medium text-slate-700 ring-1 ring-inset ring-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-700">
                Sesión: {lastMeta.modo_actual}
              </span>
              {lastMeta.guardrail_triggered && (
                <span className="inline-flex items-center gap-1 rounded bg-red-100 px-2 py-0.5 font-bold text-red-900 dark:bg-red-950 dark:text-red-200">
                  <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                  Guardarraíl RN-04 Activado
                </span>
              )}
              {lastMeta.fallback_triggered && (
                <span className="rounded bg-amber-100 px-2 py-0.5 font-semibold text-amber-900 dark:bg-amber-950 dark:text-amber-200">
                  Fallback a Reglas
                </span>
              )}
              {lastMeta.llm_usage && (
                <span className="font-mono tabular-nums text-slate-500">
                  IA: {String(lastMeta.llm_usage.total_tokens ?? 0)} tokens ·{" "}
                  {String(lastMeta.llm_usage.latency_ms ?? 0)} ms
                </span>
              )}
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="mx-4 mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-clinical-danger-soft px-3.5 py-2.5 text-xs text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {/* Message Feed with Reset Dividers */}
          <div className="h-[460px] space-y-3 overflow-y-auto p-4">
            {!hasAnyMessages ? (
              <div className="flex h-full flex-col items-center justify-center py-12 text-center">
                <MessageSquare className="h-8 w-8 text-slate-300 dark:text-slate-700" aria-hidden="true" />
                <p className="mt-2 text-sm font-semibold text-slate-700 dark:text-slate-200">
                  Escribí "Hola" para iniciar la conversación
                </p>
                <p className="mt-1 max-w-sm text-xs text-slate-500 dark:text-slate-400">
                  Conectado en tiempo real al orquestador backend: refleja instantáneamente el modo (Reglas/LLM) configurado por el Administrador.
                </p>
              </div>
            ) : (
              <>
                {archivedBlocks.map((block, bIdx) => (
                  <div key={`arch-${bIdx}`} className="space-y-3">
                    {block.messages.map((m, mIdx) =>
                      renderMessageBubble(m, `arch-${bIdx}-${mIdx}`, block.patientName)
                    )}
                    <div
                      role="separator"
                      aria-label={`Conversación reiniciada a las ${block.resetAt}`}
                      className="flex items-center gap-3 py-2"
                    >
                      <div className="h-px flex-1 bg-slate-200 dark:bg-slate-700" />
                      <span className="inline-flex items-center gap-1.5 rounded-full border border-clinical-border bg-slate-100 px-3 py-0.5 text-[11px] font-semibold tabular-nums text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                        <RotateCcw
                          className="h-3 w-3 text-clinical-teal dark:text-teal-400"
                          aria-hidden="true"
                        />
                        Conversación reiniciada · {block.resetAt}
                      </span>
                      <div className="h-px flex-1 bg-slate-200 dark:bg-slate-700" />
                    </div>
                  </div>
                ))}

                {messages.map((m, idx) =>
                  renderMessageBubble(m, `cur-${idx}`, patientDisplayName)
                )}
              </>
            )}

            {sending && (
              <div className="flex items-start">
                <div className="rounded-2xl border border-clinical-border bg-slate-50 px-4 py-2.5 text-xs text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  Procesando respuesta del orquestador...
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {/* Quick Options returned by Orchestrator */}
          {lastMeta && lastMeta.quick_options.length > 0 && (
            <div className="flex flex-wrap gap-1.5 border-t border-clinical-border bg-slate-50/70 px-4 py-2 dark:border-slate-800 dark:bg-slate-950/30">
              {lastMeta.quick_options.map((opt) => (
                <button
                  key={opt}
                  type="button"
                  disabled={sending}
                  onClick={() => void sendText(opt, false)}
                  className="rounded-full border border-clinical-teal/40 bg-white px-3 py-1 text-xs font-medium text-clinical-teal hover:bg-teal-50 disabled:opacity-50 dark:border-teal-700 dark:bg-slate-900 dark:text-teal-300"
                >
                  {opt}
                </button>
              ))}
            </div>
          )}

          {/* Composer */}
          <form
            onSubmit={handleSubmit}
            className="flex gap-2 border-t border-clinical-border p-3 dark:border-slate-800"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Escribí un mensaje como paciente..."
              disabled={sending}
              className="flex-1 rounded-lg border border-clinical-border bg-white px-3.5 py-2 text-sm text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-clinical-teal px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-700"
            >
              <Send className="h-4 w-4" aria-hidden="true" />
              Enviar
            </button>
          </form>
        </section>

        {/* Simulator Controls & Quick Test Prompts */}
        <aside className="space-y-4 lg:col-span-4">
          <div className="rounded-xl border border-clinical-border bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
              Identidad Simulada
            </h2>
            <div className="mt-3">
              <label htmlFor="wa-phone" className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Número WhatsApp del paciente
              </label>
              <input
                id="wa-phone"
                type="tel"
                value={phone}
                onChange={(e) => {
                  setArchivedBlocks([]);
                  setMessages([]);
                  setPatientDisplayName(null);
                  setLastMeta(null);
                  setError(null);
                  setPhone(e.target.value);
                }}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 font-mono text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
              Si Recepción responde desde la Bandeja Handoff, presioná <strong>Sincronizar</strong> para ver su mensaje aquí.
            </p>
          </div>

          <div className="rounded-xl border border-clinical-border bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
              Mensajes Rápidos de Prueba
            </h2>
            <div className="mt-3 flex flex-col gap-2">
              {QUICK_SCENARIOS.map((msg) => (
                <button
                  key={msg}
                  type="button"
                  disabled={sending}
                  onClick={() => void sendText(msg, false)}
                  className="rounded-lg border border-clinical-border px-3 py-2 text-left text-xs font-medium text-slate-700 transition hover:border-clinical-teal hover:bg-teal-50/50 disabled:opacity-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-teal-950/40"
                >
                  {msg}
                </button>
              ))}
            </div>
          </div>
        </aside>
      </main>
    </div>
  );
}
