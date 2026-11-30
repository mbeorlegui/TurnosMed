# Dominio 3 · `clinical_hce`

## Responsabilidad
- **Perfil Clínico Basal Estructurado** (Ley 25.326 / Ley 26.529):
  - `PACIENTES_ALERGIAS` (banner fijo superior con alerta `GRAVE_ANAFILAXIA`)
  - `PACIENTES_ANTECEDENTES` (`MEDICO`, `QUIRURGICO`, `FAMILIAR`, `TOXICOLOGICO`)
  - `PACIENTES_MEDICACION_HABITUAL`
  - Política estricta de **borrado lógico** (`activo = false` registrando quién y cuándo desactivó; jamás `DELETE` físico).
- **Evoluciones Episódicas Inmutables (`RN-03`):**
  - Autoguardado automático en `BORRADOR_PENDIENTE` ante timeout de 30m (`H-01` / `RN-08` / `CA-04`).
  - Cierre definitivo `CERRADA_INMUTABLE` estampando `numero_matricula` del profesional (prohibido `UPDATE`/`DELETE`, solo **Adendas** vinculadas vía `id_entrada_padre`).
- **Adjuntos Opcionales y Segregados (`RF-07` / `RN-05`):**
  - Validación MIME (`image/jpeg`, `image/png`, `application/pdf`) y tamaño ≤ 10 MB.
  - Almacenamiento en bucket S3/MinIO privado y descarga exclusiva vía **Signed URLs temporales (5 minutos)**.
  - Segregación: `ADMINISTRATIVO` (Recepción + Médicos) vs. `CLINICO` (exclusivo permisos HCE).

## Frontera de Aislamiento
Acceso de lectura/escritura exclusivo para `MEDICO` con matrícula activa; solo lectura auditada para personal con `permiso_hce_especial = true`; **`403 Forbidden`** para `ADMIN`, `RECEPCIONISTA` sin permiso, `Paciente` y bot/LLM.
