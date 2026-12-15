import { useCallback, useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ExternalLink,
  FilePlus2,
  FileText,
  Lock,
  Pill,
  Plus,
  Save,
  ShieldAlert,
  Upload,
} from "lucide-react";

import { PanelSkeleton } from "../../components/Skeleton";
import { SeverityPill } from "../../components/StatusPill";
import { TurnosMedMark } from "../../components/TurnosMedLogo";
import { useAuth } from "../../context/AuthContext";
import {
  apiAutosaveTimeoutEvolution,
  apiCloseEvolutionImmutable,
  apiCreateAllergy,
  apiCreateAntecedent,
  apiCreateEvolutionAddendum,
  apiCreateEvolutionDraft,
  apiCreateMedication,
  apiDeactivateAllergy,
  apiDeactivateAntecedent,
  apiDeactivateMedication,
  apiGetAttachmentSignedUrl,
  apiGetPatientHCE,
  apiUpdateEvolutionDraft,
  apiUploadAttachment,
} from "../../lib/api";
import { formatBytes, formatDateTimeAR, validateAttachmentFile } from "../../lib/format";
import type {
  CategoriaAntecedente,
  EvolucionResponse,
  HCECompletaResponse,
  SeveridadAlergia,
  TipoAlergia,
} from "../../types/api";

type BasalTab = "ALERGIAS" | "ANTECEDENTES" | "MEDICACION" | "ESTUDIOS";

