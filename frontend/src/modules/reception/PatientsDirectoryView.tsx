import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ClipboardList,
  Edit3,
  Paperclip,
  RefreshCw,
  Search,
  UserPlus,
  Users,
} from "lucide-react";

import { QuickAddPatientModal } from "../../components/QuickAddPatientModal";
import { TableSkeleton } from "../../components/Skeleton";
import { useAuth } from "../../context/AuthContext";
import { apiListPatients, apiUpdatePatient } from "../../lib/api";
import type { PacienteResponse } from "../../types/api";
import { AdminAttachmentsDrawer } from "./AdminAttachmentsDrawer";

interface PatientsDirectoryViewProps {
  refreshSignal?: number;
}

export function PatientsDirectoryView({ refreshSignal = 0 }: PatientsDirectoryViewProps) {
  const { token, user } = useAuth();
  const navigate = useNavigate();

  const [patients, setPatients] = useState<PacienteResponse[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [addOpen, setAddOpen] = useState(false);
  const [attPatient, setAttPatient] = useState<PacienteResponse | null>(null);
  const [editing, setEditing] = useState<PacienteResponse | null>(null);
  const [editForm, setEditForm] = useState({
    nombre_completo: "",
    telefono_whatsapp: "",
    obra_social_prepaga: "",
    nro_afiliado: "",
    email: "",
  });
  const [savingEdit, setSavingEdit] = useState(false);

  const canReadHce = user?.rol === "MEDICO" || Boolean(user?.permiso_hce_especial);

  const loadPatients = useCallback(
    async (searchText?: string) => {
      if (!token) return;
      setLoading(true);
      setError(null);
      try {
        const cleaned = (searchText ?? query).trim();
        const isDniSearch = /^\d{3,}$/.test(cleaned);
        const list = await apiListPatients(
          token,
          cleaned ? (isDniSearch ? { dni: cleaned } : { q: cleaned }) : { limit: 100 }
        );
        setPatients(list);
      } catch (err) {
        setError(err instanceof Error ? err.message : "No se pudo cargar el padrón de pacientes.");
      } finally {
        setLoading(false);
      }
    },
    [token, query]
  );

  useEffect(() => {
    void loadPatients();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshSignal]);

  const handleSearch = (e: FormEvent) => {
    e.preventDefault();
    void loadPatients(query);
  };

  const startEdit = (p: PacienteResponse) => {
    setEditing(p);
    setEditForm({
      nombre_completo: p.nombre_completo,
      telefono_whatsapp: p.telefono_whatsapp,
      obra_social_prepaga: p.obra_social_prepaga ?? "",
      nro_afiliado: p.nro_afiliado ?? "",
      email: p.email ?? "",
    });
  };

  const handleSaveEdit = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !editing) return;
    setSavingEdit(true);
    setError(null);
    try {
      const updated = await apiUpdatePatient(token, editing.id_paciente, {
        nombre_completo: editForm.nombre_completo.trim(),
        telefono_whatsapp: editForm.telefono_whatsapp.trim(),
        obra_social_prepaga: editForm.obra_social_prepaga.trim() || null,
        nro_afiliado: editForm.nro_afiliado.trim() || null,
        email: editForm.email.trim() || null,
      });
      setPatients((prev) => prev.map((p) => (p.id_paciente === updated.id_paciente ? updated : p)));
      setEditing(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo actualizar la ficha administrativa.");
    } finally {
      setSavingEdit(false);
    }
  };

  const openHce = (patientId: string) => {
    if (user?.rol === "MEDICO") {
      navigate(`/medico/hce/${patientId}`);
    } else {
      navigate(`/recepcion/hce/${patientId}`);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-clinical-border pb-4 dark:border-slate-800">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-50">
            Padrón de Pacientes
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            Búsqueda rápida por DNI indexado o nombre, ficha administrativa y acceso a documentos.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setAddOpen(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-clinical-teal px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 dark:bg-teal-600 dark:hover:bg-teal-500"
        >
          <UserPlus className="h-4 w-4" aria-hidden="true" />
          + Agregar Paciente
        </button>
      </div>

      <form onSubmit={handleSearch} className="flex flex-wrap items-center gap-2.5">
        <div className="relative flex-1 min-w-[240px]">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Buscar por DNI (ej. 30111222) o apellido y nombre..."
            className="w-full rounded-lg border border-clinical-border bg-white py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          />
        </div>
        <button
          type="submit"
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 dark:bg-slate-700 dark:hover:bg-slate-600"
        >
          Buscar
        </button>
        <button
          type="button"
          onClick={() => {
            setQuery("");
            void loadPatients("");
          }}
          className="inline-flex items-center gap-1.5 rounded-lg border border-clinical-border bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Actualizar
        </button>
      </form>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-clinical-danger-soft px-4 py-3 text-sm text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {editing && (
        <form
          onSubmit={(e) => void handleSaveEdit(e)}
          className="rounded-xl border border-clinical-teal/40 bg-white p-5 shadow-sm dark:border-teal-800 dark:bg-slate-900"
        >
          <div className="flex items-center justify-between border-b border-clinical-border pb-3 dark:border-slate-800">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
              Editar ficha administrativa · DNI {editing.dni}
            </h2>
            <button
              type="button"
              onClick={() => setEditing(null)}
              className="text-xs font-medium text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            >
              Cancelar
            </button>
          </div>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Nombre completo
              </label>
              <input
                type="text"
                required
                value={editForm.nombre_completo}
                onChange={(e) => setEditForm((f) => ({ ...f, nombre_completo: e.target.value }))}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                WhatsApp
              </label>
              <input
                type="tel"
                required
                value={editForm.telefono_whatsapp}
                onChange={(e) => setEditForm((f) => ({ ...f, telefono_whatsapp: e.target.value }))}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm tabular-nums dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Obra Social / Prepaga
              </label>
              <input
                type="text"
                value={editForm.obra_social_prepaga}
                onChange={(e) => setEditForm((f) => ({ ...f, obra_social_prepaga: e.target.value }))}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Nro. Afiliado
              </label>
              <input
                type="text"
                value={editForm.nro_afiliado}
                onChange={(e) => setEditForm((f) => ({ ...f, nro_afiliado: e.target.value }))}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm tabular-nums dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                Email
              </label>
              <input
                type="email"
                value={editForm.email}
                onChange={(e) => setEditForm((f) => ({ ...f, email: e.target.value }))}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
          </div>
          <div className="mt-4 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setEditing(null)}
              className="rounded-md border border-clinical-border px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200"
            >
              Descartar
            </button>
            <button
              type="submit"
              disabled={savingEdit}
              className="rounded-md bg-clinical-teal px-4 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-600"
            >
              {savingEdit ? "Guardando..." : "Guardar ficha"}
            </button>
          </div>
        </form>
      )}

      <section className="overflow-hidden rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
        {loading ? (
          <TableSkeleton rows={6} cols={5} />
        ) : patients.length === 0 ? (
          <div className="p-10 text-center">
            <Users className="mx-auto h-7 w-7 text-slate-400" aria-hidden="true" />
            <p className="mt-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
              No se encontraron pacientes
            </p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Probá con otro DNI o registrá un paciente nuevo con el botón "+ Agregar Paciente".
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-clinical-border bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                  <th className="px-4 py-3">DNI</th>
                  <th className="px-4 py-3">Paciente</th>
                  <th className="px-4 py-3">WhatsApp</th>
                  <th className="px-4 py-3">Cobertura</th>
                  <th className="px-4 py-3 text-right">Acciones</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-clinical-border dark:divide-slate-800">
                {patients.map((p) => (
                  <tr key={p.id_paciente} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-3 font-mono text-xs font-semibold tabular-nums text-slate-700 dark:text-slate-200">
                      {p.dni}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900 dark:text-slate-100">{p.nombre_completo}</div>
                      {p.email && <div className="text-xs text-slate-500 dark:text-slate-400">{p.email}</div>}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs tabular-nums text-slate-600 dark:text-slate-300">
                      {p.telefono_whatsapp}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700 dark:text-slate-300">
                      {p.obra_social_prepaga ? (
                        <>
                          <span className="font-medium">{p.obra_social_prepaga}</span>
                          {p.nro_afiliado && (
                            <span className="ml-1.5 text-slate-500 tabular-nums">({p.nro_afiliado})</span>
                          )}
                        </>
                      ) : (
                        <span className="text-slate-400">Particular</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap justify-end gap-1.5">
                        {canReadHce && (
                          <button
                            type="button"
                            onClick={() => openHce(p.id_paciente)}
                            className="inline-flex items-center gap-1 rounded-md bg-clinical-teal px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-600 dark:hover:bg-teal-500"
                          >
                            <ClipboardList className="h-3.5 w-3.5" aria-hidden="true" />
                            {user?.rol === "MEDICO" ? "Abrir HCE" : "Ver HCE (Lectura)"}
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setAttPatient(p)}
                          className="inline-flex items-center gap-1 rounded-md border border-clinical-border px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                        >
                          <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />
                          Adjuntos
                        </button>
                        <button
                          type="button"
                          onClick={() => startEdit(p)}
                          className="inline-flex items-center gap-1 rounded-md border border-clinical-border px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                        >
                          <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                          Editar
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {addOpen && (
        <QuickAddPatientModal
          onClose={() => setAddOpen(false)}
          onCreated={() => {
            setAddOpen(false);
            void loadPatients();
          }}
        />
      )}

      {attPatient && (
        <AdminAttachmentsDrawer
          patientId={attPatient.id_paciente}
          patientName={attPatient.nombre_completo}
          onClose={() => setAttPatient(null)}
        />
      )}
    </div>
  );
}
