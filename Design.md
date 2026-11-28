# TurnosMed — Documento de Diseño Integral y Especificación de Requerimientos

> **Fuente:** Consolidado completo de `Diseno_Integral_TurnosMed_CoWork2027.pdf` (Expediente de Diseño Integral y Co-Work 2027 — Noviembre 2026).  
> **Propósito:** Servir como **única fuente de verdad técnica y funcional** para el desarrollo del proyecto, evitando relecturas del PDF original.  
> **Participantes del Diseño:** Nicolas Biancaniello, Matias Beorlegui, Guillermo Scatturice, Nicolas Perez.

---

## 1. Presentación del Programa, Problema y Alcance

### 1.1. Descripción General y Problema Central
Los consultorios multiprofesionales sufren fragmentación operativa cuando las solicitudes de turnos ingresan por múltiples canales (WhatsApp, teléfono, recepción presencial y web) sin sincronización atómica con la sala de espera y la Historia Clínica Electrónica (HCE).

**TurnosMed** es un **Sistema de Gestión de Turnos Multicanal, Sala de Espera e Historia Clínica Electrónica** diseñado para consultorios multiprofesionales. Unifica el ciclo completo de atención —desde la reserva hasta el cierre de la consulta— garantizando la confidencialidad clínica y una **segregación estricta de funciones (Separation of Duties)** entre el personal administrativo, el cuerpo médico y el administrador técnico.

### 1.2. Marco Regulatorio (Argentina)
Los datos de la Historia Clínica son datos sensibles de salud alcanzados por:
- **Ley 25.326** de Protección de Datos Personales.
- **Ley 26.529** de Derechos del Paciente.

Esto impone estricta separación de permisos entre datos administrativos y datos clínicos, auditoría de accesos, inmutabilidad médico-legal de evoluciones cerradas y borrado lógico (nunca físico) de antecedentes/alergias/medicación.

### 1.3. Alcance Incluido
1. Gestión de agendas y disponibilidad de múltiples profesionales y especialidades.
2. Reserva multicanal sincronizada en tiempo real: **Recepción (presencial/telefónica)**, **Portal Web público** y **WhatsApp híbrido**.
3. Orquestador conversacional de WhatsApp configurable (**Motor de Reglas determinístico** vs. **Asistente LLM con guardarraíles**) con protocolo de **Handoff** (derivación con pre-identificación obligatoria) hacia Recepción.
4. Recordatorios automáticos configurables por WhatsApp con confirmación o cancelación sujeta a ventana horaria configurable.
5. Gestión de **Sala de Espera en tiempo real** (check-in, llamado del médico, paso a atención y cierre).
6. Carga **opcional** de documentación adjunta por el paciente (carnet, DNI, órdenes médicas o estudios en JPG/PNG/PDF ≤ 10 MB) con segregación de visibilidad (Administrativo vs. Clínico).
7. **Historia Clínica Electrónica (HCE)** unificada por paciente para todos los médicos del consultorio, dividida rigurosamente en **Perfil Clínico Basal Estructurado** (Alergias, Antecedentes, Medicación Habitual) y **Evoluciones Episódicas Inmutables** (con soporte de Adendas y autoguardado en borrador).
8. Seguridad avanzada: **2FA diario**, **timeout por inactividad de 30 minutos con autoguardado**, **vencimiento configurable de contraseñas**, **matrícula médica obligatoria** y **backups cifrados** con dos modos de restauración.

### 1.4. Exclusiones Explícitas (Fuera de Alcance)
- Facturación electrónica, liquidación de sueldos/honorarios médicos y cobros integrados online.
- Validación automática en línea en tiempo real con obras sociales/prepagas (solo se registra la cobertura y número de afiliado a modo informativo).
- Receta electrónica homologada.
- Telemedicina por videollamada.

---

## 2. Actores, Roles y Segregación de Funciones

| Actor / Rol | Descripción y Responsabilidades | Restricciones Clave |
| :--- | :--- | :--- |
| **Recepcionista** | Opera la agenda diaria, registra pacientes rápido (`+ Agregar Paciente`), asigna turnos y **sobreturnos (RN-01)**, controla la Sala de Espera (check-in / llegadas), ejecuta cancelación de jornada por imprevisto (H-03) y atiende la **Bandeja de Derivaciones de WhatsApp (Handoff)** con contexto pre-cargado. | **Sin acceso a HCE** (`403 Forbidden`), salvo permiso explícito (`permiso_hce_especial`) que habilita **solo lectura auditada**. Ve adjuntos `ADMINISTRATIVO`, no `CLINICO`. |
| **Personal Autorizado HCE** | Personal no médico (ej. recepcionista/administrativo) habilitado explícitamente por el Administrador mediante atributo ABAC (`permiso_hce_especial = true`). | **Solo lectura auditada** de HCE (para consultar/imprimir). **Nunca puede escribir** evoluciones, alergias, antecedentes, medicación ni adendas. |
| **Médico** | Requiere **número de matrícula profesional único obligatorio (RN-07)**. Gestiona su agenda y pacientes en espera con menú lateral persistente; registra pacientes rápido (`+ Agregar Paciente`); visualiza el Perfil Basal (banner fijo de alergias, antecedentes, medicación habitual) y redacta evoluciones episódicas inmutables (RN-03) y adendas. Puede asignar sobreturnos. | No accede a la Bandeja de Derivaciones de WhatsApp (`Handoff WA`) ni a la configuración técnica del sistema. |
| **Administrador** | Rol **estrictamente técnico y de configuración**: gestiona usuarios y matrículas, configura horarios base, parametriza el motor de WhatsApp (Reglas vs. LLM y modo de operación), edita ventanas de cancelación y recordatorios, gestiona políticas de contraseñas/2FA/timeout, consulta auditoría técnica (sin datos clínicos) y ejecuta/restaura backups cifrados. | **Segregación estricta de funciones:** tiene **prohibido** el acceso (`403 Forbidden`) a agenda operativa, sala de espera, derivaciones WA, padrón/datos de pacientes o HCE. No puede descargar backups en texto plano. |
| **Paciente (Sujeto Externo)** | No accede al panel interno. Interactúa vía **Portal Web público** y **WhatsApp** para solicitar, confirmar o cancelar turnos (sujeto a RN-06) y subir documentación adjunta opcional. | Sin acceso a HCE ni a datos de terceros. No puede solicitar sobreturnos. |

