import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  Headset,
  Plus,
  ShieldCheck,
  Stethoscope,
  Trash2,
  UserPlus,
} from "lucide-react";

import { TableSkeleton } from "../../components/Skeleton";
import { useAuth } from "../../context/AuthContext";
import {
  apiAdminCreateSchedule,
  apiAdminCreateSpecialty,
  apiAdminCreateUser,
  apiAdminDeleteSchedule,
  apiAdminListSchedules,
  apiAdminListSpecialties,
  apiAdminListUsers,
  apiAdminUpdateUser,
} from "../../lib/api";
import { DAYS_OF_WEEK_ES } from "../../lib/format";
import type {
  AgendaResponse,
  EspecialidadResponse,
  RolUsuario,
  UserPublic,
} from "../../types/api";

type AdminUsersTab = "USUARIOS" | "AGENDAS_BASE";

function RoleBadge({ user }: { user: UserPublic }) {
  if (user.rol === "ADMIN") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-800 ring-1 ring-inset ring-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:ring-amber-800">
        <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        ADMIN
      </span>
    );
  }
  if (user.rol === "MEDICO") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-semibold text-teal-800 ring-1 ring-inset ring-teal-200 dark:bg-teal-950/60 dark:text-teal-200 dark:ring-teal-800">
        <Stethoscope className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        MEDICO
      </span>
    );
  }
  if (user.permiso_hce_especial) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-800 ring-1 ring-inset ring-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-200 dark:ring-indigo-800">
        <ClipboardCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        RECEPCIONISTA · HCE
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-sky-50 px-2.5 py-0.5 text-xs font-semibold text-sky-800 ring-1 ring-inset ring-sky-200 dark:bg-sky-950/60 dark:text-sky-200 dark:ring-sky-800">
      <Headset className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      RECEPCIONISTA
    </span>
  );
}

