============================= test session starts ==============================
platform linux -- Python 3.12.16, pytest-8.3.4, pluggy-1.7.0 -- /usr/local/bin/python3.12
cachedir: .pytest_cache
rootdir: /app
configfile: pyproject.toml
testpaths: tests
plugins: anyio-4.16.0, cov-6.0.0
collecting ... collected 73 items

tests/test_admin_metrics_dashboard.py::test_telemetry_store_tracks_tokens_models_endpoints_and_rpm PASSED [  1%]
tests/test_admin_metrics_dashboard.py::test_collect_server_metrics_returns_structured_host_info PASSED [  2%]
tests/test_admin_metrics_dashboard.py::test_admin_metrics_dashboard_endpoints_and_rbac PASSED [  4%]
tests/test_ci_startup.py::test_app_lifespan_startup_and_root_metadata PASSED [  5%]
tests/test_ci_startup.py::test_health_endpoint_reports_overall_status_from_dependencies PASSED [  6%]
tests/test_ci_startup.py::test_ensure_private_buckets_retries_until_storage_ready PASSED [  8%]
tests/test_ci_startup.py::test_live_postgresql_connectivity_in_ci PASSED [  9%]
tests/test_interactive_calendar.py::test_interactive_calendar_operational_public_and_ca03_segregation FAILED [ 10%]
tests/test_interactive_calendar.py::test_doctor_general_schedule_and_extended_date_overrides_affect_availability_and_booking FAILED [ 12%]
tests/test_interactive_calendar.py::test_doctor_my_schedules_crud_overlap_replace_and_cross_doctor_isolation PASSED [ 13%]
tests/test_ollama_provider.py::test_create_openai_client_uses_ollama_provider PASSED [ 15%]
tests/test_ollama_provider.py::test_ollama_provider_parses_valid_scheduling_json_and_records_usage PASSED [ 16%]
tests/test_ollama_provider.py::test_ollama_provider_enforces_rn04_and_llm01_before_inference PASSED [ 17%]
tests/test_ollama_provider.py::test_ollama_provider_falls_back_gracefully_when_local_daemon_unreachable PASSED [ 19%]
tests/test_phase1_foundation.py::test_database_url_normalizes_for_psycopg3 PASSED [ 20%]
tests/test_phase1_foundation.py::test_metrics_endpoint_returns_http_and_llm_telemetry PASSED [ 21%]
tests/test_phase1_foundation.py::test_openapi_swagger_and_domain_routes_registered PASSED [ 23%]
tests/test_phase1_foundation.py::test_domain_status_endpoints_and_response_headers PASSED [ 24%]
tests/test_phase1_foundation.py::test_sanitize_payload_redacts_secrets_pii_and_clinical_data PASSED [ 26%]
tests/test_phase1_foundation.py::test_structured_json_formatter_and_llm_telemetry PASSED [ 27%]
tests/test_phase1_foundation.py::test_rn04_scheduling_domain_never_imports_clinical_hce PASSED [ 28%]
tests/test_phase2_models_and_seed.py::test_all_phase2_entities_registered_in_metadata PASSED [ 30%]
tests/test_phase2_models_and_seed.py::test_seed_is_idempotent_and_populates_all_roles_and_entities PASSED [ 31%]
tests/test_phase2_models_and_seed.py::test_rn07_medico_requires_unique_matricula PASSED [ 32%]
tests/test_phase2_models_and_seed.py::test_rn02_partial_unique_index_prevents_double_booking_but_allows_sobreturno_and_cancelled PASSED [ 34%]
tests/test_phase2_models_and_seed.py::test_rn03_closed_hce_is_immutable_and_basal_forbids_physical_delete PASSED [ 35%]
tests/test_phase3_security.py::test_totp_secret_aes256_gcm_roundtrip_and_verification PASSED [ 36%]
tests/test_phase3_security.py::test_owasp_api3_production_secrets_validation PASSED [ 38%]
tests/test_phase3_security.py::test_privacy_ley25326_sanitization_and_slot_anonymization PASSED [ 39%]
tests/test_phase3_security.py::test_owasp_api4_rate_limiting_blocks_excessive_requests_and_exempts_health PASSED [ 41%]
tests/test_phase3_security.py::test_daily_2fa_login_logout_and_same_day_relogin PASSED [ 42%]
tests/test_phase3_security.py::test_inactivity_warning_at_28m_and_timeout_expiration_at_30m PASSED [ 43%]
tests/test_phase3_security.py::test_password_expiration_and_history_reuse_block PASSED [ 45%]
tests/test_phase3_security.py::test_ca03_rbac_abac_matrix_admin_audit_and_rn07_user_creation PASSED [ 46%]
tests/test_phase4_scheduling.py::test_rf01_admin_specialties_schedules_and_operational_blocks FAILED [ 47%]
tests/test_phase4_scheduling.py::test_patient_quick_registration_and_search_by_dni PASSED [ 49%]
tests/test_phase4_scheduling.py::test_ca01_atomic_concurrent_hold_ttl_expiration_and_rn06_cancel FAILED [ 50%]
tests/test_phase4_scheduling.py::test_rn01_sobreturno_waiting_room_lifecycle_and_h03_cancel_day FAILED [ 52%]
tests/test_phase5_whatsapp.py::test_rn04_clinical_guardrail_and_owasp_llm01_detection PASSED [ 53%]
tests/test_phase5_whatsapp.py::test_llm_connector_success_guardrail_and_fallback_telemetry PASSED [ 54%]
tests/test_phase5_whatsapp.py::test_meta_webhook_hmac_signature_validation PASSED [ 56%]
tests/test_phase5_whatsapp.py::test_rules_engine_preidentification_booking_consult_and_rn06_cancel FAILED [ 57%]
tests/test_phase5_whatsapp.py::test_realtime_admin_switch_llm_guardrails_errors_handoff_and_ca02 PASSED [ 58%]
tests/test_phase5_whatsapp.py::test_meta_webhook_endpoints_and_rf04_reminders PASSED [ 60%]
tests/test_phase6_clinical_hce.py::test_rn05_attachment_validation_mime_magic_bytes_and_size_limit PASSED [ 61%]
tests/test_phase6_clinical_hce.py::test_hce_rbac_abac_basal_profile_and_logical_deactivation PASSED [ 63%]
tests/test_phase6_clinical_hce.py::test_ca04_autosave_timeout_h01_rn03_immutable_close_and_addenda PASSED [ 64%]
tests/test_phase6_clinical_hce.py::test_rf07_rn05_segregated_attachments_and_signed_urls PASSED [ 65%]
tests/test_phase7_backups.py::test_tmbak_hybrid_crypto_dual_wrap_opaque_and_tamper_detection PASSED [ 67%]
tests/test_phase7_backups.py::test_phase7_rbac_recovery_key_manual_scheduled_and_retention FAILED [ 68%]
tests/test_phase7_backups.py::test_phase7_mode2_differential_preview_and_apply_h04_rn03 FAILED [ 69%]
tests/test_phase7_backups.py::test_phase7_mode1_disaster_recovery_on_new_server_h02 FAILED [ 71%]
tests/test_phase9_acceptance.py::test_phase9_ca03_exhaustive_admin_and_reception_segregation PASSED [ 72%]
tests/test_phase9_acceptance.py::test_phase9_ca04_post_timeout_race_grace_and_logout_rejection PASSED [ 73%]
tests/test_phase9_acceptance.py::test_phase9_bootstrap_and_production_secrets_enforcement PASSED [ 75%]
tests/test_phase9_acceptance.py::test_phase9_consolidated_acceptance_smoke FAILED [ 76%]
tests/test_qa_bugfixes.py::test_bug18_antecedente_fecha_aproximada_validation PASSED [ 78%]
tests/test_qa_bugfixes.py::test_bug20_whatsapp_simulator_blocked_when_demo_mode_disabled_and_dni_masked PASSED [ 79%]
tests/test_qa_bugfixes.py::test_bug21_rate_limiter_prunes_keys_and_ignores_spoofed_xff PASSED [ 80%]
tests/test_qa_bugfixes.py::test_bug27_totp_anti_replay_blocks_code_reuse PASSED [ 82%]
tests/test_qa_bugfixes.py::test_bug29_bounded_upload_readers_reject_oversized_streams PASSED [ 83%]
tests/test_qa_bugfixes.py::test_bug07_seed_uses_clean_reception_names_without_fixed_abac_suffixes PASSED [ 84%]
tests/test_qa_bugfixes.py::test_bug12_bug13_bug20_whatsapp_single_handoff_hold_retention_and_masked_session FAILED [ 86%]
tests/test_qa_bugfixes.py::test_bug14_bug24_internal_appointment_validation_and_cross_doctor_isolation FAILED [ 87%]
tests/test_qa_bugfixes.py::test_bug23_bug25_bug27_bug29_hce_draft_ownership_audit_public_attachments_and_2fa_rollover PASSED [ 89%]
tests/test_security_audit_hardening.py::test_crit03_redacts_patient_messages_meta_webhook_and_totp_code PASSED [ 90%]
tests/test_security_audit_hardening.py::test_crit03_path_uuid_and_dni_scrubbed_for_admin_audit_and_telemetry PASSED [ 91%]
tests/test_security_audit_hardening.py::test_low01_security_headers_no_store_and_request_id_sanitization PASSED [ 93%]
tests/test_security_audit_hardening.py::test_high04_llm_unicode_zero_width_clinical_terms_and_pii_scrubbing PASSED [ 94%]
tests/test_security_audit_hardening.py::test_high06_and_high07_backup_attachment_validation_and_zip_bomb_guard PASSED [ 95%]
tests/test_security_audit_hardening.py::test_med04_presigned_url_uses_attachment_disposition PASSED [ 97%]
tests/test_security_audit_hardening.py::test_med05_production_secret_validation_enforces_separation_and_cors PASSED [ 98%]
tests/test_security_audit_hardening.py::test_med06_meta_webhook_wamid_deduplication PASSED [100%]

