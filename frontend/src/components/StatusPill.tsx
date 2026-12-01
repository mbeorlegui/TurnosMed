import type { EstadoTicketWA, EstadoTurno, SeveridadAlergia } from "../types/api";

const TURNO_LABELS: Record<EstadoTurno, string> = {
  SOLICITADO: "Hold 5 min",
  RESERVADO: "Reservado",
  CONFIRMADO: "Confirmado",
  EN_SALA_DE_ESPERA: "En Sala de Espera",
  EN_ATENCION: "En Atención",
  FINALIZADO: "Finalizado",
  CANCELADO: "Cancelado",
  REPROGRAMACION_PENDIENTE: "Reprogramación Pendiente",
  AUSENTE: "Ausente",
};

const TURNO_STYLES: Record<EstadoTurno, string> = {
  SOLICITADO:
    "bg-amber-50 text-amber-800 ring-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:ring-amber-800",
  RESERVADO:
    "bg-slate-100 text-slate-700 ring-slate-200 dark:bg-slate-800 dark:text-slate-200 dark:ring-slate-700",
  CONFIRMADO:
    "bg-teal-50 text-teal-800 ring-teal-200 dark:bg-teal-950/70 dark:text-teal-200 dark:ring-teal-800",
  EN_SALA_DE_ESPERA:
    "bg-sky-50 text-sky-800 ring-sky-200 dark:bg-sky-950/70 dark:text-sky-200 dark:ring-sky-800",
  EN_ATENCION:
    "bg-indigo-50 text-indigo-800 ring-indigo-200 dark:bg-indigo-950/70 dark:text-indigo-200 dark:ring-indigo-800",
  FINALIZADO:
    "bg-emerald-50 text-emerald-800 ring-emerald-200 dark:bg-emerald-950/70 dark:text-emerald-200 dark:ring-emerald-800",
  CANCELADO:
    "bg-slate-100 text-slate-500 ring-slate-200 dark:bg-slate-800/80 dark:text-slate-400 dark:ring-slate-700",
  REPROGRAMACION_PENDIENTE:
    "bg-red-50 text-red-800 ring-red-200 dark:bg-red-950/70 dark:text-red-200 dark:ring-red-800",
  AUSENTE:
    "bg-orange-50 text-orange-800 ring-orange-200 dark:bg-orange-950/60 dark:text-orange-200 dark:ring-orange-800",
};

export function TurnoStatusPill({ estado }: { estado: EstadoTurno }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${TURNO_STYLES[estado]}`}
    >
      {TURNO_LABELS[estado]}
    </span>
  );
}

const TICKET_STYLES: Record<EstadoTicketWA, string> = {
  ABIERTO:
    "bg-amber-50 text-amber-800 ring-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:ring-amber-800",
  EN_ATENCION:
    "bg-sky-50 text-sky-800 ring-sky-200 dark:bg-sky-950/70 dark:text-sky-200 dark:ring-sky-800",
  RESUELTO:
    "bg-teal-50 text-teal-800 ring-teal-200 dark:bg-teal-950/70 dark:text-teal-200 dark:ring-teal-800",
  EXPIRADO:
    "bg-slate-100 text-slate-500 ring-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:ring-slate-700",
};

export function TicketStatusPill({ estado }: { estado: EstadoTicketWA }) {
  const labels: Record<EstadoTicketWA, string> = {
    ABIERTO: "Pendiente",
    EN_ATENCION: "En atención",
    RESUELTO: "Resuelto",
    EXPIRADO: "Expirado",
  };
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${TICKET_STYLES[estado]}`}
    >
      {labels[estado]}
    </span>
  );
}

export function SeverityPill({ severidad }: { severidad: SeveridadAlergia }) {
  const styles: Record<SeveridadAlergia, string> = {
    LEVE: "bg-slate-100 text-slate-700 ring-slate-200 dark:bg-slate-800 dark:text-slate-200 dark:ring-slate-700",
    MODERADA:
      "bg-amber-50 text-amber-800 ring-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:ring-amber-800",
    GRAVE_ANAFILAXIA:
      "bg-red-100 text-red-900 ring-red-300 dark:bg-red-950 dark:text-red-200 dark:ring-red-700",
  };
  const labels: Record<SeveridadAlergia, string> = {
    LEVE: "Leve",
    MODERADA: "Moderada",
    GRAVE_ANAFILAXIA: "Grave / Anafilaxia",
  };
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${styles[severidad]}`}
    >
      {labels[severidad]}
    </span>
  );
}
