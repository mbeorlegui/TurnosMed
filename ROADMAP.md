# TurnosMed — Roadmap de Desarrollo y Entrega 2 (Nivel 2: Co-Work)

> **Proyecto:** TurnosMed — Sistema de Gestión de Turnos Multicanal, Sala de Espera e Historia Clínica Electrónica  
> **Referencias:** [Design.md](./Design.md) (Especificación Integral) · `Entrega_2_N2.docx` (Consigna UTN FRBA — Trabajo de Fin de Ciclo, Entrega 2)  
> **Repositorio:** https://github.com/mbeorlegui/TurnosMed.git  
> **Estado:** En progreso — este archivo se actualizará marcando cada ítem `[x]` a medida que se complete y verifique.

---

## Directivas Críticas de Evaluación (`Entrega_2_N2.docx`)

| Criterio Evaluado | Peso | Mínimo para Aprobar |
| :--- | :---: | :--- |
| **App Funcionando y Enlaces Verificables** | 30% | Sitio activo en producción + repositorio público con **commits progresivos reales** (prohibido `.zip` y prohibido un único commit final). |
| **Arquitectura y Stack Técnico Justificado** | 20% | Diagrama de arquitectura completo + UML de secuencia/clases + tabla de stack justificada frente a alternativas. |
| **Evaluación UX/UI (Nielsen + Usuarios)** | 20% | ≥ 5 heurísticas de Nielsen contrastadas con evidencia real + prueba con usuario real. |
| **Reflexión Crítica IA Local (SLMs)** | 20% | 4 preguntas respondidas con criterio técnico sólido (+ opcional: captura de Ollama en terminal sobre el modelo de datos). |
| **Ciberseguridad y Riesgos OWASP** | 10% | Log de mínimo 4 riesgos OWASP mitigados en código (LLM01, API3, Privacidad/Ley 25.326, API4). |

---

## Fase 0 · Preparación, Especificación y Control de Versiones
- [x] Inicializar repositorio Git en rama `main` y vincular remoto `https://github.com/mbeorlegui/TurnosMed.git`.
- [x] Subir expediente de diseño (`Diseno_Integral_TurnosMed_CoWork2027.pdf`).
- [x] Consolidar toda la especificación funcional, lógica, datos, seguridad y wireframes en `Design.md`.
- [x] Leer consigna `Entrega_2_N2.docx` y generar `ROADMAP.md` con seguimiento de hitos.
- [x] Definir roles técnicos del equipo para la Ficha Técnica (Negocio, Lógica, Datos, UX, Cómputo) y organización destinataria.

---

## Fase 1 · Definición de Stack Tecnológico y Estructura Base (Monolito Modular)
- [x] Confirmar y documentar la **Tabla de Stack Tecnológico Justificado** (Frontend, Backend, PostgreSQL, Object Storage S3/MinIO, Modelo IA, Orquestación y Hosting/CI-CD).
- [x] Crear estructura de carpetas del **Monolito Modular** separando estrictamente los 3 dominios:
  - [x] `security_admin` (Auth, 2FA, RBAC/ABAC, Parámetros, Backups, Auditoría)
  - [x] `scheduling_whatsapp` (Agendas, Turnos, Concurrencia TTL, Sala de Espera, Orquestador WA)
  - [x] `clinical_hce` (Perfil Basal, Evoluciones Inmutables, Adendas, Borradores, Adjuntos S3)
- [x] Configurar `.gitignore`, `.env.example` (sin secretos reales — OWASP API3) y entorno de ejecución local (`docker-compose` / scripts dev).
- [x] Configurar documentación automática **OpenAPI / Swagger UI** accesible por URL.
- [x] Implementar logger estructurado de producción (payloads JSON sanitizados, códigos HTTP, latencia en `ms`, y consumo de `tokens` IA).

---

