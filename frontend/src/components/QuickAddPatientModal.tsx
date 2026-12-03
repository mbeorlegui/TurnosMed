import { useState, type FormEvent } from "react";
import { AlertCircle, UserPlus, X } from "lucide-react";

import { useAuth } from "../context/AuthContext";
import { apiCreatePatient } from "../lib/api";
import type { PacienteResponse } from "../types/api";

interface QuickAddPatientModalProps {
  onClose: () => void;
  onCreated: (patient: PacienteResponse) => void;
}

export function QuickAddPatientModal({ onClose, onCreated }: QuickAddPatientModalProps) {
  const { token } = useAuth();
  const [dni, setDni] = useState("");
  const [nombre, setNombre] = useState("");
  const [telefono, setTelefono] = useState("+54911");
  const [email, setEmail] = useState("");
  const [obraSocial, setObraSocial] = useState("");
  const [nroAfiliado, setNroAfiliado] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;

    const digits = dni.replace(/\D/g, "");
    if (digits.length < 6) {
      setError("El DNI debe tener al menos 6 dígitos numéricos.");
      return;
    }
    if (nombre.trim().length < 2) {
      setError("Ingresá el nombre y apellido completo del paciente.");
      return;
    }

    setSaving(true);
    setError(null);
    try {
      const created = await apiCreatePatient(token, {
        dni: digits,
        nombre_completo: nombre.trim(),
        telefono_whatsapp: telefono.trim(),
        email: email.trim() || null,
        obra_social_prepaga: obraSocial.trim() || null,
        nro_afiliado: nroAfiliado.trim() || null,
      });
      onCreated(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo registrar el paciente.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="quick-add-patient-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/55 p-4"
    >
      <div className="w-full max-w-lg rounded-xl border border-clinical-border bg-white shadow-xl dark:border-slate-700 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-clinical-border px-5 py-4 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <UserPlus className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
            <h2
              id="quick-add-patient-title"
              className="text-base font-semibold text-slate-900 dark:text-slate-50"
            >
              Alta rápida de paciente
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Cerrar ventana"
            className="rounded-md p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4 p-5">
          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-200 bg-clinical-danger-soft px-3.5 py-2.5 text-sm text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="qp-dni" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                DNI *
              </label>
              <input
                id="qp-dni"
                type="text"
                inputMode="numeric"
                required
                placeholder="Ej. 35123456"
                value={dni}
                onChange={(e) => setDni(e.target.value)}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm tabular-nums text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            <div>
              <label htmlFor="qp-tel" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Teléfono WhatsApp *
              </label>
              <input
                id="qp-tel"
                type="tel"
                required
                placeholder="+5491155550199"
                value={telefono}
                onChange={(e) => setTelefono(e.target.value)}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm tabular-nums text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>
          </div>

          <div>
            <label htmlFor="qp-name" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
              Nombre y Apellido *
            </label>
            <input
              id="qp-name"
              type="text"
              required
              placeholder="Ej. Sofía Martínez"
              value={nombre}
              onChange={(e) => setNombre(e.target.value)}
              className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="qp-os" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Obra Social / Prepaga
              </label>
              <input
                id="qp-os"
                type="text"
                placeholder="OSDE / Swiss Medical / Particular"
                value={obraSocial}
                onChange={(e) => setObraSocial(e.target.value)}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            <div>
              <label htmlFor="qp-afil" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Nro. de Afiliado
              </label>
              <input
                id="qp-afil"
                type="text"
                placeholder="Ej. 45-981203"
                value={nroAfiliado}
                onChange={(e) => setNroAfiliado(e.target.value)}
                className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm tabular-nums text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>
          </div>

          <div>
            <label htmlFor="qp-email" className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
              Email (opcional)
            </label>
            <input
              id="qp-email"
              type="email"
              placeholder="paciente@correo.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 w-full rounded-md border border-clinical-border bg-white px-3 py-2 text-sm text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            />
          </div>

          <div className="flex justify-end gap-2.5 border-t border-clinical-border pt-4 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="rounded-md border border-clinical-border px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-md bg-clinical-teal px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-600 dark:hover:bg-teal-500"
            >
              {saving ? "Registrando..." : "Registrar Paciente"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