---

## 3. Decisiones Arquitectónicas Clave (Alternativas Evaluadas)

### 3.1. Canal Conversacional WhatsApp: Orquestador Híbrido Configurable (A + B)
Se descartó la integración con un SaaS externo de turnos (por pérdida de control sobre reglas propias como sobreturnos/RN-06 y duplicación de padrón) y se fusionaron los enfoques de bot determinístico y LLM:
- **Motor Estructurado (Reglas / Menú numérico):** Predecible, auditable, sin costo por token, sin riesgo de alucinación.
- **Asistente IA (LLM con guardarraíl RN-04):** Comprende lenguaje natural (ej. médico y día en una frase), pero estrictamente acotado a consulta de disponibilidad horaria estructurada y toma/cancelación de turnos.
- **Conmutación en tiempo real:** El Administrador configura tanto el **Motor** (`Reglas` vs. `LLM`) como el **Modo de operación** (`Autogestión Total`, `Híbrido`, o `Solo Recepción`). Ante fallos del proveedor LLM o >2 errores de comprensión, aplica **fallback automático** o derivación a Recepción.
- **Protocolo de Handoff:** En toda derivación a Recepción, el bot captura obligatoriamente los datos identificatorios (DNI, nombre, motivo/médico buscado) y transfiere la ficha pre-cargada y el resumen del chat a la Bandeja de Derivaciones de WhatsApp.

### 3.2. Arquitectura de Software: Monolito Modular
Se eligió **Monolito Modular** por sobre Microservicios distribuidos:
- Ideal para la escala de un consultorio multiprofesional.
- Simplicidad operativa y **transacciones ACID inmediatas** en una única base PostgreSQL.
- Separación estricta de dominios en el código, permitiendo extraer el Orquestador de WhatsApp a futuro si escalara a múltiples clínicas.

### 3.3. Persistencia: PostgreSQL + Object Storage (S3 / MinIO)
- **PostgreSQL (Base Principal):** Transacciones ACID para evitar colisiones de turnos, integridad referencial fuerte (pacientes, turnos, matrículas) y soporte nativo `JSONB` para logs/sesiones de WhatsApp.
- **Object Storage (S3 / MinIO):** Desacopla binarios pesados (PDF/JPG/PNG de órdenes, carnets y estudios) de la base transaccional, con cifrado en reposo y descarga exclusiva mediante **Signed URLs temporales (5 minutos)**.
- **Descartados (evitar sobreingeniería):** Bases vectoriales (el LLM no hace RAG sobre documentos clínicos, solo consulta grilla horaria estructurada) y bases de grafos.

---

## 4. Requisitos Funcionales (RF)

| Código | Requisito Funcional | Prioridad |
| :--- | :--- | :--- |
| **RF-01** | Gestión de profesionales (con matrícula obligatoria), especialidades, franjas horarias, duración de turnos y bloqueos de agenda. | Alta |
| **RF-02** | Reserva multicanal sincronizada en tiempo real (Recepción con sobreturnos, Portal Web público y WhatsApp híbrido). | Alta |
| **RF-03** | Pre-identificación obligatoria (DNI, nombre y motivo) y transferencia de contexto (**Handoff**) desde WhatsApp hacia la Bandeja de Recepción. | Alta |
| **RF-04** | Recordatorios automáticos configurables por WhatsApp (ej. 24/48 hs antes) con confirmación o cancelación sujeta a ventana horaria (RN-06). | Media |
| **RF-05** | Gestión de Sala de Espera en vivo (check-in en recepción con registro de hora de llegada, llamado del médico, paso a atención y cierre). | Alta |
| **RF-06** | Historia Clínica Electrónica (HCE) unificada para todos los médicos del consultorio, dividida en **Perfil Basal Estructurado** y **Evoluciones Episódicas**. | Alta |
| **RF-07** | Carga opcional de documentación adjunta por el paciente (carnet, DNI, orden médica o estudios en `JPG`, `PNG` o `PDF` ≤ 10 MB) desde Portal Web o WhatsApp. | Media |
| **RF-08** | Seguridad avanzada: 2FA obligatorio en el primer login del día, cierre automático a los 30 min de inactividad con autoguardado en borrador, vencimiento configurable de contraseñas y backups cifrados con 2 modos de restauración. | Alta |

---

## 5. Reglas de Negocio (RN) y Criterios de Aceptación (CA)

