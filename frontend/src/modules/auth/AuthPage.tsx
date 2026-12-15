import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CalendarCheck,
  CheckCircle2,
  KeyRound,
  Lock,
  MessageSquare,
  Moon,
  ShieldCheck,
  Sun,
} from "lucide-react";

import { TurnosMedLogo, TurnosMedMark } from "../../components/TurnosMedLogo";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import { apiChangePassword, apiLogin, apiVerify2FA } from "../../lib/api";
import { homeRouteForUser } from "../../lib/routes";
import type { UserPublic } from "../../types/api";

export { homeRouteForUser };

type AuthStep = "LOGIN" | "2FA" | "PASSWORD_EXPIRED";

const DEMO_ACCOUNTS = [
  { label: "Ana Gómez · Recepción", email: "recepcion@turnosmed.local", role: "Recepcionista (permiso HCE configurable por Admin)" },
  { label: "Lucas Medina · Recepción", email: "recepcion.hce@turnosmed.local", role: "Recepcionista (seed con Lectura HCE ABAC)" },
  { label: "Dr. Martín Gómez", email: "dr.gomez@turnosmed.local", role: "Médico · MN-114520 (HCE)" },
  { label: "Dra. Valeria Paz", email: "dra.paz@turnosmed.local", role: "Médico · MN-128904 (HCE)" },
  { label: "Administrador Técnico", email: "admin@turnosmed.local", role: "Configuración, Bot y Backups" },
];

