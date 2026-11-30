# Dominio 1 · `security_admin`

## Responsabilidad
- Autenticación de usuarios internos (`ADMIN`, `MEDICO`, `RECEPCIONISTA`) y validación de matrícula obligatoria (`RN-07`).
- 2FA TOTP diario (`pyotp` + `DEMO_MODE` configurable), timeout por inactividad (`28m` aviso / `30m` cierre) y vencimiento/historial de contraseñas (`RF-08`).
- Middleware y dependencias de control de acceso estricto **RBAC + ABAC** (`CA-03`: `ADMIN` recibe `403 Forbidden` sobre pacientes, agenda, sala de espera, handoff WA y HCE).
- Gestión de parámetros del consultorio, auditoría inmutable (`AUDITORIA_ACCESOS_HCE`), vista técnica de telemetría sin PII y Backups Cifrados `.tmbak` (Modos 1 y 2, `H-02`, `H-04`).

## Frontera de Aislamiento
Este dominio **no expone ni consulta datos filiatorios o clínicos de pacientes** en ningún endpoint administrativo.