### 5.1. Reglas de Negocio
- **RN-01 (Exclusividad de sobreturnos):** Los canales automáticos (Web y WhatsApp) jamás otorgan sobreturnos; solo una Recepcionista o un Médico autenticado pueden asignarlos.
- **RN-02 (Bloqueo temporal anti-colisión):** Al seleccionar un horario libre, el sistema aplica un bloqueo atómico temporal de **5 minutos (TTL)** para evitar reservas duplicadas simultáneas entre canales. Si expira sin confirmar, el turno pasa a `CANCELADO / LIBERADO`.
- **RN-03 (Inmutabilidad de evoluciones cerradas):** Una vez firmada y cerrada una evolución clínica (`CERRADA_INMUTABLE`), **no admite `UPDATE` ni `DELETE`**; cualquier aclaración o corrección posterior se registra como una **Adenda** hija vinculada (`id_entrada_padre`). La matrícula del médico se estampa automáticamente en cada evolución.
- **RN-04 (Guardarraíl clínico del LLM):** Cuando el motor LLM está activo en WhatsApp, tiene estrictamente prohibido responder sobre síntomas, diagnósticos o medicación (ante detección de síntomas deriva a Recepción), y **no posee conexión técnica alguna con la HCE** (solo accede a una grilla horaria anónima).
- **RN-05 (Documentación opcional y segregada):** La subida de archivos en la reserva es siempre opcional para no frenar el turno (se puede omitir o subir luego). Se validan tipos MIME (`JPG`, `PNG`, `PDF`) y tamaño ≤ 10 MB. Los adjuntos `ADMINISTRATIVO` (carnet, DNI, orden) son visibles para Recepción y Médicos; los adjuntos `CLINICO` (estudios médicos) requieren permiso de HCE.
- **RN-06 (Ventana límite configurable para cancelar por bot):** El Administrador define el parámetro `horas_limite_cancelacion_bot` (en horas o días, ej. 24 hs).
  - Si `tiempo_restante >= horas_limite_cancelacion_bot`: el bot/web cancela automáticamente y libera el horario.
  - Si `tiempo_restante < horas_limite_cancelacion_bot`: el bot rechaza la baja automática y deriva el caso (Handoff) con DNI, nombre y datos del turno a la Bandeja de Recepción.
- **RN-07 (Matrícula médica obligatoria):** Ningún usuario puede registrarse ni activarse con rol `MEDICO` sin cargar su `numero_matricula` (Nacional o Provincial), el cual debe ser **único** (`UNIQUE`) y validado en interfaz, lógica de negocio y `CHECK CONSTRAINT` en base de datos.
- **RN-08 (Autoguardado en borrador ante expiración de sesión):** Si un médico está redactando una evolución no guardada, el sistema muestra un **aviso a los 28 minutos** de inactividad; si alcanza los **30 minutos** sin actividad, el texto se persiste automáticamente en estado `BORRADOR_PENDIENTE` antes de cerrar la sesión, permitiendo recuperarlo al reingresar.

### 5.2. Criterios de Aceptación Comprobables (CA)
- **CA-01 (Concurrencia atómica):** Dado un único turno libre a las 10:00 hs, cuando dos pacientes intentan tomarlo en simultáneo por Web y WhatsApp, entonces el primero obtiene el bloqueo de 5 min y el segundo recibe aviso inmediato con los horarios siguientes.
- **CA-02 (Ventana de cancelación RN-06):** Dado un límite configurado en 24 hs, cuando un paciente intenta cancelar por bot faltando 8 hs, entonces el bot impide la cancelación automática y transfiere el ticket con DNI y nombre a la Bandeja de Recepción.
- **CA-03 (Segregación del Administrador):** Dado un usuario con rol Administrador, cuando inicia sesión, entonces visualiza únicamente configuración técnica, usuarios y backups, recibiendo denegación `403` ante cualquier endpoint de pacientes, agenda o HCE.
- **CA-04 (Continuidad ante Timeout 30m):** Dado un médico redactando una evolución sin guardar durante 30 minutos sin actividad, cuando expira su sesión, entonces el sistema guarda el texto como `BORRADOR_PENDIENTE` y cierra la sesión sin perder información.

---

## 6. Modelado Lógico, Máquina de Estados y Circuitos de Decisión

### 6.1. Máquina de Estados del Turno y Excepciones Operativas (Diagrama 1)

```mermaid
stateDiagram-v2
    [*] --> SOLICITADO : Selección de horario (TTL 5m / RN-02)
    SOLICITADO --> RESERVADO : Completa datos
    SOLICITADO --> CANCELADO_LIBERADO : Expira TTL 5m / abandono

    RESERVADO --> CONFIRMADO : Confirma asistencia (Recordatorio WA / Web)
    RESERVADO --> CANCELADO_LIBERADO : Cancela (>= RN-06) o por Recepción
    RESERVADO --> REPROGRAMACION_PENDIENTE : Imprevisto del Médico (H-03)

    CONFIRMADO --> EN_SALA_DE_ESPERA : Anuncia llegada (Check-in Recepción)
    CONFIRMADO --> CANCELADO_LIBERADO : Cancela (>= RN-06) o por Recepción
    CONFIRMADO --> REPROGRAMACION_PENDIENTE : Imprevisto del Médico (H-03)
    CONFIRMADO --> AUSENTE_NOSHOW : Cierre de jornada sin check-in

    EN_SALA_DE_ESPERA --> EN_ATENCION : Médico llama al paciente
    EN_SALA_DE_ESPERA --> AUSENTE_NOSHOW : Se retira de Sala de Espera

    EN_ATENCION --> FINALIZADO : Médico firma y cierra HCE (RN-03)

    FINALIZADO --> [*] : Inmutable (solo admite Adendas)
    CANCELADO_LIBERADO --> [*]
    REPROGRAMACION_PENDIENTE --> [*] : Aviso masivo WA + Prioridad en Recepción
    AUSENTE_NOSHOW --> [*]
```