export function AdminUsersView() {
  const { token } = useAuth();
  const [tab, setTab] = useState<AdminUsersTab>("USUARIOS");
  const [users, setUsers] = useState<UserPublic[]>([]);
  const [specialties, setSpecialties] = useState<EspecialidadResponse[]>([]);
  const [schedules, setSchedules] = useState<AgendaResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  // Create user form
  const [showUserForm, setShowUserForm] = useState(false);
  const [userForm, setUserForm] = useState({
    email: "",
    nombre_completo: "",
    password: "",
    rol: "MEDICO" as RolUsuario,
    numero_matricula: "",
    permiso_hce_especial: false,
  });
  const [savingUser, setSavingUser] = useState(false);

  // Specialty & Schedule forms
  const [specName, setSpecName] = useState("");
  const [specDesc, setSpecDesc] = useState("");
  const [schedForm, setSchedForm] = useState({
    id_profesional: "",
    id_especialidad: "",
    dia_semana: 0,
    hora_inicio: "09:00",
    hora_fin: "13:00",
    duracion_minutos: 30,
  });

  const loadAll = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const [uList, spList, scList] = await Promise.all([
        apiAdminListUsers(token),
        apiAdminListSpecialties(token),
        apiAdminListSchedules(token),
      ]);
      setUsers(uList);
      setSpecialties(spList);
      setSchedules(scList);
      const medicos = uList.filter((u) => u.rol === "MEDICO" && u.activo);
      setSchedForm((prev) => ({
        ...prev,
        id_profesional: prev.id_profesional || medicos[0]?.id_usuario || "",
        id_especialidad: prev.id_especialidad || spList[0]?.id_especialidad || "",
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo cargar la configuración de usuarios.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleCreateUser = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    if (userForm.rol === "MEDICO" && !userForm.numero_matricula.trim()) {
      setError("RN-07: Todo usuario con rol MEDICO requiere número de matrícula obligatorio.");
      return;
    }
    setSavingUser(true);
    setError(null);
    setFeedback(null);
    try {
      await apiAdminCreateUser(token, {
        email: userForm.email.trim(),
        nombre_completo: userForm.nombre_completo.trim(),
        password: userForm.password,
        rol: userForm.rol,
        numero_matricula: userForm.rol === "MEDICO" ? userForm.numero_matricula.trim() : null,
        permiso_hce_especial: userForm.rol === "RECEPCIONISTA" ? userForm.permiso_hce_especial : false,
      });
      setFeedback(`Usuario ${userForm.email} creado correctamente.`);
      setShowUserForm(false);
      setUserForm({
        email: "",
        nombre_completo: "",
        password: "",
        rol: "MEDICO",
        numero_matricula: "",
        permiso_hce_especial: false,
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo crear el usuario.");
    } finally {
      setSavingUser(false);
    }
  };

  const toggleUserFlag = async (u: UserPublic, field: "activo" | "permiso_hce_especial") => {
    if (!token) return;
    setError(null);
    try {
      const updated = await apiAdminUpdateUser(token, u.id_usuario, { [field]: !u[field] });
      setUsers((prev) => prev.map((x) => (x.id_usuario === updated.id_usuario ? updated : x)));
      setFeedback(`Usuario ${updated.email} actualizado.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo actualizar el usuario.");
    }
  };

  const handleCreateSpecialty = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !specName.trim()) return;
    setError(null);
    try {
      await apiAdminCreateSpecialty(token, { nombre: specName.trim(), descripcion: specDesc.trim() || null });
      setSpecName("");
      setSpecDesc("");
      setFeedback("Especialidad médica registrada.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo crear la especialidad.");
    }
  };

  const handleCreateSchedule = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !schedForm.id_profesional || !schedForm.id_especialidad) return;
    setError(null);
    try {
      await apiAdminCreateSchedule(token, {
        id_profesional: schedForm.id_profesional,
        id_especialidad: schedForm.id_especialidad,
        dia_semana: Number(schedForm.dia_semana),
        hora_inicio: `${schedForm.hora_inicio}:00`,
        hora_fin: `${schedForm.hora_fin}:00`,
        duracion_minutos: Number(schedForm.duracion_minutos),
      });
      setFeedback("Franja horaria base agregada (RF-01).");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo crear la franja horaria.");
    }
  };

  const handleDeleteSchedule = async (agendaId: string) => {
    if (!token) return;
    try {
      await apiAdminDeleteSchedule(token, agendaId);
      setSchedules((prev) => prev.filter((s) => s.id_agenda !== agendaId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo eliminar la franja.");
    }
  };

  const doctors = users.filter((u) => u.rol === "MEDICO" && u.activo);

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-clinical-border pb-4 dark:border-slate-800">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-50">
            Usuarios, Matrículas y Agendas Base
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            Alta de personal interno con matrícula obligatoria (RN-07), permisos ABAC HCE y franjas base (RF-01).
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-lg border border-clinical-border bg-white p-0.5 dark:border-slate-700 dark:bg-slate-900">
            <button
              type="button"
              onClick={() => {
                setTab("USUARIOS");
                setError(null);
                setFeedback(null);
              }}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                tab === "USUARIOS"
                  ? "bg-clinical-teal text-white dark:bg-teal-600"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-300"
              }`}
            >
              Usuarios y Matrículas
            </button>
            <button
              type="button"
              onClick={() => {
                setTab("AGENDAS_BASE");
                setError(null);
                setFeedback(null);
              }}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                tab === "AGENDAS_BASE"
                  ? "bg-clinical-teal text-white dark:bg-teal-600"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-300"
              }`}
            >
              Especialidades y Agendas Base
            </button>
          </div>
          {tab === "USUARIOS" && (
            <button
              type="button"
              onClick={() => setShowUserForm((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-clinical-teal px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-600"
            >
              <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
              Nuevo Usuario
            </button>
          )}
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

      {feedback && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-lg border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-900 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-200"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{feedback}</span>
        </div>
      )}

      {tab === "USUARIOS" && (
        <>
          {showUserForm && (
            <form
              onSubmit={(e) => void handleCreateUser(e)}
              className="rounded-xl border border-clinical-teal/40 bg-white p-5 shadow-sm dark:border-teal-800 dark:bg-slate-900"
            >
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
                Alta de Usuario Interno
              </h2>
              <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                    Nombre completo *
                  </label>
                  <input
                    type="text"
                    required
                    value={userForm.nombre_completo}
                    onChange={(e) => setUserForm((f) => ({ ...f, nombre_completo: e.target.value }))}
                    className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                    Email institucional *
                  </label>
                  <input
                    type="email"
                    required
                    value={userForm.email}
                    onChange={(e) => setUserForm((f) => ({ ...f, email: e.target.value }))}
                    className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                    Contraseña inicial *
                  </label>
                  <input
                    type="password"
                    required
                    minLength={8}
                    placeholder="Mayúscula, minúscula y número"
                    value={userForm.password}
                    onChange={(e) => setUserForm((f) => ({ ...f, password: e.target.value }))}
                    className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                    Rol *
                  </label>
                  <select
                    value={userForm.rol}
                    onChange={(e) =>
                      setUserForm((f) => ({
                        ...f,
                        rol: e.target.value as RolUsuario,
                        permiso_hce_especial: false,
                      }))
                    }
                    className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                  >
                    <option value="MEDICO">MEDICO (requiere matrícula RN-07)</option>
                    <option value="RECEPCIONISTA">RECEPCIONISTA</option>
                    <option value="ADMIN">ADMIN (sin acceso a pacientes)</option>
                  </select>
                </div>

                {userForm.rol === "MEDICO" && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300">
                      Matrícula Médica (RN-07) *
                    </label>
                    <input
                      type="text"
                      required
                      placeholder="Ej. MN-145820"
                      value={userForm.numero_matricula}
                      onChange={(e) => setUserForm((f) => ({ ...f, numero_matricula: e.target.value }))}
                      className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 font-mono text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>
                )}

                {userForm.rol === "RECEPCIONISTA" && (
                  <label className="flex items-center gap-2 self-end pb-2 text-xs font-medium text-slate-700 dark:text-slate-200">
                    <input
                      type="checkbox"
                      checked={userForm.permiso_hce_especial}
                      onChange={(e) =>
                        setUserForm((f) => ({ ...f, permiso_hce_especial: e.target.checked }))
                      }
                      className="h-4 w-4 rounded border-slate-300 text-clinical-teal"
                    />
                    Permiso HCE Especial (solo lectura auditada)
                  </label>
                )}
              </div>

              <div className="mt-4 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowUserForm(false)}
                  className="rounded-md border border-clinical-border px-3 py-1.5 text-xs font-medium text-slate-600 dark:border-slate-700 dark:text-slate-300"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={savingUser}
                  className="rounded-md bg-clinical-teal px-4 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-600"
                >
                  {savingUser ? "Creando..." : "Crear Usuario"}
                </button>
              </div>
            </form>
          )}

          <section className="overflow-hidden rounded-xl border border-clinical-border bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
            {loading ? (
              <TableSkeleton rows={5} cols={5} />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-clinical-border bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
                      <th className="px-4 py-3">Usuario</th>
                      <th className="px-4 py-3">Rol</th>
                      <th className="px-4 py-3">Matrícula (RN-07)</th>
                      <th className="px-4 py-3">Permiso HCE (ABAC)</th>
                      <th className="px-4 py-3 text-right">Estado</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-clinical-border dark:divide-slate-800">
                    {users.map((u) => (
                      <tr key={u.id_usuario} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                        <td className="px-4 py-3">
                          <div className="font-medium text-slate-900 dark:text-slate-100">
                            {u.nombre_completo}
                          </div>
                          <div className="text-xs text-slate-500">{u.email}</div>
                        </td>
                        <td className="px-4 py-3">
                          <RoleBadge user={u} />
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-slate-700 dark:text-slate-300">
                          {u.numero_matricula ?? "—"}
                        </td>
                        <td className="px-4 py-3">
                          {u.rol === "RECEPCIONISTA" ? (
                            <button
                              type="button"
                              onClick={() => void toggleUserFlag(u, "permiso_hce_especial")}
                              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${
                                u.permiso_hce_especial
                                  ? "bg-teal-50 text-teal-800 ring-teal-200 dark:bg-teal-950/60 dark:text-teal-200 dark:ring-teal-800"
                                  : "bg-slate-100 text-slate-600 ring-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:ring-slate-700"
                              }`}
                            >
                              {u.permiso_hce_especial ? "Lectura HCE Activa" : "Sin acceso HCE"}
                            </button>
                          ) : u.rol === "MEDICO" ? (
                            <span className="text-xs font-medium text-teal-700 dark:text-teal-300">
                              Lectura y Escritura
                            </span>
                          ) : (
                            <span className="text-xs font-medium text-slate-400">Bloqueado (CA-03)</span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => void toggleUserFlag(u, "activo")}
                            className={`rounded-md border px-2.5 py-1 text-xs font-semibold ${
                              u.activo
                                ? "border-teal-200 bg-teal-50 text-teal-800 dark:border-teal-800 dark:bg-teal-950/50 dark:text-teal-200"
                                : "border-red-200 bg-red-50 text-red-700 dark:border-red-800 dark:bg-red-950/50 dark:text-red-300"
                            }`}
                          >
                            {u.activo ? "Activo" : "Inactivo"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}

      {tab === "AGENDAS_BASE" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <section className="space-y-4 rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-5">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
              Especialidades Médicas ({specialties.length})
            </h2>
            <form onSubmit={(e) => void handleCreateSpecialty(e)} className="space-y-2.5">
              <input
                type="text"
                required
                placeholder="Nombre de especialidad (ej. Dermatología)"
                value={specName}
                onChange={(e) => setSpecName(e.target.value)}
                className="w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="Descripción breve (opcional)"
                  value={specDesc}
                  onChange={(e) => setSpecDesc(e.target.value)}
                  className="flex-1 rounded-md border border-clinical-border bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
                <button
                  type="submit"
                  className="inline-flex items-center gap-1 rounded-md bg-clinical-teal px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-600"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Agregar
                </button>
              </div>
            </form>
            <ul className="divide-y divide-clinical-border text-sm dark:divide-slate-800">
              {specialties.map((s) => (
                <li key={s.id_especialidad} className="flex items-center justify-between py-2.5">
                  <div>
                    <div className="font-medium text-slate-900 dark:text-slate-100">{s.nombre}</div>
                    {s.descripcion && <div className="text-xs text-slate-500">{s.descripcion}</div>}
                  </div>
                  <span className="text-xs font-semibold text-teal-700 dark:text-teal-300">
                    {s.activa ? "Activa" : "Inactiva"}
                  </span>
                </li>
              ))}
            </ul>
          </section>

          <section className="space-y-4 rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-7">
            <div className="flex items-center gap-2">
              <CalendarClock className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
                Franjas Horarias Base por Profesional ({schedules.length})
              </h2>
            </div>

            <form onSubmit={(e) => void handleCreateSchedule(e)} className="grid gap-2.5 sm:grid-cols-3">
              <select
                value={schedForm.id_profesional}
                onChange={(e) => setSchedForm((f) => ({ ...f, id_profesional: e.target.value }))}
                className="rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                {doctors.map((d) => (
                  <option key={d.id_usuario} value={d.id_usuario}>
                    {d.nombre_completo}
                  </option>
                ))}
              </select>
              <select
                value={schedForm.id_especialidad}
                onChange={(e) => setSchedForm((f) => ({ ...f, id_especialidad: e.target.value }))}
                className="rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                {specialties.map((s) => (
                  <option key={s.id_especialidad} value={s.id_especialidad}>
                    {s.nombre}
                  </option>
                ))}
              </select>
              <select
                value={schedForm.dia_semana}
                onChange={(e) => setSchedForm((f) => ({ ...f, dia_semana: Number(e.target.value) }))}
                className="rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              >
                {DAYS_OF_WEEK_ES.map((day, idx) => (
                  <option key={day} value={idx}>
                    {day}
                  </option>
                ))}
              </select>
              <input
                type="time"
                value={schedForm.hora_inicio}
                onChange={(e) => setSchedForm((f) => ({ ...f, hora_inicio: e.target.value }))}
                className="rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
              />
              <input
                type="time"
                value={schedForm.hora_fin}
                onChange={(e) => setSchedForm((f) => ({ ...f, hora_fin: e.target.value }))}
                className="rounded-md border border-clinical-border bg-white px-2.5 py-1.5 text-xs tabular-nums dark:border-slate-700 dark:bg-slate-950"
              />
              <button
                type="submit"
                className="rounded-md bg-clinical-teal px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 dark:bg-teal-600"
              >
                + Agregar Franja
              </button>
            </form>

            <div className="divide-y divide-clinical-border text-xs dark:divide-slate-800">
              {schedules.map((sc) => (
                <div key={sc.id_agenda} className="flex items-center justify-between py-2.5">
                  <div>
                    <span className="font-semibold text-slate-900 dark:text-slate-100">
                      {sc.profesional_nombre}
                    </span>{" "}
                    · {sc.especialidad_nombre} ·{" "}
                    <span className="font-medium text-clinical-teal dark:text-teal-300">
                      {DAYS_OF_WEEK_ES[sc.dia_semana]} {sc.hora_inicio.slice(0, 5)}–{sc.hora_fin.slice(0, 5)}
                    </span>{" "}
                    ({sc.duracion_minutos} min)
                  </div>
                  <button
                    type="button"
                    aria-label="Eliminar franja horaria"
                    onClick={() => void handleDeleteSchedule(sc.id_agenda)}
                    className="rounded p-1 text-slate-400 hover:bg-red-50 hover:text-clinical-danger dark:hover:bg-red-950"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
