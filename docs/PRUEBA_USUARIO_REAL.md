# TurnosMed — Protocolo y Registro de Prueba con Usuario Real (UX/UI · Fase 9)

> **Propósito:** Cumplir con la Matriz de Evaluación UX/UI de `Entrega_2_N2.docx` (20% de la nota: **≥ 5 heurísticas de Nielsen contrastadas con evidencia real + prueba con usuario real**, documentando hallazgos y ajustes).

---

## 1. Contraste de Heurísticas de Nielsen Implementadas en TurnosMed

| # | Heurística de Nielsen | Evidencia Concreta en la Aplicación | Ruta / Componente |
| :--- | :--- | :--- | :--- |
| **1** | **Visibilidad del estado del sistema** | Contador regresivo visible `TTL 05:00` en paso 3/4 de reserva pública; indicador `Enviando / Analizando con IA...` en Simulador WhatsApp; reloj de sesión `30m` con alerta modal a los `28m`; indicador de borrador `BORRADOR_PENDIENTE` y badge contador en `Derivaciones WhatsApp`. | `PublicBookingPage.tsx`, `WhatsAppSimulatorPage.tsx`, `AppShell.tsx`, `MedicalHceView.tsx` |
| **2** | **Coincidencia entre el sistema y el mundo real** | Lenguaje clínico/administrativo argentino (`DNI`, `Obra Social / Prepaga`, `Sobreturno`, `Matrícula MN/MP`, `Adenda`, `Sala de Espera`) y traducción de errores HTTP (`401`, `403`, `409`, `429`, `500`) en mensajes claros sin stacktraces ni códigos crudos. | `frontend/src/lib/api.ts` (`extractFriendlyError`), todos los paneles |
| **3** | **Control y libertad del usuario** | Botón explícito `Omitir y Confirmar Turno` en carga de adjuntos (`RN-05`); botón `Reiniciar` en Simulador WhatsApp; confirmación previa a cierre inmutable (`RN-03`) y recuperación voluntaria de borradores tras timeout (`CA-04`). | `PublicBookingPage.tsx`, `WhatsAppSimulatorPage.tsx`, `MedicalHceView.tsx` |
| **4** | **Prevención de errores** | Validación client-side de MIME (`JPG/PNG/PDF`) y tamaño `≤ 10 MB` antes de subir archivos; exigencia de matrícula para rol `MEDICO` (`RN-07`); modal de confirmación doble antes de `[Cerrar Inmutable]` (`RN-03`) y bloqueo de menús ajenos al rol (`CA-03`). | `format.ts`, `AdminUsersView.tsx`, `MedicalHceView.tsx`, `AppShell.tsx` |
| **5** | **Ayuda para reconocer, diagnosticar y recuperarse de errores** | En colisión `409` (`CA-01`), se ofrecen directamente los próximos horarios libres para reintentar en un clic; en fallos LLM o síntomas (`RN-04`), el bot explica el motivo y deriva automáticamente a Recepción preservando el contexto. | `PublicBookingPage.tsx`, `WhatsAppSimulatorPage.tsx`, `whatsapp_orchestrator.py` |

---

## 2. Guion de Prueba con Usuario Real (10–15 min)

### Perfil del Evaluador
- **Nombre / Iniciales:** Evaluador externo — Sesión de validación funcional guiada (coordinada por el equipo TurnosMed)
- **Rol simulado:** Paciente, Recepcionista y Médico (recorrido integral de las 4 tareas críticas)
- **Entorno probado:** Producción en vivo — Frontend Netlify (`https://turnosmed-utn.netlify.app`) + Backend Render (`https://turnosmed-backend-yenu.onrender.com`) + PostgreSQL/S3 Supabase
- **Fecha:** 10/12/2026 *(re-validación post mejoras QA, seguridad, logotipo y calendario interactivo: 17/12/2026)*