**Detalle de Estados:**
1. `SOLICITADO`: Bloqueo temporal atómico de 5 min (RN-02) anti-colisión.
2. `RESERVADO`: Pendiente de confirmación; admite carga opcional de adjuntos (RF-07).
3. `CONFIRMADO`: El paciente confirmó asistencia vía recordatorio de WhatsApp o Web.
4. `EN_SALA_DE_ESPERA`: Check-in realizado en Recepción; registra `hora_llegada_sala`.
5. `EN_ATENCION`: Médico abre consulta y HCE; activo el autoguardado en borrador (H-01).
6. `FINALIZADO`: Evolución firmada e inmutable; solo admite Adendas vinculadas (RN-03).
7. `CANCELADO` / `LIBERADO`: Baja por paciente (`>= RN-06`), por Recepción, o expiración del bloqueo de 5 min.
8. `REPROGRAMACION_PENDIENTE`: Disparado por `Cancelar Jornada por Imprevisto` (H-03); envía aviso masivo por WhatsApp y prioriza reubicación en Recepción.
9. `AUSENTE` (`NO-SHOW`): Cierre de jornada sin check-in o retiro voluntario de Sala de Espera.

### 6.2. Circuito Lógico del Orquestador WhatsApp (Diagrama 2)

```mermaid
flowchart TD
    A["1. Ingreso por WhatsApp<br/>Captura obligatoria DNI + Nombre<br/>Cruza con padrón PACIENTES"] -->|DNI validado| B["2. Evaluar Modo Operación<br/>Parámetro Admin: Autogestión / Híbrido / Recepción"]
    B -->|Modo Recepción| C["3A. Bandeja Handoff Recepción<br/>Pre-carga DNI, paciente y resumen chat<br/>Recepcionista continúa atención"]
    B -->|Modo Bot / Híbrido| D["3B. Selección Motor Activo<br/>Motor Estructurado (Reglas) o Asistente IA (LLM con RN-04)"]
    D -->|Síntoma detectado / >2 fallos / fallo LLM| C
    D -->|Intención: CANCELAR| E["4A. Validar Ventana RN-06<br/>¿Tiempo restante >= horas_limite_cancelacion_bot?"]
    E -->|Sí >= RN-06| F["5A. Baja Automática<br/>Cancela turno y libera horario"]
    E -->|No < RN-06| C
    D -->|Intención: RESERVAR| G["4B. Verifica disponibilidad atómica<br/>Bloqueo temporal 5 min (RN-02)"]
    G -->|Slot bloqueado| H["5B. Adjuntos Opcionales<br/>Subir Orden/Carnet (JPG/PNG/PDF <=10MB) u OMITIR"]
    H -->|Confirma| I["6. Turno Reservado<br/>Persiste en PostgreSQL + S3<br/>Envía comprobante WhatsApp"]
```

---

## 7. Modelo de Datos y Persistencia (PostgreSQL + S3)

> **Decisión Crítica de Diseño Clínico:** Se descartó almacenar datos críticos de seguridad del paciente dentro del texto libre de evoluciones. El esquema separa rigurosamente el **Perfil Clínico Basal Estructurado** (`PACIENTES_ALERGIAS`, `PACIENTES_ANTECEDENTES`, `PACIENTES_MEDICACION_HABITUAL`) de las **Evoluciones Episódicas** (`HISTORIA_CLINICA_ENTRADAS`).  
> **Política de Borrado Clínico:** Cuando un médico desactiva una alergia, antecedente o medicación habitual (`activo = false`), **nunca se ejecuta `DELETE` físico**; se conserva el registro histórico con quién y cuándo lo desactivó para trazabilidad médico-legal.

### 7.1. Entidades y Atributos

#### 1. `USUARIOS_INTERNOS`
- **Atributos:** `id_usuario` (PK, UUID), `email` (UNIQUE), `hash_password`, `rol` (`ADMIN` | `MEDICO` | `RECEPCIONISTA`), `numero_matricula` (VARCHAR, UNIQUE, nullable solo si no es médico; Nacional o Provincial), `permiso_hce_especial` (Boolean, ABAC solo lectura HCE), `secret_2fa` (cifrado), `fecha_ultimo_cambio_pwd`, `fecha_ultimo_2fa_exitoso`, `ultima_actividad`, `activo`, `updated_at`.
- **Integridad y Acceso:**
  - `CHECK (rol != 'MEDICO' OR numero_matricula IS NOT NULL)` (RN-07).
  - El rol `ADMIN` tiene bloqueado el acceso a todas las tablas de pacientes, turnos y HCE.
  - Historial de contraseñas (o mecanismo equivalente) para impedir reutilizar las últimas contraseñas al vencer.

