# TurnosMed — Reglas del Proyecto

## Documentación de Referencia
- `Design.md`: Especificación funcional, modelo de datos (12 entidades), máquina de estados y seguridad.
- `grill-me.md`: Stack confirmado y decisiones técnicas de implementación.
- `ROADMAP.md`: Plan de desarrollo por fases; marcar cada ítem `[x]` al completarlo y verificarlo.

## Stack y Arquitectura
- **Monorepo:** `/backend` y `/frontend` con `docker-compose.yml` (`PostgreSQL`, `MinIO`, `FastAPI`, `Vite`) y `render.yaml`.
- **Backend:** Python + FastAPI + SQLAlchemy/Alembic + Swagger UI (`/docs`).
- **Frontend:** React + TypeScript + Vite + Tailwind CSS.
- **Monolito Modular:** Mantener separación estricta entre los 3 dominios:
  - `security_admin`
  - `scheduling_whatsapp`
  - `clinical_hce`
- **IA (WhatsApp):** Usar el SDK compatible con OpenAI (`LLM_PROVIDER=groq` en producción y `LLM_PROVIDER=ollama` en local). No usar proveedores ni SDKs fuera de esta definición.

## Invariantes de Seguridad y Negocio (No Negociables)
- **Segregación de funciones (`CA-03`):**
  - `ADMIN` debe recibir `403 Forbidden` en todos los endpoints de pacientes, agenda, sala de espera, handoff de WhatsApp y HCE.
  - `RECEPCIONISTA` sin acceso a HCE salvo `permiso_hce_especial = true` (solo lectura auditada).
  - Escritura en HCE exclusiva para rol `MEDICO`.
- **Integridad clínica y regulatoria:**
  - Matrícula médica obligatoria y única para `MEDICO` (`RN-07`).
  - Perfil Basal con borrado lógico (`activo = false`), nunca `DELETE` físico.
  - Evoluciones cerradas inmutables; correcciones únicamente mediante Adendas (`RN-03`).
- **Guardarraíl LLM y OWASP:**
  - El asistente IA de WhatsApp (`RN-04`) solo consulta grilla horaria anónima y gestiona turnos; ante síntomas, diagnósticos o medicación debe derivar a Recepción y nunca conectarse a la HCE.
  - Sin secretos reales en el repositorio (`OWASP API3`), rate limiting por IP/usuario (`OWASP API4`) y delimitación/sanitización de entradas de usuario al LLM (`OWASP LLM01`).

## Flujo de Git
- Trabajar con ramas por fase (`feature/fase-1`, `feature/fase-2`, etc.) realizando commits progresivos reales y mergeando a `main` al completar cada fase.