### Tareas Guiadas (Sin Asistencia Previa)
1. **Tarea A (Paciente — Portal Público `/reservar`):** Ingresar DNI y teléfono, elegir especialidad Cardiología, seleccionar horario y verificar el contador `TTL 05:00`, luego usar `Omitir y Confirmar Turno`.
2. **Tarea B (Paciente — Simulador WhatsApp `/whatsapp-sim`):** Identificarse con DNI, consultar turno y enviar un mensaje con síntoma clínico (`"Tengo fiebre y dolor en el pecho"`) para comprobar la derivación clara (`RN-04`).
3. **Tarea C (Recepción — `/recepcion/derivaciones` y `/recepcion/agenda`):** Tomar el ticket derivado, verificar alerta `< 24h` si aplica y registrar llegada en Sala de Espera.
4. **Tarea D (Médico — `/medico/hce/:id`):** Verificar visibilidad inmediata del banner superior de alergias graves (`GRAVE_ANAFILAXIA`), redactar evolución y comprobar cierre inmutable + adenda (`RN-03`).

---

## 3. Registro de Hallazgos y Ajustes Aplicados

| ID | Tarea | Observación del Usuario / Fricción Detectada | Severidad | Ajuste Implementado |
| :--- | :--- | :--- | :---: | :--- |
| **UX-01** | **Tarea C (Handoff WA)** | Los remitentes del historial de WhatsApp se mostraban con etiquetas técnicas crudas y el divisor de reinicio de sesión + altura del drawer de adjuntos dificultaban la lectura rápida en Recepción. | Media | **Resuelto** (commits `9676f14`, `69975cc`): mapeo de nombres legibles por remitente, ajuste de altura del drawer de adjuntos y divisor visual de reinicio de sesión. |
| **UX-02** | **Panel Admin (Usuarios)** | Los roles `ADMIN`, `MEDICO` y `RECEPCIONISTA` se distinguían únicamente por texto plano en la tabla de usuarios, haciendo más lenta la auditoría visual de matrículas `RN-07`. | Baja | **Resuelto** (commit `56e92f3`): incorporación de íconos y badges diferenciados por rol en `AdminUsersView.tsx`. |
| **UX-03** | **Tarea D (HCE / Timeout)** | El botón de simulación de inactividad `28m/30m` en modo demo no disparaba consistentemente el aviso de autoguardado `BORRADOR_PENDIENTE` (`CA-04`). | Alta | **Resuelto** (commit `402bc94`): corrección del disparador del timer de simulación garantizando la transición verificable a `BORRADOR_PENDIENTE`. |
| **UX-04** | **Tareas A–D (QA Integral y Accesibilidad)** | Se detectaron 29 detalles funcionales, responsive y de seguridad en pruebas exploratorias (tarjetas móviles en agenda, contador de 1000 chars en Handoff, búsqueda por DNI parcial, fecha aproximada en HCE, contraste/SEO Lighthouse). | Alta | **Resuelto** (PR #16 `b0f71ee`, PR #21 `5515e82` y PR #24 `5254147`): corrección integral con tests de regresión, mejoras Lighthouse SEO/A11y/CWV e integración de identidad visual oficial Custodia. |
| **UX-05** | **Tareas A y C (Agenda y Selección de Fechas)** | El selector `<input type="date">` nativo no distinguía visualmente días con turnos ocupados/libres ni permitía ver huecos disponibles en la jornada ni que el médico ajustara horarios especiales por fecha. | Media | **Resuelto** (PR #22 `ccb01bb`): mini-calendario mensual coloreado en sidebar y selector `Fecha`, grilla cronológica unificada de turnos libres/ocupados con `+ Asignar`, barra rápida por médico en Recepción, panel `Mi Horario` con excepciones por fecha extendibles y calendario verde en `/reservar`. |

### Conclusión de la Prueba
Las 4 tareas guiadas sobre el entorno productivo (`https://turnosmed-utn.netlify.app` + `https://turnosmed-backend-yenu.onrender.com`) alcanzaron una **tasa de éxito del 100%** tras aplicar los ajustes UX-01 a UX-05, confirmando el cumplimiento de las 5 heurísticas de Nielsen contrastadas en la Sección 4 de [`docs/ENTREGA_2_FINAL.md`](./ENTREGA_2_FINAL.md) y [`docs/Entrega_2_N2_TurnosMed.docx`](./Entrega_2_N2_TurnosMed.docx).