#### 2. `PACIENTES` (Datos Filiatorios / Administrativos)
- **Atributos:** `id_paciente` (PK, UUID), `dni` (UNIQUE INDEX), `nombre_completo`, `telefono_whatsapp`, `email`, `obra_social_prepaga`, `nro_afiliado`, `fecha_alta`, `updated_at`.
- **Integridad y Acceso:** Accesible por Recepción y Médicos. Búsqueda indexada por `dni` para pre-identificación rápida en bot y alta rápida (`+ Agregar Paciente`). Bloqueado para `ADMIN`.

#### 3. `AGENDAS_DISPONIBILIDAD`
- **Atributos:** Configuración de especialidades, franjas horarias por profesional (`id_profesional` FK -> `USUARIOS_INTERNOS`), duración de turnos y bloqueos de agenda (vacaciones, ausencias, bloqueos puntuales).

#### 4. `TURNOS`
- **Atributos:** `id_turno` (PK, UUID), `id_paciente` (FK -> `PACIENTES`), `id_profesional` (FK -> `USUARIOS_INTERNOS`), `fecha_hora_inicio`, `es_sobreturno` (Boolean, default `false`), `canal_origen` (`RECEPCION` | `WEB` | `WHATSAPP`), `estado` (`SOLICITADO` | `RESERVADO` | `CONFIRMADO` | `EN_SALA_DE_ESPERA` | `EN_ATENCION` | `FINALIZADO` | `CANCELADO` | `REPROGRAMACION_PENDIENTE` | `AUSENTE`), `hora_llegada_sala` (nullable), `bloqueo_expira_en` (para TTL 5 min RN-02), `updated_at`.
- **Integridad y Acceso:**
  - **Índice único parcial anti-colisión:** `UNIQUE (id_profesional, fecha_hora_inicio) WHERE es_sobreturno = false AND estado != 'CANCELADO'`.
  - Solo Recepción o Médico pueden crear con `es_sobreturno = true` (RN-01).

#### 5. `PACIENTES_ALERGIAS` (Perfil Basal — Dominio HCE Protegido)
- **Atributos:** `id_alergia` (PK, UUID), `id_paciente` (FK), `alergeno` (ej. Penicilina, Ibuprofeno, Látex, Maní), `tipo_alergia` (`MEDICAMENTO` | `ALIMENTO` | `AMBIENTAL` | `OTRO`), `severidad` (`LEVE` | `MODERADA` | `GRAVE_ANAFILAXIA`), `reaccion_observada`, `fecha_registro`, `id_profesional_registra` (FK), `activo` (Boolean), `updated_at`.
- **Integridad y Acceso:** Exclusivo Médicos (lectura/escritura) y Autorizados HCE (solo lectura). Renderizado fijo en el banner superior de alerta del Visor Médico. Nunca visible al bot ni a Recepción sin permiso.

#### 6. `PACIENTES_ANTECEDENTES` (Perfil Basal — Dominio HCE Protegido)
- **Atributos:** `id_antecedente` (PK, UUID), `id_paciente` (FK), `categoria` (`MEDICO` | `QUIRURGICO` | `FAMILIAR` | `TOXICOLOGICO`), `descripcion`, `fecha_aproximada`, `observaciones`, `id_profesional_registra` (FK), `activo` (Boolean), `updated_at`.
- **Propósito:** Estandariza patologías crónicas, cirugías previas y antecedentes familiares/toxicológicos sin tener que revisar decenas de notas antiguas.

#### 7. `PACIENTES_MEDICACION_HABITUAL` (Perfil Basal — Dominio HCE Protegido)
- **Atributos:** `id_medicacion` (PK, UUID), `id_paciente` (FK), `principio_activo_o_nombre` (ej. Enalapril 10 mg), `dosis_frecuencia` (ej. 1 comprimido cada 24 horas), `fecha_inicio`, `id_profesional_registra` (FK), `activo` (Boolean), `updated_at`.
- **Propósito:** Seguimiento de tratamientos crónicos para evaluar interacciones farmacológicas antes de nuevas indicaciones.

#### 8. `HISTORIA_CLINICA_ENTRADAS` (Evoluciones Episódicas — Dominio HCE Protegido)
- **Atributos:** `id_entrada` (PK, UUID), `id_paciente` (FK), `id_profesional` (FK), `id_turno` (FK), `estado_entrada` (`BORRADOR_PENDIENTE` | `CERRADA_INMUTABLE`), `motivo_consulta`, `evolucion_texto`, `id_entrada_padre` (FK nullable para Adendas), `fecha_hora_registro`, `updated_at`.
- **Integridad y Acceso:**
  - Admite estado `BORRADOR_PENDIENTE` (autoguardado H-01 / RN-08).
  - Una vez en `CERRADA_INMUTABLE`, **prohibido `UPDATE`/`DELETE`**; solo admite inserción de Adendas hijas (`id_entrada_padre`) (RN-03). Estampa automáticamente el `numero_matricula` del profesional.

#### 9. `DOCUMENTOS_ADJUNTOS`
- **Atributos:** `id_documento` (PK, UUID), `id_paciente` (FK), `id_turno` (FK nullable), `categoria` (`ADMINISTRATIVO` | `CLINICO`), `mime_type` (`image/jpeg` | `image/png` | `application/pdf`, tamaño ≤ 10 MB), `ruta_storage_privado`, `created_at`, `updated_at`.
- **Integridad y Acceso:** Binario en Bucket S3/MinIO privado cifrado; acceso exclusivo vía **Signed URLs temporales (5 minutos)**. `ADMINISTRATIVO` visible a Recepción y Médicos; `CLINICO` restringido a permisos de HCE.

