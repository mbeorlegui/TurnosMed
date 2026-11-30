# Dominio 2 · `scheduling_whatsapp`

## Responsabilidad
- Gestión de especialidades, agendas base, franjas horarias y bloqueos (`RF-01`).
- Padrón de pacientes filiatorio (`+ Agregar Paciente`) con búsqueda indexada por DNI.
- Motor de reservas multicanal (Recepción, Portal Web público y WhatsApp) con bloqueo temporal atómico de 5 minutos (`TTL 5m` / `RN-02` / `CA-01`), sobreturnos exclusivos para Recepción y Médicos (`RN-01`), máquina de 9 estados, Sala de Espera en vivo (`RF-05`) y `Cancelar Jornada por Imprevisto` (`H-03`).
- Orquestador Híbrido de WhatsApp conmutable en tiempo real (`REGLAS` vs. `LLM` y modos `AUTOGESTION` / `HIBRIDO` / `RECEPCION`), validación de ventana de cancelación (`RN-06` / `CA-02`), Bandeja Handoff con pre-identificación obligatoria (`RF-03`), webhook Meta Cloud API y recordatorios automáticos (`RF-04`).

## Frontera de Aislamiento (`RN-04`)
Este dominio **tiene prohibido importar o consultar tablas del dominio `clinical_hce`**. El conector LLM recibe exclusivamente una grilla horaria anónima y jamás accede a alergias, antecedentes, medicación ni evoluciones.
