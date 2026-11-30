"""SQLAlchemy models for `clinical_hce` (implemented in Phase 2).

Planned entities (Design.md §7.1):
- PACIENTES_ALERGIAS (logical delete only)
- PACIENTES_ANTECEDENTES (logical delete only)
- PACIENTES_MEDICACION_HABITUAL (logical delete only)
- HISTORIA_CLINICA_ENTRADAS (BORRADOR_PENDIENTE | CERRADA_INMUTABLE + Adendas)
- DOCUMENTOS_ADJUNTOS (ADMINISTRATIVO | CLINICO, private S3/MinIO)
"""