#### 10. `SESIONES_WHATSAPP_HANDOFF`
- **Atributos:** `id_sesion` (PK, UUID), `id_paciente` (FK nullable hasta validar DNI), `telefono_whatsapp`, `modo_actual` (`BOT_REGLAS` | `BOT_LLM` | `HANDOFF_RECEPCION`), `resumen_contexto` (JSONB/texto con DNI, nombre, motivo, historial de mensajes), `estado_ticket`, `id_recepcionista_asignado` (FK nullable), `updated_at`.

#### 11. `AUDITORIA_ACCESOS_HCE` (y Auditoría General Inmutable)
- **Atributos:** `id_auditoria` (PK, UUID), `id_usuario` (quién), `fecha_hora` (cuándo), `id_paciente` (qué paciente), `accion` (ej. `LEER_HCE`, `CREAR_EVOLUCION`, `DESCARGAR_ADJUNTO_CLINICO`, `INTENTO_403`), `metadata` (JSONB).
- **Nota:** El Administrador puede auditar eventos técnicos/seguridad del sistema sin exposición de datos clínicos ni nombres/detalles de pacientes.

#### 12. `PARAMETROS_Y_BACKUPS` (Parámetros del Consultorio + `HISTORIAL_BACKUPS`)
- **Atributos de Parámetros:** `horas_limite_cancelacion_bot` (RN-06), `horas_recordatorio_wa` (ej. 24/48 hs), `dias_vencimiento_password` (INT, ej. 90 días), `timeout_inactividad_min` (30 min), `modo_whatsapp` (`AUTOGESTION` | `HIBRIDO` | `RECEPCION`), `motor_bot` (`REGLAS` | `LLM`), configuración de backup automático (activo, frecuencia diaria/semanal, hora de ejecución ej. `02:00`, retención).
- **Atributos de `HISTORIAL_BACKUPS`:** `id_backup`, `fecha_hora`, `tipo` (`AUTOMATICO` | `MANUAL`), `ruta_boveda`, `hash_hmac`, `tamano_bytes`, `estado`, `ejecutado_por`.
- **Integridad y Acceso:** Administrado **exclusivamente** por el rol `ADMIN`.

---

## 8. Arquitectura de Componentes, Integraciones y Límites de Confianza (Diagrama 4)

### 8.1. Integraciones Externas
1. **Actores Web Internos y Públicos:** Recepcionista, Médico (con Matrícula), Administrador (solo configuración), Paciente Web.
2. **Meta WhatsApp Cloud API:** Envío/recepción de mensajes, botones interactivos, adjuntos y recordatorios automáticos (24/48 hs). Validación obligatoria de firma de webhook.
3. **Proveedor IA / LLM Externo (Opcional):** Recibe **únicamente la grilla horaria anónima** y mensajes acotados a turnos. **Aislado al 100% de la HCE** y de tablas clínicas (RN-04).

### 8.2. Límite de Confianza Externo
- `TLS 1.3` en tránsito.
- Validación de firma de Webhook (Meta WhatsApp Cloud API).
- `2FA` obligatorio en el 1° login del día + `Timeout` de inactividad de 30 minutos.

### 8.3. Módulos Internos del Monolito Modular
1. **Módulo de Seguridad y Admin:**
   - Autenticación (2FA diario + Timeout 30m).
   - Política de vencimiento de contraseñas y validación de matrícula obligatoria (RN-07).
   - Segregación de funciones (bloqueo `403` de Admin a pacientes/agenda/HCE).
   - Gestor de Backups Cifrados (Modo 1 Desde Cero / Modo 2 Diferencial).
2. **Módulo Turnos y Orquestador WA:**
   - Motor de reservas con concurrencia atómica (`TTL 5m`, RN-02).
   - Selector dinámico `Reglas` vs. `LLM` y modos de operación.
   - Validador de ventana de cancelación (RN-06).
   - Pre-identificación obligatoria y Bandeja Handoff.
   - Sala de Espera en vivo y `Cancelar Jornada por Imprevisto` (H-03).
3. **Módulo Clínico (HCE) y Adjuntos:**
   - Perfil Basal Estructurado (Alergias, Antecedentes, Medicación Habitual).
   - Evoluciones Episódicas inmutables + Adendas (RN-03).
   - Autoguardado en borrador ante timeout 30m (H-01).
   - Validador MIME (`JPG/PNG/PDF <= 10 MB`) y generador de Signed URLs (5 min).

### 8.4. Límite de Confianza de Datos
- Red privada interna, cifrado en reposo `AES-256`, auditoría inmutable.
- **Almacenes:** PostgreSQL (Base Principal) + Bucket S3/MinIO Privado (Objetos) + Bóveda de Backups Cifrados (Paquete cifrado con Pwd Admin + App Key + Recovery Key H-02).

---

## 9. Diseño de Experiencia, Navegación y Wireframes (Diagrama 5)

### 9.1. Panel Recepcionista
- **Menú lateral izquierdo:**
  - `Agenda y Sala de Espera`
  - `Derivaciones WhatsApp` (con badge contador de casos pendientes)
  - `Padrón de Pacientes`
  - `[+ Agregar Paciente]` (acceso rápido directo)