## Fase 2 · Modelo de Datos PostgreSQL, Integridad y Seeds
- [x] Implementar migraciones SQL/ORM para las **12 entidades** definidas en `Design.md`:
  - [x] `USUARIOS_INTERNOS` con `CHECK (rol != 'MEDICO' OR numero_matricula IS NOT NULL)` (`RN-07`) y `UNIQUE (numero_matricula)` + historial de contraseñas.
  - [x] `PACIENTES` con índice único en `dni`.
  - [x] `AGENDAS_DISPONIBILIDAD` (profesionales, especialidades, franjas, duración y bloqueos).
  - [x] `TURNOS` con **índice único parcial anti-colisión** `(id_profesional, fecha_hora_inicio) WHERE es_sobreturno = false AND estado != 'CANCELADO'`.
  - [x] Dominio HCE Protegido — Perfil Basal (con borrado lógico `activo = false`, nunca `DELETE` físico):
    - [x] `PACIENTES_ALERGIAS`
    - [x] `PACIENTES_ANTECEDENTES`
    - [x] `PACIENTES_MEDICACION_HABITUAL`
  - [x] `HISTORIA_CLINICA_ENTRADAS` (`BORRADOR_PENDIENTE` | `CERRADA_INMUTABLE` + `id_entrada_padre` para Adendas `RN-03`).
  - [x] `DOCUMENTOS_ADJUNTOS` (`ADMINISTRATIVO` | `CLINICO`, `mime_type`, `ruta_storage_privado`).
  - [x] `SESIONES_WHATSAPP_HANDOFF` (`modo_actual`, `resumen_contexto` JSONB, estado del ticket).
  - [x] `AUDITORIA_ACCESOS_HCE` (auditoría inmutable de accesos y eventos de seguridad).
  - [x] `PARAMETROS_Y_BACKUPS` + `HISTORIAL_BACKUPS`.
- [x] Crear script de datos iniciales (seed) con usuarios de prueba para cada rol (Admin, Médicos con matrícula, Recepcionista, Autorizado HCE), pacientes y agenda de ejemplo.

---

## Fase 3 · Módulo de Seguridad, Sesiones y Segregación de Funciones (`RF-08`, `RN-07`, `CA-03`)
- [x] Implementar autenticación segura con hash de contraseñas y validación de **matrícula médica obligatoria** (`RN-07`).
- [x] Implementar **2FA diario obligatorio** en el 1° login del día calendario (`00:00–23:59`, TOTP/OTP); reingresos del mismo día solo con contraseña.
- [x] Implementar **timeout por inactividad de 30 minutos** renovado por actividad (`ultima_actividad`), con soporte para aviso previo a los **28 minutos**.
- [x] Implementar **vencimiento configurable de contraseñas** (`dias_vencimiento_password`) con renovación forzada y bloqueo de reutilización de claves recientes.
- [x] Implementar middleware estricto **RBAC + ABAC**:
  - [x] Rol `ADMIN` bloqueado con **`403 Forbidden`** en todos los endpoints de pacientes, agenda, sala de espera, handoff WA y HCE (`CA-03`).
  - [x] Rol `RECEPCIONISTA` bloqueado con **`403 Forbidden`** en HCE salvo `permiso_hce_especial = true` (**solo lectura auditada**).
  - [x] Escritura en HCE (Perfil Basal, Evoluciones, Borradores, Adendas) exclusiva para `MEDICO`.
- [x] Implementar controles **OWASP** en código:
  - [x] **OWASP API4 (DoS / Cuotas):** Rate limiting por IP y por usuario autenticado.
  - [x] **OWASP API3 (Secretos):** Variables de entorno seguras + verificación pre-push sin claves expuestas.
  - [x] **Privacidad / Ley 25.326:** Anonimización / aislamiento de datos clínicos antes de invocar proveedores externos.
  - [x] **OWASP LLM01 (Prompt Injection):** Delimitación de entrada de usuario y rechazo de evasión/síntomas (integrado en Fase 5).
- [x] Implementar registro automático en `AUDITORIA_ACCESOS_HCE` (accesos a HCE, descargas clínicas e intentos `403`), con vista técnica de auditoría para `ADMIN` sin exponer datos de pacientes.

---

## Fase 4 · Módulo de Agendas, Turnos, Concurrencia y Sala de Espera (`RF-01`, `RF-02`, `RF-05`, `RN-01`, `RN-02`, `H-03`)
- [x] CRUD de profesionales (con validación `RN-07`), especialidades, franjas horarias, duración de turnos y bloqueos de agenda (`RF-01`).
- [x] CRUD y alta rápida de pacientes (`+ Agregar Paciente`) con búsqueda indexada por DNI.
- [x] Motor de reserva multicanal con **bloqueo temporal atómico de 5 minutos (`TTL 5m` / `RN-02`)** y liberación automática por expiración (`CA-01`).
- [x] Máquina de estados completa del turno (9 estados: `SOLICITADO`, `RESERVADO`, `CONFIRMADO`, `EN_SALA_DE_ESPERA`, `EN_ATENCION`, `FINALIZADO`, `CANCELADO`, `REPROGRAMACION_PENDIENTE`, `AUSENTE`).
- [x] Exclusividad de **sobreturnos** solo para Recepción y Médicos autenticados (`RN-01`).
- [x] Gestión de **Sala de Espera en vivo** (`RF-05`): check-in con `hora_llegada_sala`, llamado del médico, paso a atención, ausente/no-show y cierre.
- [x] Función **`Cancelar Jornada por Imprevisto` (`H-03`)**: pasar turnos del día del médico a `REPROGRAMACION_PENDIENTE`, disparar notificación masiva WhatsApp y priorizar reubicación en Recepción.