export function MedicalHceView() {
  const { patientId } = useParams<{ patientId: string }>();
  const { token, user, registerDraftAutosave, simulateDemoWarning, simulateDemoTimeout } = useAuth();
  const navigate = useNavigate();

  const [hce, setHce] = useState<HCECompletaResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [basalTab, setBasalTab] = useState<BasalTab>("ALERGIAS");
  const [incluirInactivos, setIncluirInactivos] = useState(false);

  // Evolution editor state (wired to H-01 timeout autosave)
  const [activeDraftId, setActiveDraftId] = useState<string | null>(null);
  const [motivoConsulta, setMotivoConsulta] = useState("");
  const [evolucionTexto, setEvolucionTexto] = useState("");
  const [draftDirty, setDraftDirty] = useState(false);
  const [savingDraft, setSavingDraft] = useState(false);
  const [confirmCloseOpen, setConfirmCloseOpen] = useState(false);

  // Addendum inline state (RN-03)
  const [addendumParentId, setAddendumParentId] = useState<string | null>(null);
  const [addendumMotivo, setAddendumMotivo] = useState("Adenda aclaratoria");
  const [addendumTexto, setAddendumTexto] = useState("");
  const [savingAddendum, setSavingAddendum] = useState(false);

  // Basal forms state
  const [showBasalForm, setShowBasalForm] = useState(false);
  const [allergyForm, setAllergyForm] = useState<{
    alergeno: string;
    tipo_alergia: TipoAlergia;
    severidad: SeveridadAlergia;
    reaccion_observada: string;
  }>({
    alergeno: "",
    tipo_alergia: "MEDICAMENTO",
    severidad: "MODERADA",
    reaccion_observada: "",
  });
  const [antecedentForm, setAntecedentForm] = useState<{
    categoria: CategoriaAntecedente;
    descripcion: string;
    fecha_aproximada: string;
    observaciones: string;
  }>({
    categoria: "MEDICO",
    descripcion: "",
    fecha_aproximada: "",
    observaciones: "",
  });
  const [medForm, setMedForm] = useState({
    principio_activo_o_nombre: "",
    dosis_frecuencia: "",
    fecha_inicio: "",
  });
  const [savingBasal, setSavingBasal] = useState(false);
  const [uploadingStudy, setUploadingStudy] = useState(false);

  // Keep latest draft text in ref for H-01 timeout autosave callback
  const draftStateRef = useRef({
    patientId: patientId ?? "",
    activeDraftId: null as string | null,
    motivoConsulta: "",
    evolucionTexto: "",
    canWrite: false,
  });

  const canWrite = user?.rol === "MEDICO" && hce?.solo_lectura === false;

  useEffect(() => {
    draftStateRef.current = {
      patientId: patientId ?? "",
      activeDraftId,
      motivoConsulta,
      evolucionTexto,
      canWrite: Boolean(canWrite),
    };
  }, [patientId, activeDraftId, motivoConsulta, evolucionTexto, canWrite]);

  // Register H-01 / CA-04 timeout autosave callback while doctor is editing HCE
  useEffect(() => {
    if (!token || !canWrite) {
      registerDraftAutosave(null);
      return;
    }
    registerDraftAutosave(async () => {
      const st = draftStateRef.current;
      if (!st.canWrite || !st.patientId || !st.evolucionTexto.trim()) {
        return false;
      }
      await apiAutosaveTimeoutEvolution(token, st.patientId, {
        id_entrada: st.activeDraftId,
        motivo_consulta: st.motivoConsulta.trim() || "Evolución en curso (autoguardado por timeout 30m)",
        evolucion_texto: st.evolucionTexto.trim(),
        cerrar_sesion: true,
      });
      return true;
    });
    return () => registerDraftAutosave(null);
  }, [token, canWrite, registerDraftAutosave]);

  const loadHce = useCallback(async () => {
    if (!token || !patientId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiGetPatientHCE(token, patientId, incluirInactivos);
      setHce(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cargar la Historia Clínica Electrónica.");
    } finally {
      setLoading(false);
    }
  }, [token, patientId, incluirInactivos]);

  useEffect(() => {
    void loadHce();
  }, [loadHce]);

  const loadDraftIntoEditor = (draft: EvolucionResponse) => {
    setActiveDraftId(draft.id_entrada);
    setMotivoConsulta(draft.motivo_consulta);
    setEvolucionTexto(draft.evolucion_texto);
    setDraftDirty(false);
    setFeedback("Borrador recuperado en el editor. Podés continuar editándolo o cerrarlo de forma inmutable.");
  };

  const handleSaveDraft = async (): Promise<EvolucionResponse | null> => {
    if (!token || !patientId || !canWrite) return null;
    if (motivoConsulta.trim().length < 2 || evolucionTexto.trim().length < 1) {
      setError("Completá el motivo de consulta y el texto de la evolución antes de guardar.");
      return null;
    }
    setSavingDraft(true);
    setError(null);
    setFeedback(null);
    try {
      const saved = activeDraftId
        ? await apiUpdateEvolutionDraft(token, activeDraftId, {
            motivo_consulta: motivoConsulta.trim(),
            evolucion_texto: evolucionTexto.trim(),
          })
        : await apiCreateEvolutionDraft(token, patientId, {
            motivo_consulta: motivoConsulta.trim(),
            evolucion_texto: evolucionTexto.trim(),
          });
      setActiveDraftId(saved.id_entrada);
      setDraftDirty(false);
      setFeedback("Borrador guardado (BORRADOR_PENDIENTE).");
      await loadHce();
      return saved;
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo guardar el borrador.");
      return null;
    } finally {
      setSavingDraft(false);
    }
  };

  const handleCloseImmutable = async () => {
    if (!token || !canWrite) return;
    setConfirmCloseOpen(false);
    let targetId = activeDraftId;
    if (!targetId || draftDirty) {
      const saved = await handleSaveDraft();
      if (!saved) return;
      targetId = saved.id_entrada;
    }
    setSavingDraft(true);
    setError(null);
    try {
      const closed = await apiCloseEvolutionImmutable(token, targetId);
      setActiveDraftId(null);
      setMotivoConsulta("");
      setEvolucionTexto("");
      setDraftDirty(false);
      setFeedback(
        `Evolución firmada y cerrada de forma inmutable (RN-03 · Matrícula ${closed.matricula_profesional_firma ?? ""}).`
      );
      await loadHce();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cerrar la evolución.");
    } finally {
      setSavingDraft(false);
    }
  };

  const handleCreateAddendum = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !addendumParentId || !addendumTexto.trim()) return;
    setSavingAddendum(true);
    setError(null);
    try {
      await apiCreateEvolutionAddendum(token, addendumParentId, {
        motivo_consulta: addendumMotivo.trim() || "Adenda aclaratoria",
        evolucion_texto: addendumTexto.trim(),
      });
      setAddendumParentId(null);
      setAddendumTexto("");
      setFeedback("Adenda registrada y vinculada de forma inmutable (RN-03).");
      await loadHce();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo registrar la adenda.");
    } finally {
      setSavingAddendum(false);
    }
  };

  const handleAddBasal = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !patientId || !canWrite) return;
    setSavingBasal(true);
    setError(null);
    try {
      if (basalTab === "ALERGIAS") {
        await apiCreateAllergy(token, patientId, {
          alergeno: allergyForm.alergeno.trim(),
          tipo_alergia: allergyForm.tipo_alergia,
          severidad: allergyForm.severidad,
          reaccion_observada: allergyForm.reaccion_observada.trim() || null,
        });
        setAllergyForm({ alergeno: "", tipo_alergia: "MEDICAMENTO", severidad: "MODERADA", reaccion_observada: "" });
      } else if (basalTab === "ANTECEDENTES") {
        await apiCreateAntecedent(token, patientId, {
          categoria: antecedentForm.categoria,
          descripcion: antecedentForm.descripcion.trim(),
          fecha_aproximada: antecedentForm.fecha_aproximada.trim() || null,
          observaciones: antecedentForm.observaciones.trim() || null,
        });
        setAntecedentForm({ categoria: "MEDICO", descripcion: "", fecha_aproximada: "", observaciones: "" });
      } else if (basalTab === "MEDICACION") {
        await apiCreateMedication(token, patientId, {
          principio_activo_o_nombre: medForm.principio_activo_o_nombre.trim(),
          dosis_frecuencia: medForm.dosis_frecuencia.trim(),
          fecha_inicio: medForm.fecha_inicio || null,
        });
        setMedForm({ principio_activo_o_nombre: "", dosis_frecuencia: "", fecha_inicio: "" });
      }
      setShowBasalForm(false);
      setFeedback("Perfil clínico basal actualizado.");
      await loadHce();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo registrar el ítem en el perfil basal.");
    } finally {
      setSavingBasal(false);
    }
  };

  const handleDeactivateBasal = async (kind: "ALERGIA" | "ANTECEDENTE" | "MEDICACION", id: string) => {
    if (!token || !canWrite) return;
    setError(null);
    try {
      if (kind === "ALERGIA") await apiDeactivateAllergy(token, id);
      else if (kind === "ANTECEDENTE") await apiDeactivateAntecedent(token, id);
      else await apiDeactivateMedication(token, id);
      setFeedback("Registro desactivado lógicamente (trazabilidad preservada, sin borrado físico).");
      await loadHce();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo desactivar el registro.");
    }
  };

  const handleUploadClinicalStudy = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file || !token || !patientId) return;
    const valErr = validateAttachmentFile(file);
    if (valErr) {
      setError(valErr);
      return;
    }
    setUploadingStudy(true);
    setError(null);
    try {
      await apiUploadAttachment(token, patientId, { file, categoria: "CLINICO" });
      setFeedback("Estudio clínico subido al almacenamiento privado (RN-05).");
      await loadHce();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo subir el estudio clínico.");
    } finally {
      setUploadingStudy(false);
    }
  };

  const handleOpenStudy = async (docId: string) => {
    if (!token) return;
    try {
      const res = await apiGetAttachmentSignedUrl(token, docId);
      window.open(res.signed_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo abrir el estudio clínico.");
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-[1400px] p-6">
        <PanelSkeleton lines={8} />
      </div>
    );
  }

  if (!hce) {
    return (
      <div className="mx-auto max-w-3xl p-6">
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-clinical-danger-soft p-5 text-sm text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
        >
          <p className="font-semibold">{error ?? "No se encontró la Historia Clínica del paciente."}</p>
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="mt-3 inline-flex items-center gap-1.5 rounded-md border border-red-300 bg-white px-3 py-1.5 text-xs font-semibold text-clinical-danger dark:border-red-700 dark:bg-slate-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Volver
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col">
      {/* FIXED / STICKY CLINICAL ALLERGY SAFETY BANNER (Design.md §9.2) */}
      <div
        role="region"
        aria-label="Alerta fija de alergias activas"
        className={`sticky top-14 z-20 border-b px-4 py-2.5 sm:px-6 ${
          hce.tiene_alergia_grave
            ? "border-red-800 bg-clinical-danger text-white"
            : hce.banner_alergias.length > 0
              ? "border-amber-300 bg-clinical-amber-soft text-amber-950 dark:border-amber-700 dark:bg-amber-950 dark:text-amber-100"
              : "border-teal-200 bg-teal-50 text-teal-900 dark:border-teal-900 dark:bg-teal-950/70 dark:text-teal-200"
        }`}
      >
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center justify-between gap-2 text-xs sm:text-sm">
          <div className="flex flex-wrap items-center gap-2 font-semibold">
            {hce.tiene_alergia_grave ? (
              <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
            ) : hce.banner_alergias.length > 0 ? (
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            )}
            {hce.banner_alergias.length === 0 ? (
              <span>Sin alergias activas registradas en el perfil basal.</span>
            ) : (
              <>
                <span className="uppercase tracking-wide">
                  {hce.tiene_alergia_grave ? "ALERGIA GRAVE:" : "Alergias activas:"}
                </span>
                <span className="font-bold">
                  {hce.banner_alergias
                    .map(
                      (a) =>
                        `${a.alergeno.toUpperCase()}${
                          a.severidad === "GRAVE_ANAFILAXIA" ? " (Anafilaxia)" : ` (${a.severidad})`
                        }`
                    )
                    .join("  |  ")}
                </span>
              </>
            )}
          </div>
          <span className="font-mono text-xs opacity-90 tabular-nums">
            {hce.paciente.nombre_completo} · DNI {hce.paciente.dni}
          </span>
        </div>
      </div>

      <div className="mx-auto w-full max-w-[1400px] space-y-5 p-4 sm:p-6">
        {/* Patient Header */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-clinical-border pb-4 dark:border-slate-800">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => navigate(-1)}
              aria-label="Volver al listado"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-clinical-border bg-white text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              <ArrowLeft className="h-4 w-4" />
            </button>
            <TurnosMedMark size={28} variant="auto" decorative className="hidden sm:block" />
            <div>
              <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-50">
                Historia Clínica · {hce.paciente.nombre_completo}
              </h1>
              <p className="text-xs text-slate-600 dark:text-slate-300">
                DNI <span className="font-mono tabular-nums">{hce.paciente.dni}</span> ·{" "}
                {hce.paciente.obra_social_prepaga
                  ? `${hce.paciente.obra_social_prepaga}${hce.paciente.nro_afiliado ? ` (${hce.paciente.nro_afiliado})` : ""}`
                  : "Particular"}{" "}
                · Acceso auditado Ley 26.529
              </p>
            </div>
          </div>

          {hce.solo_lectura && (
            <span className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-clinical-amber-soft px-3 py-1.5 text-xs font-semibold text-clinical-amber dark:border-amber-700 dark:bg-amber-950/60 dark:text-amber-200">
              <Lock className="h-3.5 w-3.5" aria-hidden="true" />
              Modo Solo Lectura Auditado (Permiso HCE Especial)
            </span>
          )}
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

        {feedback && (
          <div
            role="status"
            className="flex items-start gap-2.5 rounded-lg border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-900 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-200"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{feedback}</span>
          </div>
        )}

        {/* 2-Column Clinical Body */}
        <div className="grid gap-6 xl:grid-cols-12">
          {/* Left Column: Structured Basal Profile + Clinical Studies */}
          <section className="space-y-4 xl:col-span-5">
            <div className="rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-clinical-border px-4 py-3 dark:border-slate-800">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Perfil Clínico Basal
                </h2>
                <div className="flex items-center gap-3">
                  <label className="flex cursor-pointer items-center gap-1.5 text-[11px] font-medium text-slate-600 dark:text-slate-300">
                    <input
                      type="checkbox"
                      checked={incluirInactivos}
                      onChange={(e) => setIncluirInactivos(e.target.checked)}
                      className="h-3.5 w-3.5 rounded border-slate-300 text-clinical-teal"
                    />
                    Ver desactivados
                  </label>
                  {canWrite && basalTab !== "ESTUDIOS" && (
                    <button
                      type="button"
                      onClick={() => setShowBasalForm((v) => !v)}
                      className="inline-flex items-center gap-1 rounded-md bg-clinical-teal px-2.5 py-1 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-700"
                    >
                      <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                      Registrar
                    </button>
                  )}
                </div>
              </div>

              {/* Basal Tabs */}
              <div className="flex flex-wrap border-b border-clinical-border bg-slate-50/70 px-2 pt-2 dark:border-slate-800 dark:bg-slate-950/40">
                {(
                  [
                    ["ALERGIAS", `Alergias (${hce.alergias.length})`],
                    ["ANTECEDENTES", `Antecedentes (${hce.antecedentes.length})`],
                    ["MEDICACION", `Medicación (${hce.medicacion_habitual.length})`],
                    ["ESTUDIOS", `Estudios PDF (${hce.adjuntos_clinicos.length})`],
                  ] as [BasalTab, string][]
                ).map(([tab, label]) => (
                  <button
                    key={tab}
                    type="button"
                    onClick={() => {
                      setBasalTab(tab);
                      setShowBasalForm(false);
                    }}
                    className={`border-b-2 px-3 py-2 text-xs font-semibold transition ${
                      basalTab === tab
                        ? "border-clinical-teal text-clinical-teal dark:border-teal-400 dark:text-teal-300"
                        : "border-transparent text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <div className="p-4">
                {/* Inline Add Form for Basal Tabs */}
                {showBasalForm && canWrite && basalTab !== "ESTUDIOS" && (
                  <form
                    onSubmit={(e) => void handleAddBasal(e)}
                    className="mb-4 space-y-3 rounded-lg border border-clinical-teal/40 bg-teal-50/30 p-3.5 dark:border-teal-800 dark:bg-teal-950/20"
                  >
                    {basalTab === "ALERGIAS" && (
                      <>
                        <input
                          type="text"
                          required
                          placeholder="Alérgeno (ej. Penicilina, Látex)"
                          value={allergyForm.alergeno}
                          onChange={(e) => setAllergyForm((f) => ({ ...f, alergeno: e.target.value }))}
                          className="w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
                        />
                        <div className="grid grid-cols-2 gap-2">
                          <select
                            value={allergyForm.tipo_alergia}
                            onChange={(e) =>
                              setAllergyForm((f) => ({ ...f, tipo_alergia: e.target.value as TipoAlergia }))
                            }
                            className="rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                          >
                            <option value="MEDICAMENTO">Medicamento</option>
                            <option value="ALIMENTO">Alimento</option>
                            <option value="AMBIENTAL">Ambiental</option>
                            <option value="OTRO">Otro</option>
                          </select>
                          <select
                            value={allergyForm.severidad}
                            onChange={(e) =>
                              setAllergyForm((f) => ({ ...f, severidad: e.target.value as SeveridadAlergia }))
                            }
                            className="rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                          >
                            <option value="LEVE">Leve</option>
                            <option value="MODERADA">Moderada</option>
                            <option value="GRAVE_ANAFILAXIA">Grave / Anafilaxia</option>
                          </select>
                        </div>
                        <input
                          type="text"
                          placeholder="Reacción observada (opcional)"
                          value={allergyForm.reaccion_observada}
                          onChange={(e) =>
                            setAllergyForm((f) => ({ ...f, reaccion_observada: e.target.value }))
                          }
                          className="w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
                        />
                      </>
                    )}

                    {basalTab === "ANTECEDENTES" && (
                      <>
                        <select
                          value={antecedentForm.categoria}
                          onChange={(e) =>
                            setAntecedentForm((f) => ({
                              ...f,
                              categoria: e.target.value as CategoriaAntecedente,
                            }))
                          }
                          className="w-full rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                        >
                          <option value="MEDICO">Médico</option>
                          <option value="QUIRURGICO">Quirúrgico</option>
                          <option value="FAMILIAR">Familiar</option>
                          <option value="TOXICOLOGICO">Toxicológico</option>
                        </select>
                        <textarea
                          rows={2}
                          required
                          placeholder="Descripción del antecedente..."
                          value={antecedentForm.descripcion}
                          onChange={(e) =>
                            setAntecedentForm((f) => ({ ...f, descripcion: e.target.value }))
                          }
                          className="w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
                        />
                        <input
                          type="text"
                          maxLength={20}
                          placeholder="Fecha aprox. (ej. 2019, 05/2019 o 15/05/2019)"
                          value={antecedentForm.fecha_aproximada}
                          onChange={(e) =>
                            setAntecedentForm((f) => ({ ...f, fecha_aproximada: e.target.value }))
                          }
                          className="w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
                        />
                      </>
                    )}

                    {basalTab === "MEDICACION" && (
                      <>
                        <input
                          type="text"
                          required
                          placeholder="Principio activo o fármaco (ej. Enalapril)"
                          value={medForm.principio_activo_o_nombre}
                          onChange={(e) =>
                            setMedForm((f) => ({ ...f, principio_activo_o_nombre: e.target.value }))
                          }
                          className="w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
                        />
                        <input
                          type="text"
                          required
                          placeholder="Dosis y frecuencia (ej. 10 mg cada 12 hs)"
                          value={medForm.dosis_frecuencia}
                          onChange={(e) => setMedForm((f) => ({ ...f, dosis_frecuencia: e.target.value }))}
                          className="w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
                        />
                      </>
                    )}

                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setShowBasalForm(false)}
                        className="rounded-md border border-clinical-border bg-white px-2.5 py-1 text-xs font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
                      >
                        Cancelar
                      </button>
                      <button
                        type="submit"
                        disabled={savingBasal}
                        className="rounded-md bg-clinical-teal px-3 py-1 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-700"
                      >
                        {savingBasal ? "Guardando..." : "Guardar"}
                      </button>
                    </div>
                  </form>
                )}

                {/* Tab Content */}
                {basalTab === "ALERGIAS" && (
                  <ul className="space-y-2.5">
                    {hce.alergias.length === 0 ? (
                      <li className="text-xs text-slate-500">Sin alergias registradas.</li>
                    ) : (
                      hce.alergias.map((a) => (
                        <li
                          key={a.id_alergia}
                          className="rounded-lg border border-clinical-border p-3 dark:border-slate-800"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <div className="flex flex-wrap items-center gap-2">
                                <span
                                  className={`text-sm font-semibold ${
                                    a.activo
                                      ? "text-slate-900 dark:text-slate-100"
                                      : "line-through text-slate-400"
                                  }`}
                                >
                                  {a.alergeno}
                                </span>
                                <SeverityPill severidad={a.severidad} />
                                {!a.activo && (
                                  <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                                    Desactivada
                                  </span>
                                )}
                              </div>
                              <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                                {a.tipo_alergia}
                                {a.reaccion_observada ? ` · ${a.reaccion_observada}` : ""}
                              </p>
                            </div>
                            {canWrite && a.activo && (
                              <button
                                type="button"
                                onClick={() => void handleDeactivateBasal("ALERGIA", a.id_alergia)}
                                className="text-xs font-medium text-slate-500 hover:text-clinical-danger dark:hover:text-red-300"
                              >
                                Desactivar
                              </button>
                            )}
                          </div>
                        </li>
                      ))
                    )}
                  </ul>
                )}

                {basalTab === "ANTECEDENTES" && (
                  <ul className="space-y-2.5">
                    {hce.antecedentes.length === 0 ? (
                      <li className="text-xs text-slate-500">Sin antecedentes registrados.</li>
                    ) : (
                      hce.antecedentes.map((ant) => (
                        <li
                          key={ant.id_antecedente}
                          className="rounded-lg border border-clinical-border p-3 dark:border-slate-800"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <div className="flex items-center gap-2">
                                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                                  {ant.categoria}
                                </span>
                                {!ant.activo && (
                                  <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                                    Desactivado
                                  </span>
                                )}
                              </div>
                              <p
                                className={`mt-1 text-sm ${
                                  ant.activo
                                    ? "text-slate-900 dark:text-slate-100"
                                    : "line-through text-slate-400"
                                }`}
                              >
                                {ant.descripcion}
                              </p>
                              {ant.fecha_aproximada && (
                                <p className="text-xs text-slate-500">Fecha aprox.: {ant.fecha_aproximada}</p>
                              )}
                            </div>
                            {canWrite && ant.activo && (
                              <button
                                type="button"
                                onClick={() => void handleDeactivateBasal("ANTECEDENTE", ant.id_antecedente)}
                                className="text-xs font-medium text-slate-500 hover:text-clinical-danger dark:hover:text-red-300"
                              >
                                Desactivar
                              </button>
                            )}
                          </div>
                        </li>
                      ))
                    )}
                  </ul>
                )}

                {basalTab === "MEDICACION" && (
                  <ul className="space-y-2.5">
                    {hce.medicacion_habitual.length === 0 ? (
                      <li className="text-xs text-slate-500">Sin medicación habitual registrada.</li>
                    ) : (
                      hce.medicacion_habitual.map((m) => (
                        <li
                          key={m.id_medicacion}
                          className="flex items-start justify-between gap-2 rounded-lg border border-clinical-border p-3 dark:border-slate-800"
                        >
                          <div className="flex items-start gap-2">
                            <Pill className="mt-0.5 h-4 w-4 shrink-0 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                            <div>
                              <div className="flex items-center gap-2">
                                <span
                                  className={`text-sm font-semibold ${
                                    m.activo
                                      ? "text-slate-900 dark:text-slate-100"
                                      : "line-through text-slate-400"
                                  }`}
                                >
                                  {m.principio_activo_o_nombre}
                                </span>
                                {!m.activo && (
                                  <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                                    Desactivada
                                  </span>
                                )}
                              </div>
                              <div className="text-xs text-slate-600 dark:text-slate-300">
                                {m.dosis_frecuencia}
                              </div>
                            </div>
                          </div>
                          {canWrite && m.activo && (
                            <button
                              type="button"
                              onClick={() => void handleDeactivateBasal("MEDICACION", m.id_medicacion)}
                              className="text-xs font-medium text-slate-500 hover:text-clinical-danger dark:hover:text-red-300"
                            >
                              Desactivar
                            </button>
                          )}
                        </li>
                      ))
                    )}
                  </ul>
                )}

                {basalTab === "ESTUDIOS" && (
                  <div className="space-y-3">
                    {canWrite && (
                      <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-clinical-teal/50 bg-teal-50/40 px-3 py-2.5 text-xs font-semibold text-clinical-teal hover:bg-teal-50 dark:border-teal-700 dark:bg-teal-950/30 dark:text-teal-300">
                        <Upload className="h-4 w-4" aria-hidden="true" />
                        <span>
                          {uploadingStudy ? "Subiendo estudio..." : "Subir Estudio Clínico (PDF/JPG/PNG ≤ 10 MB)"}
                        </span>
                        <input
                          type="file"
                          accept="application/pdf,image/jpeg,image/png"
                          disabled={uploadingStudy}
                          onChange={(e) => void handleUploadClinicalStudy(e)}
                          className="sr-only"
                        />
                      </label>
                    )}

                    {hce.adjuntos_clinicos.length === 0 ? (
                      <p className="text-xs text-slate-500">Sin estudios clínicos adjuntos.</p>
                    ) : (
                      <ul className="space-y-2">
                        {hce.adjuntos_clinicos.map((doc) => (
                          <li
                            key={doc.id_documento}
                            className="flex items-center justify-between gap-2 rounded-lg border border-clinical-border p-3 dark:border-slate-800"
                          >
                            <div className="flex items-start gap-2 min-w-0">
                              <FileText className="mt-0.5 h-4 w-4 shrink-0 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                              <div className="min-w-0">
                                <div className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                                  {doc.nombre_archivo_original}
                                </div>
                                <div className="text-xs text-slate-500">
                                  {formatBytes(doc.tamano_bytes)} · {formatDateTimeAR(doc.created_at)}
                                </div>
                              </div>
                            </div>
                            <button
                              type="button"
                              onClick={() => void handleOpenStudy(doc.id_documento)}
                              className="inline-flex shrink-0 items-center gap-1 rounded-md border border-clinical-border px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200"
                            >
                              <ExternalLink className="h-3 w-3" aria-hidden="true" />
                              Ver (5m)
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>
            </div>
          </section>

          {/* Right Column: Current Evolution Editor + Immutable History & Addenda */}
          <section className="space-y-5 xl:col-span-7">
            {/* Pending Drafts Recovery Strip (H-01 / CA-04) */}
            {canWrite && hce.borradores_pendientes.length > 0 && (
              <div className="rounded-xl border border-amber-300 bg-clinical-amber-soft/70 p-4 dark:border-amber-700 dark:bg-amber-950/30">
                <div className="text-xs font-bold uppercase tracking-wide text-clinical-amber dark:text-amber-300">
                  Borradores pendientes de cierre ({hce.borradores_pendientes.length} · H-01)
                </div>
                <ul className="mt-2 space-y-2">
                  {hce.borradores_pendientes.map((draft) => (
                    <li
                      key={draft.id_entrada}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-white px-3 py-2 text-xs dark:border-amber-800 dark:bg-slate-900"
                    >
                      <div className="min-w-0">
                        <div className="font-semibold text-slate-900 dark:text-slate-100">
                          {draft.motivo_consulta}
                        </div>
                        <div className="text-slate-500 tabular-nums">
                          Última actualización: {formatDateTimeAR(draft.updated_at)}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => loadDraftIntoEditor(draft)}
                        className="rounded-md bg-amber-600 px-3 py-1 font-semibold text-white hover:bg-amber-700"
                      >
                        Retomar borrador
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Current Evolution Editor (Exclusive MEDICO) */}
            {canWrite && (
              <div className="rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-clinical-border pb-3 dark:border-slate-800">
                  <div>
                    <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
                      Evolución Clínica Actual
                    </h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Protegida con autoguardado automático ante timeout de 30 min (H-01).
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {import.meta.env.VITE_DEMO_MODE === "true" && (
                      <>
                        <button
                          type="button"
                          onClick={() => simulateDemoWarning()}
                          className="rounded-md border border-amber-300 bg-amber-50 px-2 py-1 text-[11px] font-semibold text-amber-900 hover:bg-amber-100 dark:border-amber-700 dark:bg-amber-950/60 dark:text-amber-200"
                        >
                          Simular Aviso 28m
                        </button>
                        <button
                          type="button"
                          onClick={() => void simulateDemoTimeout()}
                          className="rounded-md border border-slate-300 bg-slate-50 px-2 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                        >
                          Simular Timeout 30m (H-01)
                        </button>
                      </>
                    )}
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        draftDirty
                          ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200"
                          : activeDraftId
                            ? "bg-teal-100 text-teal-900 dark:bg-teal-950 dark:text-teal-200"
                            : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                      }`}
                    >
                      {draftDirty
                        ? "Cambios sin guardar"
                        : activeDraftId
                          ? "Borrador guardado"
                          : "Nueva evolución"}
                    </span>
                  </div>
                </div>

                <div className="mt-4 space-y-3">
                  <div>
                    <label htmlFor="hce-motivo" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                      Motivo de consulta *
                    </label>
                    <input
                      id="hce-motivo"
                      type="text"
                      value={motivoConsulta}
                      onChange={(e) => {
                        setMotivoConsulta(e.target.value);
                        setDraftDirty(true);
                      }}
                      placeholder="Ej. Control cardiológico anual / Hipertensión arterial"
                      className="mt-1 w-full rounded-lg border border-clinical-border bg-white px-3 py-2 text-sm text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                    />
                  </div>

                  <div>
                    <label htmlFor="hce-evolucion" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                      Evolución / Examen físico / Conducta *
                    </label>
                    <textarea
                      id="hce-evolucion"
                      rows={6}
                      value={evolucionTexto}
                      onChange={(e) => {
                        setEvolucionTexto(e.target.value);
                        setDraftDirty(true);
                      }}
                      placeholder="Redactá la evolución clínica..."
                      className="mt-1 w-full rounded-lg border border-clinical-border bg-white px-3 py-2 text-sm leading-relaxed text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                    />
                  </div>

                  {confirmCloseOpen ? (
                    <div className="rounded-lg border border-amber-300 bg-clinical-amber-soft p-3.5 text-xs dark:border-amber-700 dark:bg-amber-950/50">
                      <p className="font-semibold text-amber-950 dark:text-amber-100">
                        ¿Confirmás firmar y cerrar esta evolución como CERRADA_INMUTABLE (RN-03)?
                      </p>
                      <p className="mt-1 text-amber-900 dark:text-amber-200">
                        Se estampará tu matrícula ({user?.numero_matricula}) y el registro no podrá
                        editarse ni eliminarse; correcciones futuras se agregan únicamente como Adendas.
                      </p>
                      <div className="mt-3 flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setConfirmCloseOpen(false)}
                          className="rounded-md border border-clinical-border bg-white px-3 py-1.5 font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                        >
                          Cancelar
                        </button>
                        <button
                          type="button"
                          disabled={savingDraft}
                          onClick={() => void handleCloseImmutable()}
                          className="rounded-md bg-clinical-teal px-3.5 py-1.5 font-semibold text-white hover:bg-teal-800 dark:bg-teal-700"
                        >
                          Sí, Firmar y Cerrar Inmutable
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="flex flex-wrap items-center justify-end gap-2.5 pt-1">
                      <button
                        type="button"
                        disabled={savingDraft}
                        onClick={() => void handleSaveDraft()}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-clinical-border bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                      >
                        <Save className="h-3.5 w-3.5" aria-hidden="true" />
                        Guardar Borrador
                      </button>
                      <button
                        type="button"
                        disabled={savingDraft || !motivoConsulta.trim() || !evolucionTexto.trim()}
                        onClick={() => setConfirmCloseOpen(true)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-clinical-teal px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-700 dark:hover:bg-teal-600"
                      >
                        <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                        Cerrar Inmutable
                      </button>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Chronological Closed Evolutions + Addenda (RN-03) */}
            <div className="rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="border-b border-clinical-border px-5 py-3.5 dark:border-slate-800">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Evoluciones Previas Cerradas ({hce.evoluciones.length})
                </h2>
              </div>

              {hce.evoluciones.length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-500">
                  Aún no existen evoluciones cerradas para este paciente.
                </div>
              ) : (
                <div className="divide-y divide-clinical-border dark:divide-slate-800">
                  {hce.evoluciones.map((ev) => (
                    <article key={ev.id_entrada} className="p-5">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <h3 className="text-sm font-bold text-slate-900 dark:text-slate-50">
                            {ev.motivo_consulta}
                          </h3>
                          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                            <span className="tabular-nums">{formatDateTimeAR(ev.fecha_hora_registro)}</span> ·{" "}
                            {ev.profesional_nombre ?? "Profesional"} ·{" "}
                            <span className="font-mono font-semibold text-slate-700 dark:text-slate-300">
                              Matrícula {ev.matricula_profesional_firma ?? "—"}
                            </span>
                          </p>
                        </div>

                        <div className="flex items-center gap-2">
                          <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-teal-800 ring-1 ring-inset ring-teal-200 dark:bg-teal-950/60 dark:text-teal-200 dark:ring-teal-800">
                            <Lock className="h-3 w-3" aria-hidden="true" />
                            Inmutable
                          </span>
                          {canWrite && (
                            <button
                              type="button"
                              onClick={() =>
                                setAddendumParentId((cur) => (cur === ev.id_entrada ? null : ev.id_entrada))
                              }
                              className="inline-flex items-center gap-1 rounded-md border border-clinical-border px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                            >
                              <FilePlus2 className="h-3 w-3" aria-hidden="true" />
                              + Adenda
                            </button>
                          )}
                        </div>
                      </div>

                      <p className="mt-3 max-w-[75ch] whitespace-pre-wrap text-sm leading-relaxed text-slate-800 dark:text-slate-200">
                        {ev.evolucion_texto}
                      </p>

                      {/* Inline Addendum Form */}
                      {addendumParentId === ev.id_entrada && canWrite && (
                        <form
                          onSubmit={(e) => void handleCreateAddendum(e)}
                          className="mt-4 space-y-2.5 rounded-lg border border-clinical-teal/40 bg-teal-50/30 p-3.5 dark:border-teal-800 dark:bg-teal-950/20"
                        >
                          <div className="text-xs font-semibold text-clinical-teal dark:text-teal-300">
                            Nueva Adenda vinculada (RN-03 — inmutable al registrar)
                          </div>
                          <input
                            type="text"
                            value={addendumMotivo}
                            onChange={(e) => setAddendumMotivo(e.target.value)}
                            placeholder="Título de la adenda"
                            className="w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                          />
                          <textarea
                            rows={3}
                            required
                            value={addendumTexto}
                            onChange={(e) => setAddendumTexto(e.target.value)}
                            placeholder="Aclaración o rectificación clínica..."
                            className="w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
                          />
                          <div className="flex justify-end gap-2">
                            <button
                              type="button"
                              onClick={() => setAddendumParentId(null)}
                              className="rounded-md border border-clinical-border bg-white px-3 py-1 text-xs font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
                            >
                              Cancelar
                            </button>
                            <button
                              type="submit"
                              disabled={savingAddendum}
                              className="rounded-md bg-clinical-teal px-3 py-1 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-700"
                            >
                              {savingAddendum ? "Firmando..." : "Registrar Adenda"}
                            </button>
                          </div>
                        </form>
                      )}

                      {/* Linked Addenda */}
                      {ev.adendas.length > 0 && (
                        <div className="mt-4 space-y-2 border-t border-dashed border-clinical-border pt-3 dark:border-slate-800">
                          {ev.adendas.map((ad) => (
                            <div
                              key={ad.id_entrada}
                              className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-700 dark:bg-slate-950/60"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                                <span className="font-semibold text-slate-800 dark:text-slate-100">
                                  Adenda · {ad.motivo_consulta}
                                </span>
                                <span className="font-mono text-[11px] tabular-nums text-slate-500">
                                  {formatDateTimeAR(ad.fecha_hora_registro)} · {ad.matricula_profesional_firma}
                                </span>
                              </div>
                              <p className="mt-1.5 whitespace-pre-wrap text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                                {ad.evolucion_texto}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              )}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