- **Área principal — Agenda del Día y Control de Turnos:**
  - Selector/filtro por profesional (`Todos los Médicos` o médico específico).
  - Acciones globales: `[+ Turno]`, `[+ Sobreturno (RN-01)]`, `[Cancelar Jornada (H-03)]`.
  - Tabla sincronizada en tiempo real con columnas: `Hora` (etiqueta visual si es `Sobreturno`), `Paciente / DNI`, `Médico (Especialidad)`, `Canal / Adjuntos` (ej. `Web · Orden.pdf`, `WhatsApp · Carnet.jpg`, `WhatsApp · Sin adjunto`, `Recepción (Sobreturno)`, `Web · Omitió adjunto`), `Estado`, `Acción Operativa` (`Marcar Llegada`, `Pasar a Atención`, `Ver Ficha Admin.`).
- **Paneles operativos integrados:**
  - **Sala de Espera:** Lista de pacientes presentes con hora de llegada y acceso rápido `[Ver Orden PDF]` (solo adjuntos administrativos).
  - **Handoff WhatsApp:** Tickets derivados (con alerta visual si es cancelación `< 24h` / RN-06) y botón `[Tomar Caso]` con contexto pre-cargado (DNI, paciente y chat).

### 9.2. Visor Médico (HCE)
- **Menú lateral izquierdo persistente** (siempre visible incluso durante una consulta):
  - `Mi Agenda y Sala de Espera`
  - `Pacientes`
  - `[+ Agregar Paciente]`
  - *(Sin opción de `Derivaciones WhatsApp`)*.
- **Cabecera fija de seguridad clínica (Banner superior):**
  - Alerta visual prominente y fija con las alergias activas del paciente (ej. `[!] ALERGIA GRAVE: PENICILINA (Anafilaxia) | LÁTEX`).
- **Cuerpo de la HCE:**
  - **Perfil Basal:** Antecedentes (Médicos/Quirúrgicos/Familiares/Toxicológicos), Medicación Habitual y Estudios PDF (adjuntos clínicos).
  - **Evolución Actual:** Editor con autoguardado automático en borrador ante timeout de 30m (aviso a los 28m) y botón `[Cerrar Inmutable]`.
  - **Evoluciones Previas:** Listado cronológico de solo lectura con botón `[+ Adenda]` sobre evoluciones cerradas.

### 9.3. Panel Administrador (Solo Configuración — Sin Acceso a Pacientes)
- **Menú lateral izquierdo:**
  - `Usuarios y Matrículas`
  - `Configuración Bot (LLM / Reglas)`
  - `Reglas y Seguridad / Backups`
  - `Auditoría (Sin Pacientes)`
  - *(Sin `Agenda`, sin `Derivaciones WA`, sin `Pacientes` ni `+ Agregar Paciente`)*.
- **Bloques de configuración:**
  - **Bot WA y Reglas:** Selector de Motor (`Reglas` / `LLM`), Modo de Operación (`Autogestión` / `Híbrido` / `Recepción`), Ventana de cancelación editable (`[24] [Horas / Días]`), Recordatorios editables (`[48] [Horas]`), botón `[Guardar Cambios]`.
  - **Seguridad de Cuentas y Sesiones:** Vencimiento de contraseñas (`[90] días`), Cierre por inactividad (`[30] minutos`), 2FA obligatorio en 1° ingreso del día (`[x] Activo`).
  - **Backups Cifrados y Restauración:** Configuración de backup automático programado (frecuencia diaria/semanal, hora ej. `02:00`, retención), campo `Contraseña de Cifrado de Backup`, botón `[Ejecutar Copia de Seguridad Manual Ahora]`, botones `[Modo 1: Restaurar desde 0 (Servidor Nuevo)]` y `[Modo 2: Verificar y Actualizar Faltantes (Diferencial)]`, e historial de backups.

### 9.4. Portal Público de Reserva Web y Canal WhatsApp
- **Pasos del Portal Web:**
  1. Ingreso de DNI y Teléfono.
  2. Selección de Especialidad y Médico.
  3. Selección de Horario Libre (inicia contador visible de **Bloqueo TTL 05:00 min**).
  4. Carga de Orden/Carnet (Opcional — botón `Omitir`).
  5. Confirmación y comprobante.
- **Canal WhatsApp Híbrido:** Pre-identifica por DNI, opera por Menú o LLM, valida RN-06 en cancelaciones y transfiere contexto completo a Recepción ante solicitud de ayuda, síntomas, cancelación fuera de término o >2 fallos.

---

## 10. Seguridad, Control de Acceso y Backups Cifrados

### 10.1. Matriz de Control de Acceso (RBAC + ABAC)

| Capacidad / Recurso del Sistema | Paciente | Recepcionista | Personal Autorizado HCE | Médico (Con Matrícula) | Administrador |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Reservar / Cancelar turno propio (sujeto a RN-06) | Sí | Sí | Sí | Sí | **No (403)** |
| Operar Agenda, Sala de Espera, Sobreturnos y Handoff WA | No | Sí | Sí | Sí *(Sin Handoff WA)* | **No (403)** |
| Alta rápida (`+ Agregar Paciente`) y ver Ficha Administrativa | Datos propios | Sí | Sí | Sí | **No (403)** |
| Leer HCE (Alergias, Antecedentes, Medicación y Evoluciones) | **No (403)** | **No (403)** | Sí *(Solo Lectura Auditada)* | Sí *(Auditado)* | **No (403)** |
| Escribir en HCE (Evoluciones, Borradores, Adendas y Basal) | No | No | No | **Sí (Exclusivo Médico)** | **No (403)** |
| Configurar Bot, Reglas, Vencimiento de Claves y Backups | No | No | No | No | **Sí (Exclusivo Admin)** |