---

## Fase 5 · Orquestador Híbrido de WhatsApp (Reglas + LLM) y Recordatorios (`RF-03`, `RF-04`, `RN-04`, `RN-06`, `CA-02`)
- [x] Implementar conmutación en tiempo real configurable por `ADMIN`:
  - [x] Motor: `REGLAS` (árbol determinístico) vs. `LLM` (asistente IA).
  - [x] Modo de operación: `AUTOGESTION` | `HIBRIDO` | `RECEPCION`.
- [x] Implementar **pre-identificación obligatoria** (DNI + nombre + motivo) cruzando con `PACIENTES` antes de cualquier derivación (`RF-03`).
- [x] Implementar **Motor de Reglas** (menú estructurado para reservar, consultar y cancelar turnos).
- [x] Implementar **Conector LLM** con **guardarraíl clínico estricto (`RN-04`)** y protección **OWASP LLM01**:
  - [x] Acceso **exclusivo** a grilla horaria anónima (100% aislado de la HCE).
  - [x] Prohibición de responder sobre síntomas, diagnósticos o medicación (deriva a Recepción).
  - [x] Fallback automático ante fallo de API externa o >2 errores de comprensión.
  - [x] Registro en logs de payload JSON, estado HTTP 200, latencia (`ms`) y `tokens` consumidos.
- [x] Implementar validación de **ventana límite de cancelación (`RN-06` / `CA-02`)**: cancela y libera si `tiempo_restante >= horas_limite_cancelacion_bot`; si es menor, bloquea baja automática y crea ticket en **Bandeja Handoff de Recepción**.
- [x] Implementar **Bandeja de Derivaciones WhatsApp (Handoff)** para Recepción con ficha y chat pre-cargados.
- [x] Implementar webhook/adaptador **Meta WhatsApp Cloud API** (validación de firma) + sistema de **recordatorios automáticos configurables** (`RF-04`, ej. 24/48 hs) y simulador interactivo de WhatsApp para pruebas/auditoría en vivo.

---

## Fase 6 · Módulo Clínico (HCE) y Adjuntos Segregados (`RF-06`, `RF-07`, `RN-03`, `RN-05`, `RN-08`, `CA-04`, `H-01`)
- [x] Implementar endpoints de **Perfil Basal Estructurado** (`PACIENTES_ALERGIAS`, `PACIENTES_ANTECEDENTES`, `PACIENTES_MEDICACION_HABITUAL`) con lectura/escritura exclusiva de Médicos, solo lectura auditada para Autorizados HCE y borrado lógico (`activo = false`) con trazabilidad.
- [x] Implementar **Evoluciones Episódicas** (`HISTORIA_CLINICA_ENTRADAS`):
  - [x] Guardado en `BORRADOR_PENDIENTE` y **autoguardado automático ante timeout de 30 min** (`H-01` / `RN-08` / `CA-04`).
  - [x] Cierre definitivo `CERRADA_INMUTABLE` estampando `numero_matricula`, impidiendo `UPDATE`/`DELETE` en código y base de datos (`RN-03`).
  - [x] Creación de **Adendas** vinculadas (`id_entrada_padre`) sobre evoluciones cerradas.
- [x] Implementar gestión de **Documentos Adjuntos Opcionales (`RF-07` / `RN-05`)**:
  - [x] Validación estricta de MIME (`image/jpeg`, `image/png`, `application/pdf`) y tamaño ≤ 10 MB.
  - [x] Almacenamiento en **Object Storage (S3 / MinIO)** privado con cifrado en reposo.
  - [x] Descarga exclusiva mediante **Signed URLs temporales (5 minutos)**.
  - [x] Segregación de acceso: `ADMINISTRATIVO` (Recepción + Médicos) vs. `CLINICO` (solo permisos HCE).

---

