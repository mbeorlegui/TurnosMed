import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  MessageSquareWarning,
  RefreshCw,
  Send,
  UserCheck,
} from "lucide-react";

import { PanelSkeleton } from "../../components/Skeleton";
import { TicketStatusPill } from "../../components/StatusPill";
import { useAuth } from "../../context/AuthContext";
import {
  apiListHandoffTickets,
  apiReplyHandoffTicket,
  apiResolveHandoffTicket,
  apiTakeHandoffTicket,
} from "../../lib/api";
import { formatDateTimeAR } from "../../lib/format";
import type { HandoffTicketResponse } from "../../types/api";

interface HandoffInboxViewProps {
  onPendingCountChange?: (count: number) => void;
}

export function HandoffInboxView({ onPendingCountChange }: HandoffInboxViewProps) {
  const { token } = useAuth();
  const [tickets, setTickets] = useState<HandoffTicketResponse[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [replyText, setReplyText] = useState("");
  const [resolveNote, setResolveNote] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadTickets = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const list = await apiListHandoffTickets(token, statusFilter || undefined);
      setTickets(list);
      const pending = list.filter((t) => t.estado_ticket === "ABIERTO" || t.estado_ticket === "EN_ATENCION").length;
      if (!statusFilter) onPendingCountChange?.(pending);
      if (list.length > 0 && (!selectedId || !list.some((t) => t.id_sesion === selectedId))) {
        setSelectedId(list[0].id_sesion);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cargar la bandeja de derivaciones WhatsApp.");
    } finally {
      setLoading(false);
    }
  }, [token, statusFilter, selectedId, onPendingCountChange]);

  useEffect(() => {
    void loadTickets();
  }, [loadTickets]);

  const activeTicket = tickets.find((t) => t.id_sesion === selectedId) ?? null;

  const handleTake = async (sessionId: string) => {
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await apiTakeHandoffTicket(token, sessionId);
      setTickets((prev) => prev.map((t) => (t.id_sesion === updated.id_sesion ? updated : t)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo tomar el caso.");
    } finally {
      setBusy(false);
    }
  };

  const handleReply = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !activeTicket || !replyText.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await apiReplyHandoffTicket(token, activeTicket.id_sesion, replyText.trim());
      setTickets((prev) => prev.map((t) => (t.id_sesion === updated.id_sesion ? updated : t)));
      setReplyText("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo enviar la respuesta.");
    } finally {
      setBusy(false);
    }
  };

  const handleResolve = async () => {
    if (!token || !activeTicket) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await apiResolveHandoffTicket(
        token,
        activeTicket.id_sesion,
        resolveNote.trim() || "Caso resuelto por Recepción."
      );
      setTickets((prev) => prev.map((t) => (t.id_sesion === updated.id_sesion ? updated : t)));
      setResolveNote("");
      await loadTickets();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cerrar el ticket.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-[1400px] space-y-5 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-clinical-border pb-4 dark:border-slate-800">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-50">
            Derivaciones WhatsApp (Bandeja Handoff)
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            Casos transferidos desde el bot con ficha del paciente e historial de chat pre-cargados (CA-02 / RN-06).
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            aria-label="Filtrar estado de ticket"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-clinical-border bg-white px-3 py-1.5 text-xs font-medium text-slate-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          >
            <option value="">Todos los estados</option>
            <option value="ABIERTO">Pendientes (Abiertos)</option>
            <option value="EN_ATENCION">En atención</option>
            <option value="RESUELTO">Resueltos</option>
          </select>
          <button
            type="button"
            onClick={() => void loadTickets()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-clinical-border bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
            Actualizar
          </button>
        </div>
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

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Ticket List */}
        <section className="overflow-hidden rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-5">
          <div className="border-b border-clinical-border px-4 py-3 text-xs font-semibold uppercase tracking-wide text-slate-600 dark:border-slate-800 dark:text-slate-400">
            Tickets ({tickets.length})
          </div>

          {loading ? (
            <PanelSkeleton lines={5} />
          ) : tickets.length === 0 ? (
            <div className="p-8 text-center">
              <MessageSquareWarning className="mx-auto h-7 w-7 text-slate-400" aria-hidden="true" />
              <p className="mt-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
                Sin derivaciones pendientes
              </p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Cuando un paciente solicite ayuda humana, reporte síntomas o intente cancelar con &lt; 24h aparecerá aquí.
              </p>
            </div>
          ) : (
            <ul className="max-h-[640px] divide-y divide-clinical-border overflow-y-auto dark:divide-slate-800">
              {tickets.map((t) => {
                const selected = t.id_sesion === selectedId;
                return (
                  <li key={t.id_sesion}>
                    <button
                      type="button"
                      onClick={() => setSelectedId(t.id_sesion)}
                      className={`w-full px-4 py-3.5 text-left transition ${
                        selected
                          ? "bg-teal-50/70 dark:bg-teal-950/40"
                          : "hover:bg-slate-50 dark:hover:bg-slate-800/40"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
                            {t.paciente_nombre ?? "Paciente sin alta"}
                          </div>
                          <div className="font-mono text-xs tabular-nums text-slate-500 dark:text-slate-400">
                            {t.paciente_dni ? `DNI ${t.paciente_dni} · ` : ""}
                            {t.telefono_whatsapp}
                          </div>
                        </div>
                        <TicketStatusPill estado={t.estado_ticket} />
                      </div>

                      {t.es_alerta_cancelacion_tardia && (
                        <div className="mt-2 inline-flex items-center gap-1 rounded-md border border-amber-300 bg-clinical-amber-soft px-2 py-0.5 text-[11px] font-semibold text-clinical-amber dark:border-amber-700 dark:bg-amber-950/60 dark:text-amber-200">
                          <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                          Alerta Cancelación &lt; 24h (RN-06)
                        </div>
                      )}

                      <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
                        <span className="truncate">
                          {String(t.resumen_contexto?.motivo_handoff ?? t.resumen_contexto?.motivo ?? t.modo_actual)}
                        </span>
                        <span className="shrink-0 tabular-nums">{formatDateTimeAR(t.updated_at)}</span>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        {/* Conversation & Context Detail */}
        <section className="flex flex-col overflow-hidden rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-7">
          {!activeTicket ? (
            <div className="flex flex-1 items-center justify-center p-10 text-sm text-slate-500">
              Seleccioná un ticket de la lista para ver el historial y responder al paciente.
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-clinical-border bg-slate-50/80 px-5 py-4 dark:border-slate-800 dark:bg-slate-950/50">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-base font-bold text-slate-900 dark:text-slate-50">
                      {activeTicket.paciente_nombre ?? "Paciente en identificación"}
                    </h2>
                    <TicketStatusPill estado={activeTicket.estado_ticket} />
                    {activeTicket.es_alerta_cancelacion_tardia && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-semibold text-red-900 dark:bg-red-950 dark:text-red-200">
                        <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                        &lt; 24h RN-06
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">
                    DNI: <span className="font-mono tabular-nums">{activeTicket.paciente_dni ?? "No informado"}</span> ·
                    WhatsApp: <span className="font-mono tabular-nums">{activeTicket.telefono_whatsapp}</span>
                    {activeTicket.recepcionista_nombre && ` · Atiende: ${activeTicket.recepcionista_nombre}`}
                  </p>
                </div>

                {activeTicket.estado_ticket === "ABIERTO" && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleTake(activeTicket.id_sesion)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-clinical-teal px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-600"
                  >
                    <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    Tomar Caso
                  </button>
                )}
              </div>

              {/* Chat transcript */}
              <div className="flex-1 space-y-3 overflow-y-auto p-5 max-h-[420px]">
                {(activeTicket.resumen_contexto?.mensajes ?? []).length === 0 ? (
                  <p className="text-center text-xs text-slate-500">
                    Sin mensajes registrados todavía en el contexto de la sesión.
                  </p>
                ) : (
                  (activeTicket.resumen_contexto?.mensajes ?? []).map((m, idx) => {
                    const rawSender = (m.sender ?? m.role ?? "").trim();
                    const lower = rawSender.toLowerCase();
                    const isPatient = lower === "paciente" || lower === "patient" || lower === "user";
                    const isReception = lower.startsWith("recepcion") || lower === "reception";
                    const receptionAuthor = rawSender.includes(":")
                      ? rawSender.split(":").slice(1).join(":").trim()
                      : "";
                    const senderLabel = isPatient
                      ? activeTicket.paciente_nombre ?? "Paciente"
                      : isReception
                        ? receptionAuthor
                          ? `Recepción · ${receptionAuthor}`
                          : "Recepción"
                        : "Asistente de Turnos";

                    return (
                      <div
                        key={idx}
                        className={`flex flex-col ${isPatient ? "items-start" : "items-end"}`}
                      >
                        <div
                          className={`max-w-[85%] rounded-xl px-3.5 py-2.5 text-sm whitespace-pre-wrap ${
                            isPatient
                              ? "border border-clinical-border bg-slate-50 text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                              : isReception
                                ? "bg-clinical-teal text-white dark:bg-teal-700"
                                : "border border-teal-200 bg-teal-50 text-slate-900 dark:border-teal-800 dark:bg-teal-950/60 dark:text-slate-100"
                          }`}
                        >
                          <div className="mb-1 text-[10px] font-semibold uppercase opacity-80">
                            {senderLabel}
                          </div>
                          {m.text}
                        </div>
                      </div>
                    );
                  })
                )}
              </div>

              {/* Reply & Resolve Footer */}
              {activeTicket.estado_ticket !== "RESUELTO" && (
                <div className="space-y-3 border-t border-clinical-border bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/40">
                  <form onSubmit={(e) => void handleReply(e)} className="flex gap-2">
                    <input
                      type="text"
                      value={replyText}
                      onChange={(e) => setReplyText(e.target.value)}
                      placeholder="Escribí una respuesta al paciente por WhatsApp..."
                      className="flex-1 rounded-lg border border-clinical-border bg-white px-3.5 py-2 text-sm text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                    />
                    <button
                      type="submit"
                      disabled={busy || !replyText.trim()}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-clinical-teal px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-600"
                    >
                      <Send className="h-4 w-4" aria-hidden="true" />
                      Enviar
                    </button>
                  </form>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <input
                      type="text"
                      value={resolveNote}
                      onChange={(e) => setResolveNote(e.target.value)}
                      placeholder="Nota de cierre (opcional, ej. Turno reprogramado)"
                      className="flex-1 min-w-[200px] rounded-md border border-clinical-border bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                    />
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleResolve()}
                      className="inline-flex items-center gap-1.5 rounded-md border border-teal-600 px-3 py-1.5 text-xs font-semibold text-clinical-teal hover:bg-teal-50 disabled:opacity-50 dark:border-teal-500 dark:text-teal-300 dark:hover:bg-teal-950"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Resolver Caso
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