### 10.2. Políticas de Autenticación y Sesiones
1. **Doble Factor de Autenticación (2FA) diario:** Exigido obligatoriamente en el primer inicio de sesión de cada día calendario (`00:00` a `23:59`) para todo usuario interno (TOTP por app autenticadora o código OTP temporal). Al validarse, el backend registra `fecha_ultimo_2fa_exitoso = HOY` asociado al dispositivo/token firmado; reingresos dentro del mismo día (incluso tras logout o timeout) requieren solo contraseña.
2. **Cierre automático por inactividad (30 minutos) + Autoguardado:** Cada petición al servidor renueva `ultima_actividad`. A los **28 minutos** sin interacción se muestra aviso en pantalla; a los **30 minutos** el token expira automáticamente y el frontend bloquea/redirige al login. Si un médico tenía una evolución abierta sin guardar, se persiste automáticamente como `BORRADOR_PENDIENTE` antes del cierre.
3. **Vencimiento configurable de contraseñas:** El Administrador define `dias_vencimiento_password` (ej. 60 o 90 días) para Médicos y Recepcionistas. Al cumplirse el plazo desde `fecha_ultimo_cambio_pwd`, se fuerza renovación al iniciar sesión impidiendo reutilizar las últimas contraseñas usadas.

### 10.3. Política de Backups Cifrados y Doble Modo de Restauración
Para que el Administrador pueda gestionar backups **sin poder abrir ni leer datos de pacientes fuera del sistema**:
- **Cifrado Híbrido Exclusivo de Aplicación:**
  - Al generar un backup (automático o manual), se exige una contraseña definida por el Administrador, combinada criptográficamente mediante **KDF** con la clave maestra de aplicación (`APP_MASTER_KEY` protegida en el entorno del servidor) y respaldada por una **Clave Maestra de Recuperación física (`Recovery Key`, H-02)** emitida durante la instalación inicial para resguardo de la dirección médica.
  - Empaquetado en formato propietario cifrado con **`AES-256-GCM`** + firma de integridad **`HMAC-SHA256`**. Ninguna herramienta externa (lector SQL o descompresor común) puede abrirlo.
- **Modo 1 — Restauración Completa desde Cero (Disaster Recovery / Servidor Nuevo):**
  - En una instalación limpia, el Administrador sube el paquete de backup e ingresa la contraseña del backup junto con la `Recovery Key` / clave maestra de instancia. El sistema reconstruye íntegramente el esquema de base de datos, configuraciones y el bucket S3 de adjuntos.
- **Modo 2 — Verificación y Actualización Diferencial (Recuperación ante pérdida parcial):**
  - Descifra el backup en memoria temporal segura, compara **UUIDs** y timestamps (`updated_at` / `fecha_hora_registro`) contra la base activa, verifica integridad, muestra una **previsualización** al Administrador e inserta/repara únicamente registros o adjuntos faltantes **sin sobrescribir cambios más recientes** y respetando la inmutabilidad de la HCE (RN-03).

---

## 11. Auditoría Red-Team: Casos Límite y Resoluciones Obligatorias

| ID | Escenario Adversarial / Caso Límite | Resolución Obligatoria en el Sistema |
| :--- | :--- | :--- |
| **H-01** | Expiración de sesión de 30 min mientras el médico redacta una evolución extensa sin guardar. | Aviso a los **28 min** y autoguardado automático en estado `BORRADOR_PENDIENTE` al expirar los **30 min**. Al reingresar el mismo día (sin repetir 2FA), el médico recupera su borrador. |
| **H-02** | Pérdida del servidor original o de la llave interna `APP_MASTER_KEY` al ejecutar Modo 1 de restauración. | Emisión única de una **Clave de Recuperación Maestra (`Recovery Key`)** durante la instalación inicial para resguardo físico de la dirección médica, requerida junto con la contraseña del backup en un servidor nuevo. |
| **H-03** | Ausencia imprevista de un médico que obliga a suspender toda su agenda del día. | Función **`Cancelar Jornada por Imprevisto`**: pasa todos los turnos afectados a `REPROGRAMACION_PENDIENTE`, dispara aviso masivo por WhatsApp a los pacientes afectados y los prioriza para reubicación en Recepción. |
| **H-04** | Riesgo de sobrescribir turnos o estados recientes al ejecutar el Modo 2 de restauración diferencial. | Conciliación por **UUID** y **`updated_at`**: restaura únicamente registros/archivos faltantes y respeta estados modificados posteriormente al backup, mostrando previsualización previa confirmación al Administrador. |

---

## 12. Supuestos Técnicos a Validar Durante la Implementación
1. **Meta WhatsApp Cloud API:** Costos y límites de plantillas de inicio de conversación (especialmente para recordatorios 24/48 hs y avisos masivos por H-03).
2. **Validación de Matrícula Médica (RN-07):** Homologación del formato de número de matrícula según colegio médico provincial/nacional aplicable.
3. **Volumen de Object Storage en Disaster Recovery (Modo 1):** Tiempos de transferencia y restauración desde/hacia el bucket S3/MinIO ante volúmenes altos de estudios médicos en PDF/imágenes.