## Fase 7 · Backups Cifrados y Doble Modo de Restauración (`RF-08`, `H-02`, `H-04`)
- [x] Implementar empaquetado y cifrado híbrido exclusivo de aplicación:
  - [x] Derivación de clave (**KDF**) combinando contraseña de backup definida por Admin + `APP_MASTER_KEY`.
  - [x] Emisión de **Clave Maestra de Recuperación física (`Recovery Key`, `H-02`)** en inicialización.
  - [x] Cifrado **`AES-256-GCM`** + firma de integridad **`HMAC-SHA256`** (ilegible fuera de la app).
- [x] Implementar backups **manuales** y **automáticos programados** (frecuencia diaria/semanal, hora de ejecución, retención) con registro en `HISTORIAL_BACKUPS`.
- [x] Implementar **Modo 1 — Restauración Completa desde Cero** (Disaster Recovery en instancia limpia con contraseña de backup + `Recovery Key`, reconstruyendo DB, parámetros y adjuntos).
- [x] Implementar **Modo 2 — Verificación y Actualización Diferencial (`H-04`)**:
  - [x] Descifrado en memoria temporal segura y comparación por **UUID** y **`updated_at`**.
  - [x] **Previsualización** previa al Administrador (solo métricas/conteos, sin exponer contenido clínico).
  - [x] Inserción/reparación exclusiva de faltantes sin pisar cambios más recientes y respetando inmutabilidad `RN-03`.

---

## Fase 8 · Frontend Completo con Segregación de Roles y UX/UI (Diagrama 5 + Nielsen)
- [x] Pantalla de **Login**, verificación **2FA diario**, cambio forzado por **contraseña vencida** y modal de **aviso de inactividad a los 28 min** + cierre automático a los 30 min (con autoguardado si es médico).
- [x] **Panel Recepcionista:**
  - [x] Menú izquierdo: `Agenda y Sala de Espera`, `Derivaciones WhatsApp` (con badge contador), `Padrón de Pacientes`, `[+ Agregar Paciente]`.
  - [x] Agenda diaria filtrable por médico, `[+ Turno]`, `[+ Sobreturno (RN-01)]`, `[Cancelar Jornada (H-03)]`, tabla en vivo y acciones operativas.
  - [x] Panel de Sala de Espera (con acceso a adjuntos `ADMINISTRATIVO`) y Bandeja Handoff WA (`[Tomar Caso]` con contexto pre-cargado y alerta `< 24h`).
- [x] **Visor Médico (HCE):**
  - [x] Menú lateral persistente durante la consulta (`Mi Agenda y Sala de Espera`, `Pacientes`, `[+ Agregar Paciente]`, sin `Derivaciones WhatsApp`).
  - [x] **Banner superior fijo** de alerta de alergias activas (destacando `GRAVE_ANAFILAXIA`).
  - [x] Vistas de Perfil Basal (Alergias, Antecedentes, Medicación Habitual, Estudios Clínicos PDF), editor de evolución con indicador de borrador automático, `[Cerrar Inmutable]` y listado de previas con `[+ Adenda]`.
- [x] **Panel Administrador (Estrictamente Técnico — Sin Acceso a Pacientes):**
  - [x] Menú exclusivo: `Usuarios y Matrículas`, `Configuración Bot (LLM / Reglas)`, `Reglas y Seguridad / Backups`, `Auditoría (Sin Pacientes)`.
  - [x] Controles editables: Motor (`Reglas`/`LLM`), Modo operación, Ventana cancelación `RN-06`, Recordatorios, Vencimiento de contraseñas, Timeout 30m, 2FA diario, Backup automático/manual y Modos 1 y 2 de restauración.
- [x] **Portal Público Web de Reservas** (5 pasos: DNI/teléfono → Especialidad/Médico → Horario con contador visible `TTL 05:00` → Adjunto opcional con botón `Omitir` → Confirmación) + **Simulador/Chat WhatsApp** conectado al orquestador real.
- [x] Verificar cumplimiento de **≥ 5 Heurísticas de Nielsen** (visibilidad de estado/loading IA, coincidencia con el mundo real sin errores crudos, control y libertad para cancelar/reiniciar, prevención de errores en frontend, mensajes claros de error ante caídas/límites).

---

