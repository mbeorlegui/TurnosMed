import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Copy,
  DatabaseBackup,
  Download,
  KeyRound,
  RefreshCw,
  Save,
  ShieldCheck,
} from "lucide-react";

import { PanelSkeleton } from "../../components/Skeleton";
import { useAuth } from "../../context/AuthContext";
import {
  apiAdminGetParameters,
  apiAdminUpdateParameters,
  apiBackupDownload,
  apiBackupInitRecoveryKey,
  apiBackupList,
  apiBackupRecoveryStatus,
  apiBackupRestoreMode1,
  apiBackupRestoreMode2Apply,
  apiBackupRestoreMode2Preview,
  apiBackupRunManual,
  apiBackupRunScheduled,
  apiBackupSetSchedulePassword,
} from "../../lib/api";
import { formatBytes, formatDateTimeAR } from "../../lib/format";
import type {
  BackupFrecuencia,
  BackupHistoryItemResponse,
  Mode1RestoreResponse,
  Mode2ApplyResponse,
  Mode2PreviewResponse,
  ParametrosResponse,
  RecoveryKeyInitResponse,
  RecoveryKeyStatusResponse,
} from "../../types/api";

export function AdminSecurityBackupsView() {
  const { token } = useAuth();
  const [params, setParams] = useState<ParametrosResponse | null>(null);
  const [rkStatus, setRkStatus] = useState<RecoveryKeyStatusResponse | null>(null);
  const [history, setHistory] = useState<BackupHistoryItemResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Security & Backup Schedule Form
  const [pwdExpDays, setPwdExpDays] = useState(90);
  const [timeoutMin, setTimeoutMin] = useState(30);
  const [autoActive, setAutoActive] = useState(true);
  const [freq, setFreq] = useState<BackupFrecuencia>("DIARIA");
  const [execHour, setExecHour] = useState("02:00");
  const [retDays, setRetDays] = useState(30);
  const [savingSec, setSavingSec] = useState(false);

  // Recovery Key emission
  const [emittedRk, setEmittedRk] = useState<RecoveryKeyInitResponse | null>(null);

  // Manual & Auto backup password
  const [manualPwd, setManualPwd] = useState("");
  const [autoPwd, setAutoPwd] = useState("");
  const [runningBackup, setRunningBackup] = useState(false);

  // Restore Mode 1 & Mode 2
  const [restoreTab, setRestoreTab] = useState<"MODE2" | "MODE1">("MODE2");
  const [restoreFile, setRestoreFile] = useState<File | null>(null);
  const [restoreBackupId, setRestoreBackupId] = useState("");
  const [restorePwd, setRestorePwd] = useState("");
  const [restoreRk, setRestoreRk] = useState("");
  const [mode2Preview, setMode2Preview] = useState<Mode2PreviewResponse | null>(null);
  const [mode2Applied, setMode2Applied] = useState<Mode2ApplyResponse | null>(null);
  const [mode1Result, setMode1Result] = useState<Mode1RestoreResponse | null>(null);
  const [confirmMode1, setConfirmMode1] = useState(false);
  const [runningRestore, setRunningRestore] = useState(false);

  const loadAll = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [p, rk, h] = await Promise.all([
        apiAdminGetParameters(token),
        apiBackupRecoveryStatus(token),
        apiBackupList(token),
      ]);
      setParams(p);
      setPwdExpDays(p.dias_vencimiento_password);
      setTimeoutMin(p.timeout_inactividad_min);
      setAutoActive(p.backup_auto_activo);
      setFreq(p.backup_frecuencia);
      setExecHour(p.backup_hora_ejecucion);
      setRetDays(p.backup_retencion_dias);
      setRkStatus(rk);
      setHistory(h);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cargar el módulo de seguridad y backups.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSavePolicies = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setSavingSec(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await apiAdminUpdateParameters(token, {
        dias_vencimiento_password: pwdExpDays,
        timeout_inactividad_min: timeoutMin,
        backup_auto_activo: autoActive,
        backup_frecuencia: freq,
        backup_hora_ejecucion: execHour,
        backup_retencion_dias: retDays,
      });
      setParams(updated);
      setNotice("Políticas de seguridad, sesiones y programación de backups actualizadas.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudieron guardar las políticas.");
    } finally {
      setSavingSec(false);
    }
  };

  const handleEmitRecoveryKey = async () => {
    if (!token) return;
    setError(null);
    setNotice(null);
    try {
      const res = await apiBackupInitRecoveryKey(token, false);
      setEmittedRk(res);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo emitir la Recovery Key.");
    }
  };

  const handleSaveSchedulePwd = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || autoPwd.length < 8) {
      setError("La contraseña de backup automático debe tener al menos 8 caracteres.");
      return;
    }
    setError(null);
    try {
      const st = await apiBackupSetSchedulePassword(token, autoPwd);
      setRkStatus(st);
      setAutoPwd("");
      setNotice("Contraseña cifrada para backups automáticos configurada correctamente.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo configurar la contraseña automática.");
    }
  };

  const handleManualBackup = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || manualPwd.length < 8) {
      setError("Ingresá una contraseña de cifrado de backup de al menos 8 caracteres.");
      return;
    }
    setRunningBackup(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiBackupRunManual(token, manualPwd);
      setManualPwd("");
      setNotice(
        `Copia cifrada .tmbak completada (${formatBytes(res.tamano_bytes)}, HMAC ${res.hash_hmac.slice(0, 12)}..., ${res.adjuntos_empaquetados} adjuntos).`
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo generar la copia cifrada.");
    } finally {
      setRunningBackup(false);
    }
  };

  const handleRunScheduledNow = async () => {
    if (!token) return;
    setRunningBackup(true);
    setError(null);
    try {
      const res = await apiBackupRunScheduled(token, true);
      setNotice(`${res.reason} Purgados por retención: ${res.purged_by_retention}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo ejecutar el backup programado.");
    } finally {
      setRunningBackup(false);
    }
  };

  const handleDownloadBackup = async (backupId: string) => {
    if (!token) return;
    setError(null);
    try {
      const { blob, filename } = await apiBackupDownload(token, backupId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo descargar el paquete .tmbak.");
    }
  };

  const handleMode2Preview = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setRunningRestore(true);
    setError(null);
    setMode2Preview(null);
    setMode2Applied(null);
    try {
      const prev = await apiBackupRestoreMode2Preview(token, {
        backupPassword: restorePwd,
        recoveryKey: restoreRk || undefined,
        backupId: restoreFile ? undefined : restoreBackupId || undefined,
        file: restoreFile,
      });
      setMode2Preview(prev);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo previsualizar el paquete .tmbak.");
    } finally {
      setRunningRestore(false);
    }
  };

  const handleMode2Apply = async () => {
    if (!token) return;
    setRunningRestore(true);
    setError(null);
    try {
      const applied = await apiBackupRestoreMode2Apply(token, {
        backupPassword: restorePwd,
        recoveryKey: restoreRk || undefined,
        backupId: restoreFile ? undefined : restoreBackupId || undefined,
        file: restoreFile,
      });
      setMode2Applied(applied);
      setNotice(applied.detail);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo aplicar la actualización diferencial.");
    } finally {
      setRunningRestore(false);
    }
  };

  const handleMode1Restore = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !confirmMode1) return;
    setRunningRestore(true);
    setError(null);
    setMode1Result(null);
    try {
      const res = await apiBackupRestoreMode1(token, {
        backupPassword: restorePwd,
        recoveryKey: restoreRk || undefined,
        backupId: restoreFile ? undefined : restoreBackupId || undefined,
        file: restoreFile,
      });
      setMode1Result(res);
      setConfirmMode1(false);
      setNotice(res.detail);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo completar la restauración Modo 1.");
    } finally {
      setRunningRestore(false);
    }
  };

  if (loading || !params) {
    return (
      <div className="mx-auto max-w-6xl p-6">
        <PanelSkeleton lines={8} />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-4 sm:p-6">
      <div className="border-b border-clinical-border pb-4 dark:border-slate-800">
        <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-50">
          Reglas de Seguridad, Sesiones y Backups Cifrados (.tmbak)
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
          Políticas de contraseñas, timeout 30m, Recovery Key física (H-02) y restauración Modo 1 / Modo 2 (H-04).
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

      {notice && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-lg border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-900 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-200"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{notice}</span>
        </div>
      )}

      {/* Security Policies + Scheduled Backup Config */}
      <form
        onSubmit={(e) => void handleSavePolicies(e)}
        className="rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
      >
        <div className="flex items-center gap-2 border-b border-clinical-border pb-3 dark:border-slate-800">
          <ShieldCheck className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
            Seguridad de Cuentas, Sesiones y Programación de Backups
          </h2>
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label htmlFor="sec-pwd-days" className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
              Vencimiento de contraseñas (días)
            </label>
            <input
              id="sec-pwd-days"
              type="number"
              min={1}
              max={365}
              value={pwdExpDays}
              onChange={(e) => setPwdExpDays(Number(e.target.value))}
              className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm tabular-nums dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <div>
            <label htmlFor="sec-timeout" className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
              Cierre automático por inactividad (min)
            </label>
            <input
              id="sec-timeout"
              type="number"
              min={5}
              max={240}
              value={timeoutMin}
              onChange={(e) => setTimeoutMin(Number(e.target.value))}
              className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm tabular-nums dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <div className="flex items-center gap-2 rounded-lg border border-teal-200 bg-teal-50/60 px-3.5 py-2 text-xs font-semibold text-teal-900 dark:border-teal-800 dark:bg-teal-950/40 dark:text-teal-200">
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            2FA diario obligatorio (00:00–23:59): Activo
          </div>

          <label className="flex items-center gap-2 text-xs font-semibold text-slate-700 dark:text-slate-200">
            <input
              type="checkbox"
              checked={autoActive}
              onChange={(e) => setAutoActive(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-clinical-teal"
            />
            Backup automático programado activo
          </label>
          <div className="flex gap-2">
            <select
              aria-label="Frecuencia backup"
              value={freq}
              onChange={(e) => setFreq(e.target.value as BackupFrecuencia)}
              className="flex-1 rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="DIARIA">Frecuencia Diaria</option>
              <option value="SEMANAL">Frecuencia Semanal</option>
            </select>
            <input
              aria-label="Hora de ejecución"
              type="time"
              value={execHour}
              onChange={(e) => setExecHour(e.target.value)}
              className="w-28 rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <div className="flex items-center gap-2">
            <label htmlFor="ret-days" className="text-xs font-semibold text-slate-600 dark:text-slate-300">
              Retención (días)
            </label>
            <input
              id="ret-days"
              type="number"
              min={1}
              max={365}
              value={retDays}
              onChange={(e) => setRetDays(Number(e.target.value))}
              className="w-24 rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
        </div>

        <div className="mt-4 flex justify-end border-t border-clinical-border pt-4 dark:border-slate-800">
          <button
            type="submit"
            disabled={savingSec}
            className="inline-flex items-center gap-1.5 rounded-lg bg-clinical-teal px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-600"
          >
            <Save className="h-3.5 w-3.5" aria-hidden="true" />
            {savingSec ? "Guardando..." : "Guardar Políticas"}
          </button>
        </div>
      </form>

      {/* Recovery Key (H-02) + Manual/Scheduled Backup Execution */}
      <div className="grid gap-5 lg:grid-cols-2">
        <section className="space-y-4 rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
                Clave Maestra de Recuperación Física (H-02)
              </h2>
            </div>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                rkStatus?.initialized
                  ? "bg-teal-50 text-teal-800 dark:bg-teal-950 dark:text-teal-200"
                  : "bg-amber-50 text-amber-800 dark:bg-amber-950 dark:text-amber-200"
              }`}
            >
              {rkStatus?.initialized ? "Emitida" : "Pendiente"}
            </span>
          </div>

          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            Requerida junto a la contraseña de backup para Restauración Modo 1 en un servidor limpio si se pierde{" "}
            <code className="font-mono">APP_MASTER_KEY</code>.
          </p>

          {rkStatus?.initialized && rkStatus.fingerprint && (
            <div className="rounded-lg border border-clinical-border bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950/60">
              <div>
                Fingerprint: <code className="font-mono font-semibold">{rkStatus.fingerprint}</code>
              </div>
              <div className="mt-0.5 text-slate-500">
                Emitida: {formatDateTimeAR(rkStatus.emitted_at)}
              </div>
            </div>
          )}

          {!rkStatus?.initialized && (
            <button
              type="button"
              onClick={() => void handleEmitRecoveryKey()}
              className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-slate-700"
            >
              Emitir Recovery Key Física (Única vez)
            </button>
          )}

          {emittedRk && (
            <div className="rounded-lg border border-amber-300 bg-clinical-amber-soft p-3.5 text-xs dark:border-amber-700 dark:bg-amber-950/50">
              <div className="font-bold text-amber-950 dark:text-amber-100">
                Copiá y resguardá esta Recovery Key ahora (no volverá a mostrarse):
              </div>
              <div className="mt-2 flex items-center justify-between gap-2 rounded bg-white px-2.5 py-2 font-mono text-xs font-bold text-slate-900 dark:bg-slate-900 dark:text-teal-300">
                <span className="break-all">{emittedRk.recovery_key}</span>
                <button
                  type="button"
                  onClick={() => void navigator.clipboard?.writeText(emittedRk.recovery_key)}
                  aria-label="Copiar Recovery Key"
                  className="shrink-0 rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <Copy className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          )}

          <form onSubmit={(e) => void handleSaveSchedulePwd(e)} className="border-t border-clinical-border pt-4 dark:border-slate-800">
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-200">
              Contraseña para backups automáticos ({rkStatus?.auto_backup_password_configured ? "Configurada" : "Sin configurar"})
            </label>
            <div className="mt-2 flex flex-wrap gap-2">
              <input
                type="password"
                minLength={8}
                placeholder="Clave ≥ 8 caracteres"
                value={autoPwd}
                onChange={(e) => setAutoPwd(e.target.value)}
                className="flex-1 min-w-[160px] rounded-md border border-clinical-border bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              />
              <button
                type="submit"
                className="rounded-md border border-clinical-border px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200"
              >
                Guardar clave
              </button>
              <button
                type="button"
                disabled={runningBackup || !rkStatus?.auto_backup_password_configured}
                onClick={() => void handleRunScheduledNow()}
                className="rounded-md bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-700 disabled:opacity-50"
              >
                Ejecutar automático
              </button>
            </div>
          </form>
        </section>

        {/* Manual Encrypted Backup */}
        <section className="space-y-4 rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-2">
            <DatabaseBackup className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
              Ejecutar Copia de Seguridad Manual Cifrada (.tmbak)
            </h2>
          </div>
          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            Empaqueta las 15 tablas y adjuntos S3 con <strong>AES-256-GCM + HMAC-SHA256</strong> y doble KDF
            (<code className="font-mono">APP_MASTER_KEY</code> + <code className="font-mono">Recovery Key</code>). Ilegible fuera de TurnosMed.
          </p>

          <form onSubmit={(e) => void handleManualBackup(e)} className="space-y-3">
            <div>
              <label htmlFor="manual-bkp-pwd" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Contraseña de Cifrado de Backup *
              </label>
              <input
                id="manual-bkp-pwd"
                type="password"
                required
                minLength={8}
                placeholder="Mínimo 8 caracteres"
                value={manualPwd}
                onChange={(e) => setManualPwd(e.target.value)}
                className="mt-1 w-full rounded-lg border border-clinical-border bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>

            <button
              type="submit"
              disabled={runningBackup}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-clinical-teal px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-600"
            >
              <DatabaseBackup className="h-4 w-4" aria-hidden="true" />
              {runningBackup ? "Cifrando y subiendo a bóveda..." : "Ejecutar Copia de Seguridad Manual Ahora"}
            </button>
          </form>
        </section>
      </div>

      {/* Dual Restore Section (Mode 2 Differential H-04 & Mode 1 Disaster Recovery H-02) */}
      <section className="rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-clinical-border pb-4 dark:border-slate-800">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
              Doble Modo de Restauración Cifrada
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Verificá integridad HMAC-SHA256 antes de aplicar cambios. Nunca se expone contenido clínico al Administrador.
            </p>
          </div>
          <div className="inline-flex rounded-lg border border-clinical-border p-0.5 dark:border-slate-700">
            <button
              type="button"
              onClick={() => setRestoreTab("MODE2")}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold ${
                restoreTab === "MODE2"
                  ? "bg-clinical-teal text-white dark:bg-teal-600"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              Modo 2: Diferencial (H-04)
            </button>
            <button
              type="button"
              onClick={() => setRestoreTab("MODE1")}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold ${
                restoreTab === "MODE1"
                  ? "bg-clinical-danger text-white"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              Modo 1: Desde 0 (Servidor Nuevo)
            </button>
          </div>
        </div>

        <form
          onSubmit={(e) => void (restoreTab === "MODE2" ? handleMode2Preview(e) : handleMode1Restore(e))}
          className="mt-4 space-y-4"
        >
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Subir archivo .tmbak
              </label>
              <input
                type="file"
                accept=".tmbak,application/octet-stream"
                onChange={(e) => setRestoreFile(e.target.files?.[0] ?? null)}
                className="mt-1 w-full text-xs text-slate-600 dark:text-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                O elegir de la bóveda
              </label>
              <select
                value={restoreBackupId}
                onChange={(e) => setRestoreBackupId(e.target.value)}
                disabled={Boolean(restoreFile)}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-2.5 py-2 text-xs disabled:opacity-50 dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="">Seleccionar backup...</option>
                {history
                  .filter((b) => b.estado !== "FALLIDO")
                  .map((b) => (
                    <option key={b.id_backup} value={b.id_backup}>
                      {b.tipo} · {formatDateTimeAR(b.fecha_hora)} ({formatBytes(b.tamano_bytes)})
                    </option>
                  ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Contraseña del backup *
              </label>
              <input
                type="password"
                required
                minLength={8}
                value={restorePwd}
                onChange={(e) => setRestorePwd(e.target.value)}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Recovery Key {restoreTab === "MODE1" ? "(obligatoria en servidor nuevo)" : "(opcional)"}
              </label>
              <input
                type="text"
                placeholder="TMREC-..."
                value={restoreRk}
                onChange={(e) => setRestoreRk(e.target.value)}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 font-mono text-xs dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
          </div>

          {restoreTab === "MODE2" ? (
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={runningRestore}
                className="rounded-lg bg-clinical-teal px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-600"
              >
                {runningRestore ? "Descifrando y comparando..." : "1. Previsualizar Diferencias (Solo Métricas)"}
              </button>
            </div>
          ) : (
            <div className="space-y-3 rounded-lg border border-red-200 bg-clinical-danger-soft/60 p-4 dark:border-red-800 dark:bg-red-950/30">
              <div className="flex items-start gap-2 text-xs text-clinical-danger dark:text-red-200">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>
                  <strong>Modo 1 (Disaster Recovery):</strong> reemplaza íntegramente las 15 tablas y adjuntos S3
                  con el snapshot cifrado. Usalo en instancias limpias o ante pérdida total.
                </span>
              </div>
              <label className="flex items-center gap-2 text-xs font-semibold text-slate-800 dark:text-slate-100">
                <input
                  type="checkbox"
                  checked={confirmMode1}
                  onChange={(e) => setConfirmMode1(e.target.checked)}
                  className="h-4 w-4 rounded border-red-400 text-clinical-danger"
                />
                Confirmo que deseo ejecutar la restauración completa desde cero (Modo 1).
              </label>
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={runningRestore || !confirmMode1}
                  className="rounded-lg bg-clinical-danger px-4 py-2 text-xs font-semibold text-white hover:bg-red-800 disabled:opacity-50"
                >
                  {runningRestore ? "Restaurando instancia..." : "Ejecutar Restauración Modo 1"}
                </button>
              </div>
            </div>
          )}
        </form>

        {/* Mode 2 Preview Table (Strictly Aggregate Counts — Zero PII) */}
        {mode2Preview && (
          <div className="mt-5 space-y-3 rounded-xl border border-teal-200 bg-teal-50/40 p-4 dark:border-teal-800 dark:bg-teal-950/20">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-xs font-semibold text-teal-900 dark:text-teal-200">
                Previsualización HMAC Verificada · Faltantes a insertar:{" "}
                <strong className="tabular-nums">{mode2Preview.total_faltantes_a_insertar}</strong> · A reparar:{" "}
                <strong className="tabular-nums">{mode2Preview.total_desactualizados_a_reparar}</strong> · Preservados recientes:{" "}
                <strong className="tabular-nums">{mode2Preview.total_preservados_mas_recientes}</strong> · Adjuntos faltantes:{" "}
                <strong className="tabular-nums">{mode2Preview.adjuntos_faltantes_a_restaurar}</strong>
              </div>
              <button
                type="button"
                disabled={runningRestore}
                onClick={() => void handleMode2Apply()}
                className="rounded-md bg-clinical-teal px-4 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-600"
              >
                2. Confirmar y Aplicar Actualización Diferencial
              </button>
            </div>
            <p className="text-[11px] text-slate-600 dark:text-slate-300">{mode2Preview.privacy_notice}</p>
            <div className="max-h-60 overflow-auto rounded-lg border border-clinical-border bg-white dark:border-slate-800 dark:bg-slate-900">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-clinical-border bg-slate-50 dark:border-slate-800 dark:bg-slate-950">
                    <th className="px-3 py-2">Tabla</th>
                    <th className="px-3 py-2 text-right">En Backup</th>
                    <th className="px-3 py-2 text-right">Faltantes</th>
                    <th className="px-3 py-2 text-right">A reparar</th>
                    <th className="px-3 py-2 text-right">Preservados (H-04)</th>
                    <th className="px-3 py-2 text-right">Omitidos RN-03</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-clinical-border tabular-nums dark:divide-slate-800">
                  {mode2Preview.tablas.map((t) => (
                    <tr key={t.tabla}>
                      <td className="px-3 py-1.5 font-mono">{t.tabla}</td>
                      <td className="px-3 py-1.5 text-right">{t.total_en_backup}</td>
                      <td className="px-3 py-1.5 text-right font-semibold text-clinical-teal dark:text-teal-300">
                        {t.faltantes_a_insertar}
                      </td>
                      <td className="px-3 py-1.5 text-right">{t.desactualizados_a_reparar}</td>
                      <td className="px-3 py-1.5 text-right">{t.preservados_mas_recientes}</td>
                      <td className="px-3 py-1.5 text-right">{t.omitidos_por_inmutabilidad_rn03}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {mode2Applied && (
          <div className="mt-4 rounded-lg border border-teal-200 bg-teal-50 p-3 text-xs text-teal-900 dark:border-teal-800 dark:bg-teal-950/40 dark:text-teal-200">
            Aplicado Modo 2: {mode2Applied.registros_insertados} insertados, {mode2Applied.registros_reparados} reparados,{" "}
            {mode2Applied.registros_preservados_mas_recientes} preservados recientes y {mode2Applied.adjuntos_restaurados} adjuntos restaurados.
          </div>
        )}

        {mode1Result && (
          <div className="mt-4 rounded-lg border border-teal-200 bg-teal-50 p-3 text-xs text-teal-900 dark:border-teal-800 dark:bg-teal-950/40 dark:text-teal-200">
            Modo 1 completado (descifrado vía <code className="font-mono">{mode1Result.unwrapped_via}</code>):{" "}
            {Object.values(mode1Result.registros_restaurados_por_tabla).reduce((a, b) => a + b, 0)} registros y{" "}
            {mode1Result.adjuntos_restaurados} adjuntos reconstruidos.
          </div>
        )}
      </section>

      {/* Backup History Table */}
      <section className="overflow-hidden rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-clinical-border px-4 py-3 dark:border-slate-800">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Historial de Copias de Seguridad Cifradas ({history.length})
          </h2>
          <button
            type="button"
            onClick={() => void loadAll()}
            className="inline-flex items-center gap-1 rounded-md border border-clinical-border px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
          >
            <RefreshCw className="h-3 w-3" aria-hidden="true" />
            Actualizar
          </button>
        </div>

        {history.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-500">
            Aún no se registraron backups cifrados. Ejecutá tu primera copia manual arriba.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-clinical-border bg-slate-50 uppercase tracking-wide text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                  <th className="px-4 py-2.5">Fecha</th>
                  <th className="px-4 py-2.5">Tipo</th>
                  <th className="px-4 py-2.5">Tamaño</th>
                  <th className="px-4 py-2.5">HMAC-SHA256</th>
                  <th className="px-4 py-2.5">Estado</th>
                  <th className="px-4 py-2.5 text-right">Paquete</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-clinical-border dark:divide-slate-800">
                {history.map((b) => (
                  <tr key={b.id_backup}>
                    <td className="px-4 py-2.5 tabular-nums">{formatDateTimeAR(b.fecha_hora)}</td>
                    <td className="px-4 py-2.5 font-semibold">{b.tipo}</td>
                    <td className="px-4 py-2.5 tabular-nums">{formatBytes(b.tamano_bytes)}</td>
                    <td className="px-4 py-2.5 font-mono text-slate-500">{b.hash_hmac.slice(0, 16)}...</td>
                    <td className="px-4 py-2.5 font-semibold text-teal-700 dark:text-teal-300">{b.estado}</td>
                    <td className="px-4 py-2.5 text-right">
                      {b.estado !== "FALLIDO" && (
                        <button
                          type="button"
                          onClick={() => void handleDownloadBackup(b.id_backup)}
                          className="inline-flex items-center gap-1 rounded-md border border-clinical-border px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200"
                        >
                          <Download className="h-3 w-3" aria-hidden="true" />
                          Descargar .tmbak
                        </button>
                      )}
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