=================================== FAILURES ===================================
______ test_interactive_calendar_operational_public_and_ca03_segregation _______
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...
E                ^

The above exception was the direct cause of the following exception:
tests/test_interactive_calendar.py:80: in test_interactive_calendar_operational_public_and_ca03_segregation
    r_recep = client.get(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:514: in get
    return super().get(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1053: in get
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:137: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/scheduling_whatsapp/router.py:405: in operational_calendar_summary
    return compute_operational_calendar_summary(
app/domains/scheduling_whatsapp/service.py:1172: in compute_operational_calendar_summary
    days = _compute_calendar_days(
app/domains/scheduling_whatsapp/service.py:1041: in _compute_calendar_days
    overrides_map = _load_active_overrides_map(
app/domains/scheduling_whatsapp/service.py:840: in _load_active_overrides_map
    rows = db.execute(stmt).all()
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2362: in execute
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2247: in _execute_internal
    result: Result[Any] = compile_state_cls.orm_execute_statement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/context.py:305: in orm_execute_statement
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at, usuarios_internos.nombre_completo, especialidades.nombre 
E   FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda_excepciones_dia.id_profesional = usuarios_internos.id_usuario LEFT OUTER JOIN especialidades ON agenda_excepciones_dia.id_especialidad = especialidades.id_especialidad 
E   WHERE agenda_excepciones_dia.fecha >= %(fecha_1)s::DATE AND agenda_excepciones_dia.fecha <= %(fecha_2)s::DATE AND usuarios_internos.activo IS true AND usuarios_internos.rol = %(rol_1)s::VARCHAR AND usuarios_internos.numero_matricula IS NOT NULL]
E   [parameters: {'fecha_1': datetime.date(2027, 1, 1), 'fecha_2': datetime.date(2027, 1, 31), 'rol_1': 'MEDICO'}]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:45:24.922474+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "4913b1dd-a6b4-4231-97aa-fc8ec060311e", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 129.02, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:24.925117+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:25.027441+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "70fe6e68-f822-42c4-aae0-a11873869852", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 99.55, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:25.029674+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:25.121421+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "ebc30e4f-c4af-47fc-a817-ba4b5d208c46", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 89.24, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:25.123153+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:25.132814+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "310dacc8-64b6-47d4-be12-67f676f340ef", "message": "HTTP request completed", "http": {"method": "GET", "path": "/api/v1/scheduling/calendar-summary", "status_code": 403, "latency_ms": 7.34, "client_ip": "testclient"}}
{"timestamp": "2026-12-18T12:45:25.135914+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: GET http://testserver/api/v1/scheduling/calendar-summary?year=2027&month=1 \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:25.145335+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "4a490edc-e1c9-414a-8ae2-0d509c3574d9", "message": "HTTP request completed", "http": {"method": "GET", "path": "/api/v1/public/availability/calendar", "status_code": 403, "latency_ms": 6.73, "client_ip": "testclient"}}
{"timestamp": "2026-12-18T12:45:25.147303+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: GET http://testserver/api/v1/public/availability/calendar?year=2027&month=1 \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:25.182243+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "f6b02bc0-808b-4646-b608-a1e075a45979", "message": "Unhandled HTTP exception", "http": {"method": "GET", "path": "/api/v1/scheduling/calendar-summary", "status_code": 500, "latency_ms": 32.1, "client_ip": "testclient"}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...\n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional,"}}
_ test_doctor_general_schedule_and_extended_date_overrides_affect_availability_and_booking _
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia 
E                ^

The above exception was the direct cause of the following exception:
tests/test_interactive_calendar.py:174: in test_doctor_general_schedule_and_extended_date_overrides_affect_availability_and_booking
    r_ov = client.post(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:593: in post
    return super().post(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1144: in post
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:137: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/scheduling_whatsapp/router.py:498: in medico_upsert_my_overrides
    return upsert_my_schedule_overrides(db, payload, actor)
app/domains/scheduling_whatsapp/service.py:600: in upsert_my_schedule_overrides
    db.scalars(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2470: in scalars
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2247: in _execute_internal
    result: Result[Any] = compile_state_cls.orm_execute_statement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/context.py:305: in orm_execute_statement
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia 
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at 
E   FROM agenda_excepciones_dia 
E   WHERE agenda_excepciones_dia.id_profesional = %(id_profesional_1)s::UUID AND agenda_excepciones_dia.fecha IN (%(fecha_1_1)s::DATE, %(fecha_1_2)s::DATE, %(fecha_1_3)s::DATE)]
E   [parameters: {'id_profesional_1': UUID('10000000-0000-0000-0000-000000000002'), 'fecha_1_1': datetime.date(2027, 1, 12), 'fecha_1_2': datetime.date(2027, 1, 13), 'fecha_1_3': datetime.date(2027, 1, 14)}]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:45:27.698080+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "8661e786-3ef8-4d02-9d5f-4a4a4744a6da", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 106.58, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:27.700511+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:27.790092+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "c66fbea7-717e-4220-9259-d9e343a528f1", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 87.02, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:27.792014+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:27.880582+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "97154eca-c7a5-49d1-b873-44b9bcad5bb8", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 86.59, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:27.882550+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:27.977221+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "482b5b23-944c-4f31-bcae-5136dfb4021f", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 91.2, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:27.979112+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:27.986819+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "2bd7e456-f194-475f-994b-3d087ba11962", "message": "HTTP request completed", "http": {"method": "GET", "path": "/api/v1/scheduling/my-schedules", "status_code": 403, "latency_ms": 5.8, "client_ip": "testclient"}}
{"timestamp": "2026-12-18T12:45:27.988126+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: GET http://testserver/api/v1/scheduling/my-schedules \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:28.006188+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "caa2fecd-672c-4026-9e7a-e10b0f862a51", "message": "HTTP request completed", "http": {"method": "GET", "path": "/api/v1/scheduling/my-schedules", "status_code": 403, "latency_ms": 15.98, "client_ip": "testclient"}}
{"timestamp": "2026-12-18T12:45:28.008142+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: GET http://testserver/api/v1/scheduling/my-schedules \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:28.026565+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "fd0346f4-de7b-490e-8758-ff1f0ca6fe47", "message": "HTTP request completed", "http": {"method": "GET", "path": "/api/v1/scheduling/my-schedule-overrides", "status_code": 403, "latency_ms": 16.21, "client_ip": "testclient"}}
{"timestamp": "2026-12-18T12:45:28.028218+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: GET http://testserver/api/v1/scheduling/my-schedule-overrides \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:28.071068+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "bc2ed922-7c5b-41b7-af70-557933c9f785", "message": "HTTP request completed", "http": {"method": "PUT", "path": "/api/v1/scheduling/my-schedules/general", "status_code": 200, "latency_ms": 40.45, "client_ip": "testclient"}, "payload": {"id_especialidad": "20000000-0000-0000-0000-000000000001", "dias_semana": [5], "hora_inicio": "09:00:00", "hora_fin": "11:00:00", "duracion_minutos": 30, "reemplazar_existentes": false}}
{"timestamp": "2026-12-18T12:45:28.072958+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: PUT http://testserver/api/v1/scheduling/my-schedules/general \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:28.094917+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "166a66a3-462c-4e64-a32e-0e1328f64d4f", "message": "Unhandled HTTP exception", "http": {"method": "POST", "path": "/api/v1/scheduling/my-schedule-overrides", "status_code": 500, "latency_ms": 19.53, "client_ip": "testclient"}, "payload": {"fecha_inicio": "[REDACTED]", "fecha_fin": "2027-01-14", "solo_dias_laborables": true, "no_atiende": false, "id_especialidad": "20000000-0000-0000-0000-000000000001", "hora_inicio": "15:00:00", "hora_fin": "17:00:00", "duracion_minutos": 30, "motivo": "[REDACTED]"}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia \n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especial"}}
_________ test_rf01_admin_specialties_schedules_and_operational_blocks _________
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...
E                ^

The above exception was the direct cause of the following exception:
tests/test_phase4_scheduling.py:127: in test_rf01_admin_specialties_schedules_and_operational_blocks
    avail_before = client.get(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:514: in get
    return super().get(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1053: in get
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:69: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/scheduling_whatsapp/router.py:253: in public_availability
    return compute_available_slots(
app/domains/scheduling_whatsapp/service.py:882: in compute_available_slots
    overrides_map = _load_active_overrides_map(
app/domains/scheduling_whatsapp/service.py:840: in _load_active_overrides_map
    rows = db.execute(stmt).all()
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2362: in execute
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2247: in _execute_internal
    result: Result[Any] = compile_state_cls.orm_execute_statement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/context.py:305: in orm_execute_statement
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at, usuarios_internos.nombre_completo, especialidades.nombre 
E   FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda_excepciones_dia.id_profesional = usuarios_internos.id_usuario LEFT OUTER JOIN especialidades ON agenda_excepciones_dia.id_especialidad = especialidades.id_especialidad 
E   WHERE agenda_excepciones_dia.fecha >= %(fecha_1)s::DATE AND agenda_excepciones_dia.fecha <= %(fecha_2)s::DATE AND usuarios_internos.activo IS true AND usuarios_internos.rol = %(rol_1)s::VARCHAR AND usuarios_internos.numero_matricula IS NOT NULL AND agenda_excepciones_dia.id_profesional = %(id_profesional_1)s::UUID]
E   [parameters: {'fecha_1': datetime.date(2027, 1, 16), 'fecha_2': datetime.date(2027, 1, 16), 'rol_1': 'MEDICO', 'id_profesional_1': UUID('10000000-0000-0000-0000-000000000002')}]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:45:36.084078+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "b29c8d16-1738-4d74-b9d7-b1654c57e9f0", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 89.68, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:36.086286+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:36.172461+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "2a502b5a-0a74-4a46-ad9f-998d0732afe6", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 83.79, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:36.174934+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:36.193159+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "8c07831a-6d93-402a-b524-eaac94fe35b8", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/admin/specialties", "status_code": 403, "latency_ms": 15.99, "client_ip": "testclient"}, "payload": {"nombre": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:36.195887+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/admin/specialties \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:36.221625+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "86883048-a58d-45ec-a264-f1c552fb43e0", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/admin/specialties", "status_code": 201, "latency_ms": 23.24, "client_ip": "testclient"}, "payload": {"nombre": "[REDACTED]", "descripcion": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:36.223339+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/admin/specialties \"HTTP/1.1 201 Created\""}
{"timestamp": "2026-12-18T12:45:36.248770+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "baa194bf-6610-4fd0-9e8a-6d46e57b29df", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/admin/schedules", "status_code": 201, "latency_ms": 23.47, "client_ip": "testclient"}, "payload": {"id_profesional": "10000000-0000-0000-0000-000000000002", "id_especialidad": "9d26092e-7ade-4a58-8d22-5045d24ceac0", "dia_semana": 5, "hora_inicio": "09:00:00", "hora_fin": "11:00:00", "duracion_minutos": 30}}
{"timestamp": "2026-12-18T12:45:36.251368+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/admin/schedules \"HTTP/1.1 201 Created\""}
{"timestamp": "2026-12-18T12:45:36.275327+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "2ce25580-df63-43f5-9029-e00394e144bf", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/admin/schedules", "status_code": 409, "latency_ms": 21.21, "client_ip": "testclient"}, "payload": {"id_profesional": "10000000-0000-0000-0000-000000000002", "id_especialidad": "9d26092e-7ade-4a58-8d22-5045d24ceac0", "dia_semana": 5, "hora_inicio": "10:00:00", "hora_fin": "12:00:00", "duracion_minutos": 30}}
{"timestamp": "2026-12-18T12:45:36.277695+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/admin/schedules \"HTTP/1.1 409 Conflict\""}
{"timestamp": "2026-12-18T12:45:36.293307+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "3a7db448-0def-4a1e-a67c-d0a2f0b8d223", "message": "Unhandled HTTP exception", "http": {"method": "GET", "path": "/api/v1/public/availability", "status_code": 500, "latency_ms": 12.84, "client_ip": "testclient"}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...\n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional,"}}
_______ test_ca01_atomic_concurrent_hold_ttl_expiration_and_rn06_cancel ________
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia 
E                ^

The above exception was the direct cause of the following exception:
tests/test_phase4_scheduling.py:278: in test_ca01_atomic_concurrent_hold_ttl_expiration_and_rn06_cancel
    res1 = f1.result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/concurrent/futures/thread.py:59: in run
    result = self.fn(*self.args, **self.kwargs)
tests/test_phase4_scheduling.py:261: in _attempt_hold
    r = local_client.post(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:593: in post
    return super().post(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1144: in post
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:69: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/scheduling_whatsapp/router.py:293: in public_hold_slot
    return create_public_hold(db, payload)
app/domains/scheduling_whatsapp/service.py:1303: in create_public_hold
    agenda = _find_matching_schedule_and_check_blocks(
app/domains/scheduling_whatsapp/service.py:1219: in _find_matching_schedule_and_check_blocks
    override = db.scalar(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2410: in scalar
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2247: in _execute_internal
    result: Result[Any] = compile_state_cls.orm_execute_statement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/context.py:305: in orm_execute_statement
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia 
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at 
E   FROM agenda_excepciones_dia 
E   WHERE agenda_excepciones_dia.id_profesional = %(id_profesional_1)s::UUID AND agenda_excepciones_dia.fecha = %(fecha_1)s::DATE]
E   [parameters: {'id_profesional_1': UUID('10000000-0000-0000-0000-000000000002'), 'fecha_1': datetime.date(2027, 1, 25)}]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:45:38.346528+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "30b3236a-33bd-4be5-8f7e-cf2607e0b607", "message": "Unhandled HTTP exception", "http": {"method": "POST", "path": "/api/v1/public/appointments/hold", "status_code": 500, "latency_ms": 19.48, "client_ip": "testclient"}, "payload": {"dni": "[REDACTED]", "nombre_completo": "[REDACTED]", "telefono_whatsapp": "[REDACTED]", "id_profesional": "10000000-0000-0000-0000-000000000002", "id_especialidad": "20000000-0000-0000-0000-000000000001", "fecha_hora_inicio": "2027-01-25T10:00:00-03:00", "canal_origen": "WEB"}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia \n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especial"}}
{"timestamp": "2026-12-18T12:45:38.347631+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "5a85d98a-77b7-4ced-abd6-375a4a60680b", "message": "Unhandled HTTP exception", "http": {"method": "POST", "path": "/api/v1/public/appointments/hold", "status_code": 500, "latency_ms": 18.85, "client_ip": "testclient"}, "payload": {"dni": "[REDACTED]", "nombre_completo": "[REDACTED]", "telefono_whatsapp": "[REDACTED]", "id_profesional": "10000000-0000-0000-0000-000000000002", "id_especialidad": "20000000-0000-0000-0000-000000000001", "fecha_hora_inicio": "2027-01-25T10:00:00-03:00", "canal_origen": "WHATSAPP"}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia \n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especial"}}
________ test_rn01_sobreturno_waiting_room_lifecycle_and_h03_cancel_day ________
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia 
E                ^

The above exception was the direct cause of the following exception:
tests/test_phase4_scheduling.py:411: in test_rn01_sobreturno_waiting_room_lifecycle_and_h03_cancel_day
    normal_resp = client.post(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:593: in post
    return super().post(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1144: in post
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:137: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/scheduling_whatsapp/router.py:605: in operational_create_appointment
    return create_internal_appointment(db, payload, actor)
app/domains/scheduling_whatsapp/service.py:1550: in create_internal_appointment
    matched_agenda = _find_matching_schedule_and_check_blocks(
app/domains/scheduling_whatsapp/service.py:1219: in _find_matching_schedule_and_check_blocks
    override = db.scalar(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2410: in scalar
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2247: in _execute_internal
    result: Result[Any] = compile_state_cls.orm_execute_statement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/context.py:305: in orm_execute_statement
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia 
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at 
E   FROM agenda_excepciones_dia 
E   WHERE agenda_excepciones_dia.id_profesional = %(id_profesional_1)s::UUID AND agenda_excepciones_dia.fecha = %(fecha_1)s::DATE]
E   [parameters: {'id_profesional_1': UUID('10000000-0000-0000-0000-000000000003'), 'fecha_1': datetime.date(2027, 2, 2)}]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:45:40.278857+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "0e42d8fd-56c8-4ae4-8a91-4d9ebd89f651", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 88.94, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:40.281032+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:40.366481+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "76c5eb15-04ac-444e-9e07-081ba0e9fbca", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 82.1, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:40.368512+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:40.462186+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "fe509b8e-2974-4b2d-b9c4-bed97ed465ae", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 91.59, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:40.464370+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:40.556003+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "af55b69c-51fd-4b7f-b5bd-5aca19690b48", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 89.39, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:40.558258+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:40.585071+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "c0d06b19-7b00-41a3-81cb-b0fc7dc335e7", "message": "Unhandled HTTP exception", "http": {"method": "POST", "path": "/api/v1/appointments", "status_code": 500, "latency_ms": 24.28, "client_ip": "testclient"}, "payload": {"id_paciente": "[REDACTED]", "id_profesional": "10000000-0000-0000-0000-000000000003", "id_especialidad": "20000000-0000-0000-0000-000000000002", "fecha_hora_inicio": "2027-02-02T10:00:00-03:00", "duracion_minutos": 20, "es_sobreturno": false}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia \n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especial"}}
_____ test_rules_engine_preidentification_booking_consult_and_rn06_cancel ______
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...
E                ^

The above exception was the direct cause of the following exception:
tests/test_phase5_whatsapp.py:204: in test_rules_engine_preidentification_booking_consult_and_rn06_cancel
    r3 = client.post(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:593: in post
    return super().post(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1144: in post
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:69: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/scheduling_whatsapp/router.py:778: in whatsapp_simulator_message
    return process_incoming_whatsapp_message(
app/domains/scheduling_whatsapp/whatsapp_orchestrator.py:705: in process_incoming_whatsapp_message
    reply, opts = _offer_available_slots(db, ctx)
app/domains/scheduling_whatsapp/whatsapp_orchestrator.py:237: in _offer_available_slots
    slots = compute_available_slots(
app/domains/scheduling_whatsapp/service.py:882: in compute_available_slots
    overrides_map = _load_active_overrides_map(
app/domains/scheduling_whatsapp/service.py:840: in _load_active_overrides_map
    rows = db.execute(stmt).all()
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2362: in execute
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2247: in _execute_internal
    result: Result[Any] = compile_state_cls.orm_execute_statement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/context.py:305: in orm_execute_statement
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at, usuarios_internos.nombre_completo, especialidades.nombre 
E   FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda_excepciones_dia.id_profesional = usuarios_internos.id_usuario LEFT OUTER JOIN especialidades ON agenda_excepciones_dia.id_especialidad = especialidades.id_especialidad 
E   WHERE agenda_excepciones_dia.fecha >= %(fecha_1)s::DATE AND agenda_excepciones_dia.fecha <= %(fecha_2)s::DATE AND usuarios_internos.activo IS true AND usuarios_internos.rol = %(rol_1)s::VARCHAR AND usuarios_internos.numero_matricula IS NOT NULL]
E   [parameters: {'fecha_1': datetime.date(2026, 12, 18), 'fecha_2': datetime.date(2027, 1, 1), 'rol_1': 'MEDICO'}]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:45:42.177432+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "291f41dc-ecce-49bd-91ad-d6d4f72dc1e6", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/whatsapp/simulator/message", "status_code": 200, "latency_ms": 22.53, "client_ip": "testclient"}, "payload": {"telefono_whatsapp": "[REDACTED]", "mensaje": "[REDACTED]", "reset_session": true}}
{"timestamp": "2026-12-18T12:45:42.179537+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/whatsapp/simulator/message \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:42.194278+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "c0277e84-0a38-45c1-a9f7-c98bccc110b5", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/whatsapp/simulator/message", "status_code": 200, "latency_ms": 12.22, "client_ip": "testclient"}, "payload": {"telefono_whatsapp": "[REDACTED]", "mensaje": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:42.196579+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/whatsapp/simulator/message \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:42.212599+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "937b372c-6620-420f-ae18-fa11cbef810f", "message": "Unhandled HTTP exception", "http": {"method": "POST", "path": "/api/v1/whatsapp/simulator/message", "status_code": 500, "latency_ms": 13.78, "client_ip": "testclient"}, "payload": {"telefono_whatsapp": "[REDACTED]", "mensaje": "[REDACTED]"}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...\n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional,"}}
_________ test_phase7_rbac_recovery_key_manual_scheduled_and_retention _________
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia
E                ^

The above exception was the direct cause of the following exception:
tests/test_phase7_backups.py:255: in test_phase7_rbac_recovery_key_manual_scheduled_and_retention
    m_resp = client.post(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:593: in post
    return super().post(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1144: in post
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:64: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/security_admin/router.py:385: in admin_run_manual_backup
    return create_encrypted_backup(db, backup_password=payload.backup_password, tipo="MANUAL", actor=actor)
app/domains/security_admin/backups.py:490: in create_encrypted_backup
    payload, counts = _build_snapshot_payload(db, include_s3_binaries=True)
app/domains/security_admin/backups.py:429: in _build_snapshot_payload
    rows = db.execute(select(table)).mappings().all()
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2362: in execute
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2256: in _execute_internal
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at 
E   FROM agenda_excepciones_dia]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:45:48.555699+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "149226a4-40f1-43f2-87b4-b28064a19ef9", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 90.41, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:48.557593+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:48.644275+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "359d7563-aba8-4526-bf60-912cd8c4e4fe", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 84.59, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:48.646404+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:48.731574+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "f8e26bc7-99a8-4ece-bc22-6c8d5237c65b", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 82.84, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:48.733604+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:48.750653+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "9d0e8b17-d5c2-480e-a284-f9850ce37466", "message": "HTTP request completed", "http": {"method": "GET", "path": "/api/v1/admin/backups", "status_code": 403, "latency_ms": 14.64, "client_ip": "testclient"}}
{"timestamp": "2026-12-18T12:45:48.752514+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: GET http://testserver/api/v1/admin/backups \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:48.769361+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "9546e2c6-8adf-4d81-83d8-7397a7d2f2c6", "message": "HTTP request completed", "http": {"method": "GET", "path": "/api/v1/admin/backups/recovery-key/status", "status_code": 403, "latency_ms": 14.71, "client_ip": "testclient"}}
{"timestamp": "2026-12-18T12:45:48.771388+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: GET http://testserver/api/v1/admin/backups/recovery-key/status \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:48.793823+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "073e6b59-b58a-4bc0-ae88-034860239c3e", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/admin/backups/manual", "status_code": 403, "latency_ms": 19.85, "client_ip": "testclient"}, "payload": {"backup_password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:48.796021+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/admin/backups/manual \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:48.814164+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "c7f0a399-7bd5-4a52-85f6-c0762448bd74", "message": "HTTP request completed", "http": {"method": "GET", "path": "/api/v1/admin/backups", "status_code": 403, "latency_ms": 16.1, "client_ip": "testclient"}}
{"timestamp": "2026-12-18T12:45:48.815768+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: GET http://testserver/api/v1/admin/backups \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:48.834110+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "73f0a0f7-826a-4db6-9d1f-d439511d5d40", "message": "HTTP request completed", "http": {"method": "GET", "path": "/api/v1/admin/backups/recovery-key/status", "status_code": 403, "latency_ms": 16.3, "client_ip": "testclient"}}
{"timestamp": "2026-12-18T12:45:48.836253+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: GET http://testserver/api/v1/admin/backups/recovery-key/status \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:48.861371+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "be05aa60-ba7a-4275-abd8-cd798eb6871f", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/admin/backups/manual", "status_code": 403, "latency_ms": 22.37, "client_ip": "testclient"}, "payload": {"backup_password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:48.863986+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/admin/backups/manual \"HTTP/1.1 403 Forbidden\""}
{"timestamp": "2026-12-18T12:45:48.890786+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "506e62a7-4c4e-476c-8ced-0475fa12c1dd", "message": "HTTP request completed", "http": {"method": "GET", "path": "/api/v1/admin/backups/recovery-key/status", "status_code": 200, "latency_ms": 21.22, "client_ip": "testclient"}}
{"timestamp": "2026-12-18T12:45:48.894164+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: GET http://testserver/api/v1/admin/backups/recovery-key/status \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:48.925487+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "f3af1122-9379-485a-b656-1a647bcf6daa", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/admin/backups/recovery-key/initialize", "status_code": 200, "latency_ms": 28.66, "client_ip": "testclient"}, "payload": {"force_rotate": false}}
{"timestamp": "2026-12-18T12:45:48.927858+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/admin/backups/recovery-key/initialize \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:48.946319+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "43d5804d-f349-41e4-a01f-19c4257c19f5", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/admin/backups/recovery-key/initialize", "status_code": 409, "latency_ms": 15.59, "client_ip": "testclient"}, "payload": {"force_rotate": false}}
{"timestamp": "2026-12-18T12:45:48.948259+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/admin/backups/recovery-key/initialize \"HTTP/1.1 409 Conflict\""}
{"timestamp": "2026-12-18T12:45:48.974324+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "71200aa2-1123-4675-a8e7-6eda9715d7d5", "message": "Unhandled HTTP exception", "http": {"method": "POST", "path": "/api/v1/admin/backups/manual", "status_code": 500, "latency_ms": 23.82, "client_ip": "testclient"}, "payload": {"backup_password": "[REDACTED]"}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia\n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especiali"}}
__________ test_phase7_mode2_differential_preview_and_apply_h04_rn03 ___________
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia
E                ^

The above exception was the direct cause of the following exception:
tests/test_phase7_backups.py:362: in test_phase7_mode2_differential_preview_and_apply_h04_rn03
    b_resp = client.post(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:593: in post
    return super().post(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1144: in post
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:64: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/security_admin/router.py:385: in admin_run_manual_backup
    return create_encrypted_backup(db, backup_password=payload.backup_password, tipo="MANUAL", actor=actor)
app/domains/security_admin/backups.py:490: in create_encrypted_backup
    payload, counts = _build_snapshot_payload(db, include_s3_binaries=True)
app/domains/security_admin/backups.py:429: in _build_snapshot_payload
    rows = db.execute(select(table)).mappings().all()
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2362: in execute
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2256: in _execute_internal
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at 
E   FROM agenda_excepciones_dia]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:45:50.737956+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "1361725b-4ddd-41cc-9962-6e97a35a6d94", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 103.0, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:50.739966+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:50.773493+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "e811a501-f707-4473-bc37-0b7f4b1a9c65", "message": "Unhandled HTTP exception", "http": {"method": "POST", "path": "/api/v1/admin/backups/manual", "status_code": 500, "latency_ms": 18.88, "client_ip": "testclient"}, "payload": {"backup_password": "[REDACTED]"}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia\n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especiali"}}
____________ test_phase7_mode1_disaster_recovery_on_new_server_h02 _____________
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia
E                ^

The above exception was the direct cause of the following exception:
tests/test_phase7_backups.py:482: in test_phase7_mode1_disaster_recovery_on_new_server_h02
    b_resp = client.post(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:593: in post
    return super().post(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1144: in post
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:64: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/security_admin/router.py:385: in admin_run_manual_backup
    return create_encrypted_backup(db, backup_password=payload.backup_password, tipo="MANUAL", actor=actor)
app/domains/security_admin/backups.py:490: in create_encrypted_backup
    payload, counts = _build_snapshot_payload(db, include_s3_binaries=True)
app/domains/security_admin/backups.py:429: in _build_snapshot_payload
    rows = db.execute(select(table)).mappings().all()
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2362: in execute
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2256: in _execute_internal
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at 
E   FROM agenda_excepciones_dia]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:45:52.362536+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "e79e810f-7a54-4073-9d25-f648390eab06", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 81.5, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:52.364405+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:52.394551+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "10cc5df2-d84f-4b79-b29b-2db20faf36d9", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/admin/backups/recovery-key/initialize", "status_code": 200, "latency_ms": 24.07, "client_ip": "testclient"}, "payload": {"force_rotate": true}}
{"timestamp": "2026-12-18T12:45:52.396542+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/admin/backups/recovery-key/initialize \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:52.419517+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "2c8431ca-36ef-4448-bcf0-f229e801a633", "message": "Unhandled HTTP exception", "http": {"method": "POST", "path": "/api/v1/admin/backups/manual", "status_code": 500, "latency_ms": 19.98, "client_ip": "testclient"}, "payload": {"backup_password": "[REDACTED]"}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia\n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especiali"}}
__________________ test_phase9_consolidated_acceptance_smoke ___________________
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...
E                ^

The above exception was the direct cause of the following exception:
tests/test_phase9_acceptance.py:285: in test_phase9_consolidated_acceptance_smoke
    avail = client.get(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:514: in get
    return super().get(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1053: in get
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:69: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/scheduling_whatsapp/router.py:253: in public_availability
    return compute_available_slots(
app/domains/scheduling_whatsapp/service.py:882: in compute_available_slots
    overrides_map = _load_active_overrides_map(
app/domains/scheduling_whatsapp/service.py:840: in _load_active_overrides_map
    rows = db.execute(stmt).all()
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2362: in execute
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2247: in _execute_internal
    result: Result[Any] = compile_state_cls.orm_execute_statement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/context.py:305: in orm_execute_statement
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at, usuarios_internos.nombre_completo, especialidades.nombre 
E   FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda_excepciones_dia.id_profesional = usuarios_internos.id_usuario LEFT OUTER JOIN especialidades ON agenda_excepciones_dia.id_especialidad = especialidades.id_especialidad 
E   WHERE agenda_excepciones_dia.fecha >= %(fecha_1)s::DATE AND agenda_excepciones_dia.fecha <= %(fecha_2)s::DATE AND usuarios_internos.activo IS true AND usuarios_internos.rol = %(rol_1)s::VARCHAR AND usuarios_internos.numero_matricula IS NOT NULL AND agenda_excepciones_dia.id_profesional = %(id_profesional_1)s::UUID]
E   [parameters: {'fecha_1': datetime.date(2027, 3, 8), 'fecha_2': datetime.date(2027, 3, 8), 'rol_1': 'MEDICO', 'id_profesional_1': UUID('10000000-0000-0000-0000-000000000002')}]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:45:55.908539+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "589e1a10-4248-4b42-b878-3061c81fc9be", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 84.48, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:55.910536+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:56.004029+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "9980b69b-aeb8-4afb-9ef5-5f0169df4470", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 91.14, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:56.007303+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:56.026640+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "9bb1f9ae-6525-45fe-bd06-0033d23d8a5b", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/admin/users", "status_code": 422, "latency_ms": 16.42, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "nombre_completo": "[REDACTED]", "password": "[REDACTED]", "rol": "MEDICO"}}
{"timestamp": "2026-12-18T12:45:56.028733+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/admin/users \"HTTP/1.1 422 Unprocessable Entity\""}
{"timestamp": "2026-12-18T12:45:56.041139+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "87fdc56f-53d6-4701-8196-70744a2d22ff", "message": "Unhandled HTTP exception", "http": {"method": "GET", "path": "/api/v1/public/availability", "status_code": 500, "latency_ms": 9.87, "client_ip": "testclient"}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...\n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional,"}}
_ test_bug12_bug13_bug20_whatsapp_single_handoff_hold_retention_and_masked_session _
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...
E                ^

The above exception was the direct cause of the following exception:
tests/test_qa_bugfixes.py:219: in test_bug12_bug13_bug20_whatsapp_single_handoff_hold_retention_and_masked_session
    r2 = client.post("/api/v1/whatsapp/simulator/message", json={"telefono_whatsapp": phone_hold, "mensaje": "1"})
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:593: in post
    return super().post(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1144: in post
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:69: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/scheduling_whatsapp/router.py:778: in whatsapp_simulator_message
    return process_incoming_whatsapp_message(
app/domains/scheduling_whatsapp/whatsapp_orchestrator.py:705: in process_incoming_whatsapp_message
    reply, opts = _offer_available_slots(db, ctx)
app/domains/scheduling_whatsapp/whatsapp_orchestrator.py:237: in _offer_available_slots
    slots = compute_available_slots(
app/domains/scheduling_whatsapp/service.py:882: in compute_available_slots
    overrides_map = _load_active_overrides_map(
app/domains/scheduling_whatsapp/service.py:840: in _load_active_overrides_map
    rows = db.execute(stmt).all()
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2362: in execute
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2247: in _execute_internal
    result: Result[Any] = compile_state_cls.orm_execute_statement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/context.py:305: in orm_execute_statement
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at, usuarios_internos.nombre_completo, especialidades.nombre 
E   FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda_excepciones_dia.id_profesional = usuarios_internos.id_usuario LEFT OUTER JOIN especialidades ON agenda_excepciones_dia.id_especialidad = especialidades.id_especialidad 
E   WHERE agenda_excepciones_dia.fecha >= %(fecha_1)s::DATE AND agenda_excepciones_dia.fecha <= %(fecha_2)s::DATE AND usuarios_internos.activo IS true AND usuarios_internos.rol = %(rol_1)s::VARCHAR AND usuarios_internos.numero_matricula IS NOT NULL]
E   [parameters: {'fecha_1': datetime.date(2026, 12, 18), 'fecha_2': datetime.date(2027, 1, 1), 'rol_1': 'MEDICO'}]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:45:58.447497+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "10787138-b449-4e33-9745-564b24ecfe75", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 80.05, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:58.450507+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:58.465703+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "1d425a0d-9e01-4196-8a78-785f59a8f86b", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/whatsapp/simulator/message", "status_code": 200, "latency_ms": 12.72, "client_ip": "testclient"}, "payload": {"telefono_whatsapp": "[REDACTED]", "mensaje": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:45:58.467582+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/whatsapp/simulator/message \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:58.477155+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "cf613478-4248-4acf-af99-4908a63b054f", "message": "HTTP request completed", "http": {"method": "GET", "path": "/api/v1/whatsapp/simulator/session", "status_code": 200, "latency_ms": 7.27, "client_ip": "testclient"}}
{"timestamp": "2026-12-18T12:45:58.479243+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: GET http://testserver/api/v1/whatsapp/simulator/session?telefono_whatsapp=%2B5491177648944 \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:45:58.499695+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "a946e3c4-aa0e-4e83-8c2b-18ff226d2997", "message": "Unhandled HTTP exception", "http": {"method": "POST", "path": "/api/v1/whatsapp/simulator/message", "status_code": 500, "latency_ms": 17.5, "client_ip": "testclient"}, "payload": {"telefono_whatsapp": "[REDACTED]", "mensaje": "[REDACTED]"}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia JOIN usuarios_internos ON agenda...\n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional,"}}
_ test_bug14_bug24_internal_appointment_validation_and_cross_doctor_isolation __
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   psycopg.errors.UndefinedTable: relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia 
E                ^

The above exception was the direct cause of the following exception:
tests/test_qa_bugfixes.py:321: in test_bug14_bug24_internal_appointment_validation_and_cross_doctor_isolation
    off_resp = client.post(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:593: in post
    return super().post(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1144: in post
    return self.request(
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:484: in request
    return super().request(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:825: in request
    return self.send(request, auth=auth, follow_redirects=follow_redirects)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:914: in send
    response = self._send_handling_auth(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:942: in _send_handling_auth
    response = self._send_handling_redirects(
/usr/local/lib/python3.12/site-packages/httpx/_client.py:979: in _send_handling_redirects
    response = self._send_single_request(request)
/usr/local/lib/python3.12/site-packages/httpx/_client.py:1014: in _send_single_request
    response = transport.handle_request(request)
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:377: in handle_request
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/testclient.py:374: in handle_request
    portal.call(self.app, scope, receive, send)
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:347: in call
    return cast(T_Retval, self.start_task_soon(func, *args).result())
/usr/local/lib/python3.12/concurrent/futures/_base.py:456: in result
    return self.__get_result()
/usr/local/lib/python3.12/concurrent/futures/_base.py:401: in __get_result
    raise self._exception
/usr/local/lib/python3.12/site-packages/anyio/from_thread.py:272: in _call_func
    retval = await retval_or_awaitable
/usr/local/lib/python3.12/site-packages/fastapi/applications.py:1054: in __call__
    await super().__call__(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/applications.py:113: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:187: in __call__
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/middleware/errors.py:165: in __call__
    await self.app(scope, receive, _send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/cors.py:85: in __call__
    await self.app(scope, receive, send)
app/core/middleware.py:65: in __call__
    await self.app(scope, receive, send_with_security_headers)
app/core/middleware.py:170: in __call__
    await self.app(scope, downstream_receive, send_with_headers)
app/core/rate_limit.py:211: in __call__
    await self.app(scope, receive, send_with_quota_headers)
app/domains/security_admin/middleware.py:137: in __call__
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/middleware/exceptions.py:62: in __call__
    await wrap_app_handling_exceptions(self.app, conn)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:715: in __call__
    await self.middleware_stack(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:735: in app
    await route.handle(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:288: in handle
    await self.app(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:76: in app
    await wrap_app_handling_exceptions(app, request)(scope, receive, send)
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:53: in wrapped_app
    raise exc
/usr/local/lib/python3.12/site-packages/starlette/_exception_handler.py:42: in wrapped_app
    await app(scope, receive, sender)
/usr/local/lib/python3.12/site-packages/starlette/routing.py:73: in app
    response = await f(request)
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:301: in app
    raw_response = await run_endpoint_function(
/usr/local/lib/python3.12/site-packages/fastapi/routing.py:214: in run_endpoint_function
    return await run_in_threadpool(dependant.call, **values)
/usr/local/lib/python3.12/site-packages/starlette/concurrency.py:39: in run_in_threadpool
    return await anyio.to_thread.run_sync(func, *args)
/usr/local/lib/python3.12/site-packages/anyio/to_thread.py:65: in run_sync
    return await get_async_backend().run_sync_in_worker_thread(
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:2779: in run_sync_in_worker_thread
    return await future
/usr/local/lib/python3.12/site-packages/anyio/_backends/_asyncio.py:1124: in run
    result = context.run(func, *args)
app/domains/scheduling_whatsapp/router.py:605: in operational_create_appointment
    return create_internal_appointment(db, payload, actor)
app/domains/scheduling_whatsapp/service.py:1550: in create_internal_appointment
    matched_agenda = _find_matching_schedule_and_check_blocks(
app/domains/scheduling_whatsapp/service.py:1219: in _find_matching_schedule_and_check_blocks
    override = db.scalar(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2410: in scalar
    return self._execute_internal(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/session.py:2247: in _execute_internal
    result: Result[Any] = compile_state_cls.orm_execute_statement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/orm/context.py:305: in orm_execute_statement
    result = conn.execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1418: in execute
    return meth(
/usr/local/lib/python3.12/site-packages/sqlalchemy/sql/elements.py:515: in _execute_on_connection
    return connection._execute_clauseelement(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1640: in _execute_clauseelement
    ret = self._execute_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1846: in _execute_context
    return self._exec_single_context(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1986: in _exec_single_context
    self._handle_dbapi_exception(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:2355: in _handle_dbapi_exception
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py:1967: in _exec_single_context
    self.dialect.do_execute(
/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py:941: in do_execute
    cursor.execute(statement, parameters)
/usr/local/lib/python3.12/site-packages/psycopg/cursor.py:117: in execute
    raise ex.with_traceback(None)
E   sqlalchemy.exc.ProgrammingError: (psycopg.errors.UndefinedTable) relation "agenda_excepciones_dia" does not exist
E   LINE 2: FROM agenda_excepciones_dia 
E                ^
E   [SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especialidad, agenda_excepciones_dia.fecha, agenda_excepciones_dia.no_atiende, agenda_excepciones_dia.hora_inicio, agenda_excepciones_dia.hora_fin, agenda_excepciones_dia.duracion_minutos, agenda_excepciones_dia.motivo, agenda_excepciones_dia.created_at, agenda_excepciones_dia.updated_at 
E   FROM agenda_excepciones_dia 
E   WHERE agenda_excepciones_dia.id_profesional = %(id_profesional_1)s::UUID AND agenda_excepciones_dia.fecha = %(fecha_1)s::DATE]
E   [parameters: {'id_profesional_1': UUID('10000000-0000-0000-0000-000000000002'), 'fecha_1': datetime.date(2027, 1, 7)}]
E   (Background on this error at: https://sqlalche.me/e/20/f405)
----------------------------- Captured stdout call -----------------------------
{"timestamp": "2026-12-18T12:46:00.388876+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "0bbef8fc-caec-453a-9c7e-1f91f5396102", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 94.91, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:46:00.391326+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:46:00.486197+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "6e31f382-d765-4fde-9625-e53e87ca1031", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 92.33, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:46:00.488062+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:46:00.571882+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "b860963d-ca35-42a8-afe5-f29319f45395", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/auth/login", "status_code": 200, "latency_ms": 81.38, "client_ip": "testclient"}, "payload": {"email": "[REDACTED]", "password": "[REDACTED]"}}
{"timestamp": "2026-12-18T12:46:00.573618+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/auth/login \"HTTP/1.1 200 OK\""}
{"timestamp": "2026-12-18T12:46:00.598204+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.request", "request_id": "7601fee6-88a1-48ff-a07f-f5c5eb426a2a", "message": "HTTP request completed", "http": {"method": "POST", "path": "/api/v1/appointments", "status_code": 400, "latency_ms": 22.14, "client_ip": "testclient"}, "payload": {"id_paciente": "[REDACTED]", "id_profesional": "10000000-0000-0000-0000-000000000002", "id_especialidad": "20000000-0000-0000-0000-000000000001", "fecha_hora_inicio": "2026-12-15T09:46:00.573839-03:00", "duracion_minutos": 30, "es_sobreturno": false}}
{"timestamp": "2026-12-18T12:46:00.600241+00:00", "level": "INFO", "service": "turnosmed-backend", "environment": "development", "logger": "httpx", "event": "app.log", "request_id": "-", "message": "HTTP Request: POST http://testserver/api/v1/appointments \"HTTP/1.1 400 Bad Request\""}
{"timestamp": "2026-12-18T12:46:00.627549+00:00", "level": "ERROR", "service": "turnosmed-backend", "environment": "development", "logger": "turnosmed.http", "event": "http.error", "request_id": "8e39e616-d3ab-4bcb-a81b-1034eee2836b", "message": "Unhandled HTTP exception", "http": {"method": "POST", "path": "/api/v1/appointments", "status_code": 500, "latency_ms": 24.46, "client_ip": "testclient"}, "payload": {"id_paciente": "[REDACTED]", "id_profesional": "10000000-0000-0000-0000-000000000002", "id_especialidad": "20000000-0000-0000-0000-000000000001", "fecha_hora_inicio": "2027-01-07T03:00:00-03:00", "duracion_minutos": 30, "es_sobreturno": false}, "error": {"type": "ProgrammingError", "detail": "(psycopg.errors.UndefinedTable) relation \"agenda_excepciones_dia\" does not exist\nLINE 2: FROM agenda_excepciones_dia \n             ^\n[SQL: SELECT agenda_excepciones_dia.id_excepcion, agenda_excepciones_dia.id_profesional, agenda_excepciones_dia.id_especial"}}
=============================== warnings summary ===============================
../usr/local/lib/python3.12/site-packages/starlette/testclient.py:40
  /usr/local/lib/python3.12/site-packages/starlette/testclient.py:40: DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
    _PortalFactoryType = typing.Callable[[], typing.ContextManager[anyio.abc.BlockingPortal]]

tests/test_admin_metrics_dashboard.py: 4 warnings
tests/test_phase3_security.py: 4 warnings
tests/test_phase6_clinical_hce.py: 3 warnings
tests/test_phase9_acceptance.py: 2 warnings
tests/test_security_audit_hardening.py: 3 warnings
  /usr/local/lib/python3.12/site-packages/botocore/auth.py:424: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
    datetime_now = datetime.datetime.utcnow()

tests/test_qa_bugfixes.py::test_bug23_bug25_bug27_bug29_hce_draft_ownership_audit_public_attachments_and_2fa_rollover
  /app/tests/test_qa_bugfixes.py:524: SAWarning: DELETE statement on table 'historia_clinica_entradas' expected to delete 1 row(s); 0 were matched.  Please set confirm_deleted_rows=False within the mapper configuration to prevent this warning.
    db.commit()

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

---------- coverage: platform linux, python 3.12.16-final-0 ----------
Name                                                       Stmts   Miss  Cover
------------------------------------------------------------------------------
app/__init__.py                                                0      0   100%
app/core/__init__.py                                           0      0   100%
app/core/bootstrap.py                                         26      1    96%
app/core/branding.py                                           2      0   100%
app/core/config.py                                            82      0   100%
app/core/database.py                                          27      3    89%
app/core/logging.py                                           88      5    94%
app/core/middleware.py                                       131      9    93%
app/core/privacy.py                                           16      2    88%
app/core/rate_limit.py                                       121     16    87%
app/core/seed.py                                             142     33    77%
app/core/storage.py                                           82     24    71%
app/core/telemetry.py                                        217     17    92%
app/domains/__init__.py                                        0      0   100%
app/domains/clinical_hce/__init__.py                           0      0   100%
app/domains/clinical_hce/models.py                            77      0   100%
app/domains/clinical_hce/router.py                            74      0   100%
app/domains/clinical_hce/schemas.py                          190      5    97%
app/domains/clinical_hce/service.py                          345     46    87%
app/domains/scheduling_whatsapp/__init__.py                    0      0   100%
app/domains/scheduling_whatsapp/llm_connector.py             102      9    91%
app/domains/scheduling_whatsapp/models.py                     94      0   100%
app/domains/scheduling_whatsapp/router.py                    254     43    83%
app/domains/scheduling_whatsapp/schemas.py                   366     14    96%
app/domains/scheduling_whatsapp/service.py                   683    440    36%
app/domains/scheduling_whatsapp/whatsapp_orchestrator.py     428    203    53%
app/domains/security_admin/__init__.py                         0      0   100%
app/domains/security_admin/backups.py                        472    281    40%
app/domains/security_admin/crypto.py                          91      8    91%
app/domains/security_admin/dependencies.py                   136     15    89%
app/domains/security_admin/middleware.py                      68      9    87%
app/domains/security_admin/models.py                          71      0   100%
app/domains/security_admin/router.py                         125     23    82%
app/domains/security_admin/schemas.py                        214      7    97%
app/domains/security_admin/service.py                        220     50    77%
app/main.py                                                  102      6    94%
------------------------------------------------------------------------------
TOTAL                                                       5046   1269    75%

=========================== short test summary info ============================
FAILED tests/test_interactive_calendar.py::test_interactive_calendar_operational_public_and_ca03_segregation
FAILED tests/test_interactive_calendar.py::test_doctor_general_schedule_and_extended_date_overrides_affect_availability_and_booking
FAILED tests/test_phase4_scheduling.py::test_rf01_admin_specialties_schedules_and_operational_blocks
FAILED tests/test_phase4_scheduling.py::test_ca01_atomic_concurrent_hold_ttl_expiration_and_rn06_cancel
FAILED tests/test_phase4_scheduling.py::test_rn01_sobreturno_waiting_room_lifecycle_and_h03_cancel_day
FAILED tests/test_phase5_whatsapp.py::test_rules_engine_preidentification_booking_consult_and_rn06_cancel
FAILED tests/test_phase7_backups.py::test_phase7_rbac_recovery_key_manual_scheduled_and_retention
FAILED tests/test_phase7_backups.py::test_phase7_mode2_differential_preview_and_apply_h04_rn03
FAILED tests/test_phase7_backups.py::test_phase7_mode1_disaster_recovery_on_new_server_h02
FAILED tests/test_phase9_acceptance.py::test_phase9_consolidated_acceptance_smoke
FAILED tests/test_qa_bugfixes.py::test_bug12_bug13_bug20_whatsapp_single_handoff_hold_retention_and_masked_session
FAILED tests/test_qa_bugfixes.py::test_bug14_bug24_internal_appointment_validation_and_cross_doctor_isolation
================= 12 failed, 61 passed, 18 warnings in 49.47s ==================
