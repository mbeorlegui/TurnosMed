import { useCallback, useEffect, useState, type ChangeEvent } from "react";
import { createPortal } from "react-dom";
import { AlertCircle, ExternalLink, FileText, Paperclip, ShieldCheck, Upload, X } from "lucide-react";

import { useAuth } from "../../context/AuthContext";
import {
  apiGetAttachmentSignedUrl,
  apiListPatientAttachments,
  apiUploadAttachment,
} from "../../lib/api";
import { formatBytes, formatDateTimeAR, validateAttachmentFile } from "../../lib/format";
import type { DocumentoAdjuntoResponse } from "../../types/api";
import { PanelSkeleton } from "../../components/Skeleton";

interface AdminAttachmentsDrawerProps {
  patientId: string;
  patientName: string;
  turnoId?: string | null;
  onClose: () => void;
}

export function AdminAttachmentsDrawer({
  patientId,
  patientName,
  turnoId,
  onClose,
}: AdminAttachmentsDrawerProps) {
  const { token } = useAuth();
  const [docs, setDocs] = useState<DocumentoAdjuntoResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [openingId, setOpeningId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadDocs = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const list = await apiListPatientAttachments(token, patientId, "ADMINISTRATIVO");
      setDocs(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron cargar los adjuntos administrativos.");
    } finally {
      setLoading(false);
    }
  }, [token, patientId]);

  useEffect(() => {
    void loadDocs();
  }, [loadDocs]);

  const handleUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file || !token) return;

    const validationErr = validateAttachmentFile(file);
    if (validationErr) {
      setError(validationErr);
      return;
    }

    setUploading(true);
    setError(null);
    try {
      await apiUploadAttachment(token, patientId, {
        file,
        categoria: "ADMINISTRATIVO",
        idTurno: turnoId ?? null,
      });
      await loadDocs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo subir el archivo.");
    } finally {
      setUploading(false);
    }
  };

  const handleOpenSigned = async (docId: string) => {
    if (!token) return;
    setOpeningId(docId);
    setError(null);
    try {
      const res = await apiGetAttachmentSignedUrl(token, docId);
      window.open(res.signed_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo generar el enlace temporal de descarga.");
    } finally {
      setOpeningId(null);
    }
  };

  const drawerContent = (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="admin-att-title"
      className="fixed inset-0 z-50 flex justify-end"
    >
      {/* Full-viewport dimmed backdrop (high contrast in both Light & Dark mode) */}
      <div
        onClick={onClose}
        aria-hidden="true"
        className="fixed inset-0 bg-black/70 backdrop-blur-[2px] transition-opacity"
      />

      {/* Full-height right slide-over panel spanning 100dvh from top edge to bottom edge */}
      <aside className="relative z-10 flex h-dvh w-full max-w-md flex-col border-l border-slate-300 bg-white shadow-2xl dark:border-slate-700 dark:bg-slate-900">
        <div className="flex shrink-0 items-center justify-between border-b border-clinical-border bg-slate-50/80 px-5 py-4 dark:border-slate-800 dark:bg-slate-950/60">
          <div className="min-w-0">
            <h2
              id="admin-att-title"
              className="truncate text-base font-semibold text-slate-900 dark:text-slate-50"
            >
              Adjuntos Administrativos
            </h2>
            <p className="truncate text-xs text-slate-500 dark:text-slate-400">
              {patientName} · Órdenes y carnets (RN-05)
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Cerrar panel de adjuntos"
            className="rounded-md p-1.5 text-slate-500 hover:bg-slate-200/70 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto p-5">
          {error && (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2 rounded-lg border border-red-200 bg-clinical-danger-soft px-3.5 py-2.5 text-xs text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-clinical-teal/60 bg-teal-50/60 px-4 py-3 text-sm font-medium text-clinical-teal transition hover:bg-teal-100/70 dark:border-teal-600 dark:bg-teal-950/40 dark:text-teal-300 dark:hover:bg-teal-950/70">
            <Upload className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{uploading ? "Subiendo documento..." : "Subir orden o carnet (JPG, PNG, PDF ≤ 10 MB)"}</span>
            <input
              type="file"
              accept="image/jpeg,image/png,application/pdf"
              disabled={uploading}
              onChange={(e) => void handleUpload(e)}
              className="sr-only"
            />
          </label>

          <div className="mt-5">
            {loading ? (
              <PanelSkeleton lines={3} />
            ) : docs.length === 0 ? (
              <div className="rounded-lg border border-clinical-border bg-slate-50 p-6 text-center dark:border-slate-800 dark:bg-slate-950/60">
                <Paperclip className="mx-auto h-6 w-6 text-slate-400" aria-hidden="true" />
                <p className="mt-2 text-sm font-medium text-slate-700 dark:text-slate-200">
                  Sin adjuntos administrativos
                </p>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  Los estudios clínicos privados solo son accesibles desde la HCE médica.
                </p>
              </div>
            ) : (
              <ul className="space-y-2.5">
                {docs.map((doc) => (
                  <li
                    key={doc.id_documento}
                    className="flex items-center justify-between gap-3 rounded-lg border border-clinical-border p-3 dark:border-slate-800"
                  >
                    <div className="flex min-w-0 items-start gap-2.5">
                      <FileText className="mt-0.5 h-4 w-4 shrink-0 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                      <div className="min-w-0">
                        <div className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                          {doc.nombre_archivo_original}
                        </div>
                        <div className="text-xs text-slate-500 dark:text-slate-400">
                          {formatBytes(doc.tamano_bytes)} · {doc.subido_por_canal} ·{" "}
                          {formatDateTimeAR(doc.created_at)}
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={openingId === doc.id_documento}
                      onClick={() => void handleOpenSigned(doc.id_documento)}
                      className="inline-flex shrink-0 items-center gap-1 rounded-md border border-clinical-border px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                    >
                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      {openingId === doc.id_documento ? "Generando..." : "Abrir (5m)"}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Pinned bottom footer anchoring full-screen height visually */}
        <div className="flex shrink-0 items-center justify-between gap-3 border-t border-clinical-border bg-slate-50 px-5 py-3.5 dark:border-slate-800 dark:bg-slate-950/80">
          <span className="inline-flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
            <ShieldCheck className="h-3.5 w-3.5 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
            Enlaces firmados temporales (5 min)
          </span>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-clinical-border bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            Cerrar
          </button>
        </div>
      </aside>
    </div>
  );

  return typeof document !== "undefined" ? createPortal(drawerContent, document.body) : drawerContent;
}