## Fase 9 · Pruebas, Despliegue en Producción y Auditoría de Silicio (30% Nota)
- [x] Escribir y ejecutar suite de pruebas automatizadas validando:
  - [x] `CA-01` (concurrencia atómica TTL 5m entre canales).
  - [x] `CA-02` (ventana cancelación `RN-06` y handoff a Recepción).
  - [x] `CA-03` (segregación `403` del Administrador y Recepcionista sin permiso).
  - [x] `CA-04` (autoguardado en `BORRADOR_PENDIENTE` por timeout 30m).
  - [x] `RN-03` (inmutabilidad HCE + adendas), `RN-04` (guardarraíl LLM / OWASP LLM01), `RN-07` (matrícula obligatoria) y backups cifrados Modos 1 y 2.
- [x] Realizar auditoría de secretos en el repositorio antes de publicar (OWASP API3).
- [x] Desplegar aplicación completa en **producción** (Frontend Netlify `https://turnosmed-utn.netlify.app` + Backend Render `https://turnosmed-backend-yenu.onrender.com` + Supabase PostgreSQL/S3 + Swagger UI `/docs` + `/api/metrics`) con URL pública verificable.
- [x] Realizar **prueba con usuario real** (requerido en Matriz de Evaluación UX/UI) y documentar hallazgos y ajustes en [`docs/PRUEBA_USUARIO_REAL.md`](./docs/PRUEBA_USUARIO_REAL.md).
- [x] Recolectar **Evidencia Empírica de Silicio (Sección 3)** en [`docs/EVIDENCIA_SILICIO.md`](./docs/EVIDENCIA_SILICIO.md) y [`docs/silicon-evidence-prod.json`](./docs/silicon-evidence-prod.json):
  - [x] Mínimo 3 capturas del Frontend en producción (`docs/evidencias/01_login_principal_prod.png`, `02_flujo_central_reserva_prod.png`, `03_salida_ia_whatsapp_prod.png`).
  - [x] Trazas reales de terminal/logs de producción mostrando payloads JSON, HTTP `200`, tiempos de respuesta en `ms` y `tokens` consumidos.

---

## Fase 10 · IA Local (LLMs/SLMs) y Documento Final de Entrega (`Entrega_2_N2`)
- [x] *(Opcional — Suma Puntos)* Ejecutar **Ollama** en terminal con modelo local (`gemma4:e2b`, `4.6B`, `Q4_K_M`) respondiendo una consulta ligada al modelo de datos PostgreSQL de TurnosMed (`scripts/ollama-local-query.py`, `scripts/run-ollama-evidence.ps1`) y guardar captura (`docs/evidencias/04_ollama_local_terminal.png` + `docs/evidencias/ollama-local-evidence.json`).
- [x] Completar documento final de entrega siguiendo exactamente la estructura de `Entrega_2_N2.docx` ([`docs/ENTREGA_2_FINAL.md`](./docs/ENTREGA_2_FINAL.md) y [`docs/Entrega_2_N2_TurnosMed.docx`](./docs/Entrega_2_N2_TurnosMed.docx)):
  - [x] Portada formal, Ficha Técnica y Resumen Ejecutivo (≤ 250 palabras) + imagen profesional (`docs/evidencias/portada_ingenieria_turnosmed.jpg`).
  - [x] **Tabla Obligatoria de Acceso Directo (Primera Página):** URL GitHub, URL App en Vivo, URL Swagger/Logs/Dashboards.
  - [x] **Sección 1:** Diagrama de Arquitectura definitivo en producción (`diagrama_arquitectura_prod.png`) + UML de Secuencia (`uml_secuencia_turnos_wa.png`).
  - [x] **Sección 2:** Tabla de Stack Tecnológico Justificado (`docs/STACK_TECNOLOGICO.md`).
  - [x] **Sección 3:** Evidencia Empírica de Silicio (3 capturas Frontend en producción + logs reales JSON/HTTP 200/ms/tokens).
  - [x] **Sección 4:** Evaluación UX/UI (5 heurísticas de Nielsen con evidencia + resultados y ajustes de prueba con usuario real).
  - [x] **Sección 5:** Log de Ciberseguridad OWASP (5 riesgos mitigados en código).
  - [x] **Sección 6:** Registro Crítico de Co-Work (tabla de herramientas IA + reflexión obligatoria de 1 párrafo).
  - [x] **Sección 7 (Parte 2 — IA Local):** 4 preguntas analíticas desarrolladas (≥ 1 párrafo cada una) + captura real de Ollama (`gemma4:e2b`).
- [x] Verificación final previa a la entrega (`scripts/verify-entrega-final.py`): todos los enlaces públicos funcionando, historial progresivo de commits en GitHub limpio y completo, y cero archivos `.zip/.rar` en el repositorio.