export function AuthPage() {
  const { establishSession, sessionNotice, clearSessionNotice } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const [step, setStep] = useState<AuthStep>("LOGIN");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [challengeToken, setChallengeToken] = useState<string | null>(null);
  const [passwordChangeToken, setPasswordChangeToken] = useState<string | null>(null);
  const [demoTotpCode, setDemoTotpCode] = useState<string | null>(null);
  const [totpCode, setTotpCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const pwdRules = {
    length: newPassword.length >= 8,
    upper: /[A-Z]/.test(newPassword),
    lower: /[a-z]/.test(newPassword),
    digit: /\d/.test(newPassword),
    match: newPassword.length > 0 && newPassword === confirmPassword,
  };

  const finishAuth = (res: {
    access_token: string | null;
    user: UserPublic | null;
    timeout_inactividad_min: number | null;
    warning_inactividad_min: number | null;
  }) => {
    if (!res.access_token || !res.user) {
      setError("La respuesta de autenticación no incluyó una sesión válida.");
      return;
    }
    establishSession({
      accessToken: res.access_token,
      user: res.user,
      timeoutMinutes: res.timeout_inactividad_min,
      warningMinutes: res.warning_inactividad_min,
    });
    navigate(homeRouteForUser(res.user), { replace: true });
  };

  const handleLoginSubmit = async (e: FormEvent) => {
    e.preventDefault();
    clearSessionNotice();
    setError(null);
    setInfoMessage(null);
    setSubmitting(true);
    try {
      const res = await apiLogin(email.trim(), password);
      if (res.status === "AUTHENTICATED") {
        finishAuth(res);
      } else if (res.status === "2FA_REQUIRED") {
        setChallengeToken(res.challenge_token);
        setDemoTotpCode(res.demo_totp_code);
        setInfoMessage(res.message);
        setStep("2FA");
      } else if (res.status === "PASSWORD_EXPIRED") {
        setPasswordChangeToken(res.password_change_token);
        setInfoMessage(res.message);
        setStep("PASSWORD_EXPIRED");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo iniciar sesión.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerify2FA = async (e: FormEvent) => {
    e.preventDefault();
    if (!challengeToken) return;
    setError(null);
    setSubmitting(true);
    try {
      const res = await apiVerify2FA(challengeToken, totpCode.trim());
      if (res.status === "AUTHENTICATED") {
        finishAuth(res);
      } else if (res.status === "PASSWORD_EXPIRED") {
        setPasswordChangeToken(res.password_change_token);
        setInfoMessage(res.message);
        setStep("PASSWORD_EXPIRED");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Código 2FA inválido.");
    } finally {
      setSubmitting(false);
    }
  };

  const handlePasswordChange = async (e: FormEvent) => {
    e.preventDefault();
    if (!pwdRules.length || !pwdRules.upper || !pwdRules.lower || !pwdRules.digit) {
      setError("La nueva contraseña debe cumplir todos los requisitos de complejidad.");
      return;
    }
    if (!pwdRules.match) {
      setError("La confirmación no coincide con la nueva contraseña.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const res = await apiChangePassword({
        current_password: password,
        new_password: newPassword,
        password_change_token: passwordChangeToken,
      });
      if (res.status === "AUTHENTICATED") {
        finishAuth(res);
      } else if (res.status === "2FA_REQUIRED") {
        setChallengeToken(res.challenge_token);
        setDemoTotpCode(res.demo_totp_code);
        setInfoMessage(res.message);
        setStep("2FA");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo actualizar la contraseña.");
    } finally {
      setSubmitting(false);
    }
  };

  const resetToLogin = () => {
    setStep("LOGIN");
    setChallengeToken(null);
    setPasswordChangeToken(null);
    setDemoTotpCode(null);
    setTotpCode("");
    setNewPassword("");
    setConfirmPassword("");
    setError(null);
    setInfoMessage(null);
  };

  return (
    <div className="flex min-h-screen flex-col bg-clinical-surface text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="border-b border-slate-800 bg-clinical-navy text-white dark:bg-slate-900">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
          <TurnosMedLogo tone="on-dark" size="md" />

          <nav className="flex items-center gap-2 text-xs sm:text-sm" aria-label="Accesos públicos">
            <Link
              to="/reservar"
              className="inline-flex items-center gap-1.5 rounded-md bg-slate-800 px-3 py-1.5 font-medium text-slate-100 transition hover:bg-slate-700"
            >
              <CalendarCheck className="h-3.5 w-3.5 text-teal-300" aria-hidden="true" />
              <span>Reservar Turno</span>
            </Link>
            <Link
              to="/whatsapp-sim"
              className="hidden items-center gap-1.5 rounded-md border border-slate-700 px-3 py-1.5 font-medium text-slate-200 transition hover:bg-slate-800 sm:inline-flex"
            >
              <MessageSquare className="h-3.5 w-3.5 text-teal-300" aria-hidden="true" />
              <span>Simulador WhatsApp</span>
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

      <main className="mx-auto flex w-full max-w-6xl flex-1 items-center px-4 py-8 sm:px-6 lg:py-12">
        <div className="grid w-full gap-8 lg:grid-cols-12 lg:items-start">
          {/* Primary Auth Column */}
          <section className="rounded-xl border border-clinical-border bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-8 lg:col-span-7">
            <div className="flex items-start gap-3.5 border-b border-clinical-border pb-5 dark:border-slate-800">
              <TurnosMedMark size={38} variant="auto" decorative className="mt-0.5" />
              <div className="min-w-0">
                <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-50 sm:text-2xl">
                  {step === "LOGIN" && "Acceso al Personal del Consultorio"}
                  {step === "2FA" && "Verificación 2FA Diaria Obligatoria"}
                  {step === "PASSWORD_EXPIRED" && "Renovación Obligatoria de Contraseña"}
                </h1>
                <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-300">
                  {step === "LOGIN" &&
                    "Ingresá con tus credenciales institucionales. El acceso se segrega estrictamente según tu rol clínico o técnico."}
                  {step === "2FA" &&
                    "Ingresá el código TOTP de 6 dígitos de tu app autenticadora. Una vez validado, no volverá a solicitarse hoy."}
                  {step === "PASSWORD_EXPIRED" &&
                    "Tu contraseña superó la vigencia máxima configurada. Definí una clave nueva distinta a tus últimas 5 contraseñas."}
                </p>
              </div>
            </div>

            {sessionNotice && (
              <div
                role="status"
                className="mt-5 flex items-start gap-2.5 rounded-lg border border-amber-200 bg-clinical-amber-soft px-4 py-3 text-sm text-clinical-amber dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{sessionNotice}</span>
              </div>
            )}

            {infoMessage && (
              <div className="mt-5 flex items-start gap-2.5 rounded-lg border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-900 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-200">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{infoMessage}</span>
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="mt-5 flex items-start gap-2.5 rounded-lg border border-red-200 bg-clinical-danger-soft px-4 py-3 text-sm text-clinical-danger dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{error}</span>
              </div>
            )}

            {step === "LOGIN" && (
              <form onSubmit={(e) => void handleLoginSubmit(e)} className="mt-6 space-y-4">
                <div>
                  <label htmlFor="auth-email" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                    Correo electrónico
                  </label>
                  <input
                    id="auth-email"
                    type="email"
                    autoComplete="username"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="usuario@turnosmed.local"
                    className="mt-1.5 w-full rounded-lg border border-clinical-border bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                  />
                </div>

                <div>
                  <label htmlFor="auth-password" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                    Contraseña
                  </label>
                  <input
                    id="auth-password"
                    type="password"
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Ingresá tu contraseña"
                    className="mt-1.5 w-full rounded-lg border border-clinical-border bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                  />
                </div>

                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-clinical-teal px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-700 dark:hover:bg-teal-600"
                >
                  <Lock className="h-4 w-4" aria-hidden="true" />
                  {submitting ? "Verificando credenciales..." : "Ingresar"}
                </button>
              </form>
            )}

            {step === "2FA" && (
              <form onSubmit={(e) => void handleVerify2FA(e)} className="mt-6 space-y-5">
                {demoTotpCode && (
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm dark:border-slate-700 dark:bg-slate-800/70">
                    <div>
                      <span className="font-medium text-slate-700 dark:text-slate-200">
                        Código TOTP activo (Modo Demo):{" "}
                      </span>
                      <code className="rounded bg-white px-2 py-0.5 font-mono text-base font-bold tracking-widest text-clinical-teal dark:bg-slate-900 dark:text-teal-300">
                        {demoTotpCode}
                      </code>
                    </div>
                    <button
                      type="button"
                      onClick={() => setTotpCode(demoTotpCode)}
                      className="rounded-md border border-clinical-teal/40 bg-white px-3 py-1 text-xs font-semibold text-clinical-teal hover:bg-teal-50 dark:border-teal-700 dark:bg-slate-900 dark:text-teal-300 dark:hover:bg-teal-950"
                    >
                      Completar código
                    </button>
                  </div>
                )}

                <div>
                  <label htmlFor="auth-totp" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                    Código de verificación (6 dígitos)
                  </label>
                  <input
                    id="auth-totp"
                    type="text"
                    inputMode="numeric"
                    maxLength={6}
                    required
                    autoFocus
                    value={totpCode}
                    onChange={(e) => setTotpCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                    placeholder="000000"
                    className="mt-1.5 w-full rounded-lg border border-clinical-border bg-white px-4 py-3 text-center font-mono text-xl font-bold tracking-[0.35em] tabular-nums text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3">
                  <button
                    type="button"
                    onClick={resetToLogin}
                    className="rounded-lg border border-clinical-border px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    Volver al login
                  </button>
                  <button
                    type="submit"
                    disabled={submitting || totpCode.length !== 6}
                    className="inline-flex items-center gap-2 rounded-lg bg-clinical-teal px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-700 dark:hover:bg-teal-600"
                  >
                    <KeyRound className="h-4 w-4" aria-hidden="true" />
                    {submitting ? "Validando 2FA..." : "Confirmar código 2FA"}
                  </button>
                </div>
              </form>
            )}

            {step === "PASSWORD_EXPIRED" && (
              <form onSubmit={(e) => void handlePasswordChange(e)} className="mt-6 space-y-4">
                <div>
                  <label htmlFor="new-pwd" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                    Nueva contraseña
                  </label>
                  <input
                    id="new-pwd"
                    type="password"
                    required
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    className="mt-1.5 w-full rounded-lg border border-clinical-border bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                  />
                </div>

                <div>
                  <label htmlFor="confirm-pwd" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                    Confirmar nueva contraseña
                  </label>
                  <input
                    id="confirm-pwd"
                    type="password"
                    required
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className="mt-1.5 w-full rounded-lg border border-clinical-border bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-clinical-teal dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
                  />
                </div>

                <ul className="grid gap-1.5 rounded-lg border border-clinical-border bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950/60 sm:grid-cols-2">
                  {[
                    [pwdRules.length, "Al menos 8 caracteres"],
                    [pwdRules.upper, "Una letra mayúscula"],
                    [pwdRules.lower, "Una letra minúscula"],
                    [pwdRules.digit, "Un número"],
                    [pwdRules.match, "Ambas claves coinciden"],
                  ].map(([ok, label]) => (
                    <li
                      key={String(label)}
                      className={`flex items-center gap-1.5 ${
                        ok ? "text-teal-700 dark:text-teal-300" : "text-slate-500 dark:text-slate-400"
                      }`}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span>{String(label)}</span>
                    </li>
                  ))}
                </ul>

                <div className="flex flex-wrap justify-between gap-3 pt-2">
                  <button
                    type="button"
                    onClick={resetToLogin}
                    className="rounded-lg border border-clinical-border px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    Cancelar
                  </button>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="rounded-lg bg-clinical-teal px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-60 dark:bg-teal-700 dark:hover:bg-teal-600"
                  >
                    {submitting ? "Actualizando..." : "Guardar nueva contraseña"}
                  </button>
                </div>
              </form>
            )}
          </section>

          {/* Secondary Directory: Public Channels + Demo Role Quick-Fill */}
          <aside className="space-y-5 lg:col-span-5">
            <div className="rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
                Canales de Autogestión para Pacientes
              </h2>
              <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                No requieren usuario interno. Operan sobre la grilla horaria anónima y reglas RN-02 / RN-06 en vivo.
              </p>
              <div className="mt-4 space-y-2.5">
                <Link
                  to="/reservar"
                  className="flex items-center justify-between rounded-lg border border-clinical-border px-3.5 py-2.5 text-sm font-medium text-slate-800 transition hover:border-clinical-teal hover:bg-teal-50/50 dark:border-slate-700 dark:text-slate-100 dark:hover:border-teal-600 dark:hover:bg-teal-950/40"
                >
                  <span className="flex items-center gap-2.5">
                    <CalendarCheck className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                    Portal Público de Reserva Web (5 pasos)
                  </span>
                  <ArrowRight className="h-4 w-4 text-slate-400" aria-hidden="true" />
                </Link>
                <Link
                  to="/whatsapp-sim"
                  className="flex items-center justify-between rounded-lg border border-clinical-border px-3.5 py-2.5 text-sm font-medium text-slate-800 transition hover:border-clinical-teal hover:bg-teal-50/50 dark:border-slate-700 dark:text-slate-100 dark:hover:border-teal-600 dark:hover:bg-teal-950/40"
                >
                  <span className="flex items-center gap-2.5">
                    <MessageSquare className="h-4 w-4 text-clinical-teal dark:text-teal-400" aria-hidden="true" />
                    Simulador WhatsApp Híbrido (Reglas / LLM)
                  </span>
                  <ArrowRight className="h-4 w-4 text-slate-400" aria-hidden="true" />
                </Link>
              </div>
            </div>

            {import.meta.env.VITE_DEMO_MODE === "true" && (
              <div className="rounded-xl border border-clinical-border bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
                    Cuentas de Prueba (Seed Local)
                  </h2>
                  <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                    TurnosMed!2026
                  </span>
                </div>
                <div className="mt-3 divide-y divide-clinical-border dark:divide-slate-800">
                  {DEMO_ACCOUNTS.map((acc) => (
                    <button
                      key={acc.email}
                      type="button"
                      onClick={() => {
                        resetToLogin();
                        setEmail(acc.email);
                        setPassword("TurnosMed!2026");
                      }}
                      className="flex w-full items-center justify-between gap-2 py-2 text-left text-xs transition hover:text-clinical-teal dark:hover:text-teal-300"
                    >
                      <div>
                        <div className="font-semibold text-slate-800 dark:text-slate-100">{acc.label}</div>
                        <div className="text-slate-500 dark:text-slate-400">{acc.role}</div>
                      </div>
                      <span className="shrink-0 font-mono text-[11px] text-clinical-teal dark:text-teal-400">
                        Cargar
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </aside>
        </div>
      </main>

      <footer className="border-t border-clinical-border bg-white/70 py-4 dark:border-slate-800 dark:bg-slate-900/60">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 text-xs text-slate-500 dark:text-slate-400 sm:px-6">
          <TurnosMedLogo tone="auto" size="sm" />
          <span>Protección de datos de salud · Ley 25.326 y Ley 26.529</span>
        </div>
      </footer>
    </div>
  );
}
