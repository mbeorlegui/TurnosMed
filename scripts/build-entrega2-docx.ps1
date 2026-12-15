param(
    [string]$OutputPath = "docs/Entrega_2_N2_TurnosMed.docx"
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.Drawing

function Esc([string]$s) {
    if ($null -eq $s) { return "" }
    return [System.Security.SecurityElement]::Escape($s)
}

# Image registry for word/media and document.xml.rels
$script:Images = @()
$script:NextRelId = 10
$script:NextDocPrId = 1

function Register-Image([string]$relPath, [double]$maxWidthInches = 6.3) {
    $fullPath = Join-Path (Get-Location) $relPath
    if (-not (Test-Path $fullPath)) {
        throw "Image not found: $fullPath"
    }
    $img = [System.Drawing.Image]::FromFile($fullPath)
    $wPx = $img.Width
    $hPx = $img.Height
    $img.Dispose()

    $maxEmu = [int64]($maxWidthInches * 914400)
    $cx = $maxEmu
    $cy = [int64]([math]::Round($cx * ($hPx / [double]$wPx)))
    # Cap height at 4.6 inches so images fit nicely with captions
    $maxHeightEmu = [int64](4.6 * 914400)
    if ($cy -gt $maxHeightEmu) {
        $cy = $maxHeightEmu
        $cx = [int64]([math]::Round($cy * ($wPx / [double]$hPx)))
    }

    $ext = [System.IO.Path]::GetExtension($fullPath).TrimStart('.').ToLower()
    $rId = "rId$($script:NextRelId)"
    $script:NextRelId++
    $docPrId = $script:NextDocPrId
    $script:NextDocPrId++
    $mediaName = "image$docPrId.$ext"

    $script:Images += [PSCustomObject]@{
        RelId = $rId
        MediaName = $mediaName
        SourcePath = $fullPath
        Ext = $ext
        Cx = $cx
        Cy = $cy
        DocPrId = $docPrId
    }
    return $script:Images[-1]
}

function P-Text([string]$text, [string]$style = "", [bool]$bold = $false, [bool]$italic = $false, [string]$color = "1E293B", [int]$sizeHalfPt = 20, [int]$before = 0, [int]$after = 120, [string]$align = "left", [string]$font = "Segoe UI", [string]$shading = "") {
    $pPr = "<w:pPr>"
    if ($style) { $pPr += "<w:pStyle w:val=`"$style`"/>" }
    if ($align -ne "left") { $pPr += "<w:jc w:val=`"$align`"/>" }
    $pPr += "<w:spacing w:before=`"$before`" w:after=`"$after`" w:line=`"276`" w:lineRule=`"auto`"/>"
    if ($shading) { $pPr += "<w:shd w:val=`"clear`" w:color=`"auto`" w:fill=`"$shading`"/>" }
    $pPr += "</w:pPr>"

    $rPr = "<w:rPr><w:rFonts w:ascii=`"$font`" w:hAnsi=`"$font`" w:cs=`"$font`"/>"
    if ($bold) { $rPr += "<w:b/>" }
    if ($italic) { $rPr += "<w:i/>" }
    $rPr += "<w:color w:val=`"$color`"/><w:sz w:val=`"$sizeHalfPt`"/><w:szCs w:val=`"$sizeHalfPt`"/></w:rPr>"

    return "<w:p>$pPr<w:r>$rPr<w:t xml:space=`"preserve`">$(Esc $text)</w:t></w:r></w:p>"
}

function P-Heading1([string]$text) {
    return "<w:p><w:pPr><w:pStyle w:val=`"Heading1`"/><w:spacing w:before=`"280`" w:after=`"120`"/><w:keepNext/><w:pBdr><w:bottom w:val=`"single`" w:sz=`"12`" w:space=`"4`" w:color=`"0284C7`"/></w:pBdr></w:pPr><w:r><w:rPr><w:rFonts w:ascii=`"Segoe UI`" w:hAnsi=`"Segoe UI`"/><w:b/><w:color w:val=`"0F172A`"/><w:sz w:val=`"30`"/><w:szCs w:val=`"30`"/></w:rPr><w:t>$(Esc $text)</w:t></w:r></w:p>"
}

function P-Heading2([string]$text) {
    return "<w:p><w:pPr><w:pStyle w:val=`"Heading2`"/><w:spacing w:before=`"200`" w:after=`"80`"/><w:keepNext/></w:pPr><w:r><w:rPr><w:rFonts w:ascii=`"Segoe UI`" w:hAnsi=`"Segoe UI`"/><w:b/><w:color w:val=`"0369A1`"/><w:sz w:val=`"24`"/><w:szCs w:val=`"24`"/></w:rPr><w:t>$(Esc $text)</w:t></w:r></w:p>"
}

function P-PageBreak() {
    return "<w:p><w:r><w:br w:type=`"page`"/></w:r></w:p>"
}

function P-CodeBlock([string[]]$lines) {
    $sb = New-Object System.Text.StringBuilder
    for ($i = 0; $i -lt $lines.Length; $i++) {
        $before = if ($i -eq 0) { 80 } else { 0 }
        $after = if ($i -eq $lines.Length - 1) { 120 } else { 20 }
        [void]$sb.Append((P-Text $lines[$i] "" $false $false "E2E8F0" 16 $before $after "left" "Consolas" "0F172A"))
    }
    return $sb.ToString()
}

function P-Image([string]$relPath, [string]$caption, [double]$maxWidthInches = 6.3) {
    $img = Register-Image $relPath $maxWidthInches
    $drawing = @"
<w:p>
  <w:pPr><w:jc w:val="center"/><w:spacing w:before="100" w:after="60"/><w:keepNext/></w:pPr>
  <w:r>
    <w:drawing>
      <wp:inline distT="0" distB="0" distL="0" distR="0" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">
        <wp:extent cx="$($img.Cx)" cy="$($img.Cy)"/>
        <wp:docPr id="$($img.DocPrId)" name="$(Esc $img.MediaName)"/>
        <a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
          <a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
            <pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">
              <pic:nvPicPr>
                <pic:cNvPr id="$($img.DocPrId)" name="$(Esc $img.MediaName)"/>
                <pic:cNvPicPr/>
              </pic:nvPicPr>
              <pic:blipFill>
                <a:blip r:embed="$($img.RelId)" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/>
                <a:stretch><a:fillRect/></a:stretch>
              </pic:blipFill>
              <pic:spPr>
                <a:xfrm><a:off x="0" y="0"/><a:ext cx="$($img.Cx)" cy="$($img.Cy)"/></a:xfrm>
                <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
              </pic:spPr>
            </pic:pic>
          </a:graphicData>
        </a:graphic>
      </wp:inline>
    </w:drawing>
  </w:r>
</w:p>
"@
    $capXml = P-Text $caption "" $false $true "475569" 18 0 160 "center" "Segoe UI"
    return $drawing + $capXml
}

function Build-Table([string[]]$headers, [object[]]$rows, [int[]]$colWidthsDxa) {
    $totalW = ($colWidthsDxa | Measure-Object -Sum).Sum
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append("<w:tbl><w:tblPr><w:tblW w:w=`"$totalW`" w:type=`"dxa`"/><w:tblBorders>")
    [void]$sb.Append("<w:top w:val=`"single`" w:sz=`"6`" w:space=`"0`" w:color=`"CBD5E1`"/>")
    [void]$sb.Append("<w:bottom w:val=`"single`" w:sz=`"6`" w:space=`"0`" w:color=`"CBD5E1`"/>")
    [void]$sb.Append("<w:left w:val=`"single`" w:sz=`"4`" w:space=`"0`" w:color=`"CBD5E1`"/>")
    [void]$sb.Append("<w:right w:val=`"single`" w:sz=`"4`" w:space=`"0`" w:color=`"CBD5E1`"/>")
    [void]$sb.Append("<w:insideH w:val=`"single`" w:sz=`"4`" w:space=`"0`" w:color=`"E2E8F0`"/>")
    [void]$sb.Append("<w:insideV w:val=`"single`" w:sz=`"4`" w:space=`"0`" w:color=`"E2E8F0`"/>")
    [void]$sb.Append("</w:tblBorders><w:tblCellMar><w:top w:w=`"90`" w:type=`"dxa`"/><w:left w:w=`"120`" w:type=`"dxa`"/><w:bottom w:w=`"90`" w:type=`"dxa`"/><w:right w:w=`"120`" w:type=`"dxa`"/></w:tblCellMar></w:tblPr>")
    [void]$sb.Append("<w:tblGrid>")
    foreach ($w in $colWidthsDxa) { [void]$sb.Append("<w:gridCol w:w=`"$w`"/>") }
    [void]$sb.Append("</w:tblGrid>")

    # Header row
    [void]$sb.Append("<w:tr><w:trPr><w:tblHeader/></w:trPr>")
    for ($c = 0; $c -lt $headers.Length; $c++) {
        $cw = $colWidthsDxa[$c]
        [void]$sb.Append("<w:tc><w:tcPr><w:tcW w:w=`"$cw`" w:type=`"dxa`"/><w:shd w:val=`"clear`" w:color=`"auto`" w:fill=`"0F172A`"/></w:tcPr>")
        [void]$sb.Append((P-Text $headers[$c] "" $true $false "F8FAFC" 18 0 0 "left" "Segoe UI"))
        [void]$sb.Append("</w:tc>")
    }
    [void]$sb.Append("</w:tr>")

    # Data rows
    for ($r = 0; $r -lt $rows.Length; $r++) {
        $fill = if ($r % 2 -eq 1) { "F8FAFC" } else { "FFFFFF" }
        [void]$sb.Append("<w:tr>")
        $row = $rows[$r]
        for ($c = 0; $c -lt $row.Length; $c++) {
            $cw = $colWidthsDxa[$c]
            $isFirst = ($c -eq 0)
            [void]$sb.Append("<w:tc><w:tcPr><w:tcW w:w=`"$cw`" w:type=`"dxa`"/><w:shd w:val=`"clear`" w:color=`"auto`" w:fill=`"$fill`"/></w:tcPr>")
            [void]$sb.Append((P-Text ([string]$row[$c]) "" $isFirst $false "1E293B" 18 0 0 "left" "Segoe UI"))
            [void]$sb.Append("</w:tc>")
        }
        [void]$sb.Append("</w:tr>")
    }
    [void]$sb.Append("</w:tbl>")
    [void]$sb.Append((P-Text "" "" $false $false "1E293B" 10 0 80))
    return $sb.ToString()
}

# ==============================================================================
# BUILD DOCUMENT BODY (Total printable width on A4 with 1" margins = 9026 DXA)
# ==============================================================================
$body = New-Object System.Text.StringBuilder

# COVER HEADER & INSTITUTIONAL BANNER
[void]$body.Append((P-Text "UNIVERSIDAD TECNOLOGICA NACIONAL - FRBA - CENTRO DE E-LEARNING" "" $true $false "0369A1" 18 0 40 "center"))
[void]$body.Append((P-Text "CURSO DE INTELIGENCIA ARTIFICIAL PARA PROGRAMADORES" "" $true $false "475569" 18 0 120 "center"))
[void]$body.Append((P-Text "TurnosMed" "" $true $false "0F172A" 48 40 40 "center"))
[void]$body.Append((P-Text "Trabajo de Fin de Ciclo - Entrega 2: Aplicacion Real, Repositorio y Auditoria de Silicio" "" $true $false "0284C7" 24 0 40 "center"))
[void]$body.Append((P-Text "Nivel 2: Desarrollo de Software en Co-Work  |  Diciembre 2026" "" $false $true "64748B" 19 0 120 "center"))

[void]$body.Append((P-Image "docs/evidencias/portada_ingenieria_turnosmed.jpg" "Identidad Co-Work: Revision critica de telemetria en produccion, logs y CI/CD." 6.0))

# PORTADA FORMAL Y FICHA TECNICA
[void]$body.Append((P-Heading1 "Portada Formal y Ficha Tecnica"))
[void]$body.Append((Build-Table @("Campo de Ficha Tecnica", "Especificacion del Equipo") @(
    @("Nombre del Proyecto", "TurnosMed - Sistema de Gestion de Turnos Multicanal, Sala de Espera e Historia Clinica Electronica"),
    @("Integrantes y Roles", "Matias Beorlegui (Arquitectura, Logica Backend y Computo/DevOps) | Nicolas Biancaniello (Frontend, UX/UI y CI/CD) | Guillermo Scatturice (Modelo de Datos y Reglas de Negocio) | Nicolas Perez (Seguridad, Auditoria y Analisis Funcional)"),
    @("Area / Dominio de Aplicacion", "Salud - Gestion Clinica, Turnos Multicanal e Historia Clinica Electronica (Marco Legal Argentino: Ley 25.326 y Ley 26.529)"),
    @("Organizacion Destinataria", "Consultorios Medicos Multiprofesionales y Policonsultorios Privados (PyMEs de Salud en Argentina)"),
    @("Resumen Ejecutivo (Abstract)", "Los consultorios multiprofesionales sufren fragmentacion operativa cuando las reservas ingresan en simultaneo por WhatsApp, web y recepcion sin sincronizacion atomica con la sala de espera ni aislamiento de la Historia Clinica Electronica (HCE). TurnosMed resuelve este problema mediante un Monolito Modular en produccion (React/Vite en Netlify, FastAPI en Render y PostgreSQL 16 + Storage S3 privado en Supabase) dividido en tres dominios con fronteras estrictas: security_admin, scheduling_whatsapp y clinical_hce. Implementa bloqueo temporal atomico de 5 minutos (RN-02) con indice unico parcial anti-colision, Orquestador Hibrido de WhatsApp conmutable en vivo entre Motor de Reglas y LLM (Groq llama-3.3-70b-versatile en nube / Ollama gemma4:e2b en local) blindado por el guardarrail clinico RN-04 y defensa OWASP LLM01, segregacion estricta de funciones (CA-03: ADMIN bloqueado con 403 en datos clinicos), 2FA diario TOTP, evolucion clinica inmutable con Adendas (RN-03), autoguardado por inactividad (CA-04) y backups cifrados .tmbak (AES-256-GCM + HMAC-SHA256). Desarrollado en Co-Work asistido por IA con historial progresivo de commits y CI/CD automatizado, elimina colisiones de agenda, protege datos sensibles de salud y habilita operacion hibrida con IA local a costo cero por token.")
) @(2600, 6426)))

# TABLA OBLIGATORIA DE ACCESO DIRECTO
[void]$body.Append((P-Heading1 "Tabla Obligatoria de Acceso Directo (Verificable en Vivo)"))
[void]$body.Append((Build-Table @("Recurso Obligatorio", "URL / Enlace Directo", "Criterio de Auditoria Docente") @(
    @("Repositorio de Codigo (GitHub)", "https://github.com/mbeorlegui/TurnosMed", "Historial progresivo real por ramas de fase (feature/fase-1 a fase_diez_implementacion), CI/CD en GitHub Actions y cero archivos .zip/.rar."),
    @("Aplicacion en Vivo (Produccion)", "https://turnosmed-utn.netlify.app", "Frontend SPA React 18 / Vite activo en Netlify conectado al backend en produccion (DEMO_MODE=true para auditoria en vivo de 2FA, /reservar y /whatsapp-sim)."),
    @("Consola / Logs / Swagger / Dashboards", "Swagger: https://turnosmed-backend-yenu.onrender.com/docs | Health: https://turnosmed-backend-yenu.onrender.com/api/health | Metrics: https://turnosmed-backend-yenu.onrender.com/api/metrics", "Documentacion OpenAPI 3 interactiva, estado en vivo de PostgreSQL y buckets S3 privados, y metricas tecnicas sanitizadas (HTTP, latencia p95 en ms y telemetria LLM sin PII)."),
    @("Video Demo Demostrativo (Opcional)", "No requerido - Aplicacion 100% activa y accesible en vivo.", "Todos los flujos son auditables directamente desde las URLs publicas anteriores.")
) @(2200, 3400, 3426)))

[void]$body.Append((P-PageBreak))

# SECCION 1: ARQUITECTURA Y UML
[void]$body.Append((P-Heading1 "Seccion 1 - Arquitectura Tecnica Definitiva y Modelo UML"))
[void]$body.Append((P-Text "TurnosMed implementa un Monolito Modular en produccion con separacion estricta en tres dominios (security_admin, scheduling_whatsapp y clinical_hce) desplegado en Netlify, Render y Supabase, garantizando transacciones ACID, segregacion de funciones (CA-03) y aislamiento total de la Historia Clinica frente a modelos de IA externos (RN-04)."))
[void]$body.Append((P-Heading2 "1.1. Diagrama de Arquitectura Completo en Produccion"))
[void]$body.Append((P-Image "docs/evidencias/diagrama_arquitectura_prod.png" "Figura 1.1: Arquitectura tecnica en produccion de TurnosMed (Netlify + Render + Supabase + Groq/Ollama)." 6.3))
[void]$body.Append((P-Heading2 "1.2. Diagrama UML de Secuencia (Concurrencia TTL 5m y Orquestador WA RN-04)"))
[void]$body.Append((P-Image "docs/evidencias/uml_secuencia_turnos_wa.png" "Figura 1.2: UML de Secuencia - Reserva atomica anti-colision (RN-02) y Orquestador Hibrido WhatsApp (RN-04 / OWASP LLM01)." 6.3))

[void]$body.Append((P-PageBreak))

# SECCION 2: STACK TECNOLOGICO JUSTIFICADO
[void]$body.Append((P-Heading1 "Seccion 2 - Stack Tecnologico Justificado"))
[void]$body.Append((Build-Table @("Componente", "Tecnologia Seleccionada", "Justificacion Tecnica (Por que esta y no otra)") @(
    @("Frontend", "React 18 + TypeScript + Vite + Tailwind CSS", "Frente a Next.js o Jinja2/HTMX, una SPA pura ofrece latencia minima entre vistas clinicas, tipado estricto de contratos API y control preciso de temporizadores en vivo (TTL 05:00 en /reservar y reloj de inactividad 28m/30m con autoguardado CA-04 en Visor Medico)."),
    @("Backend", "Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic", "Frente a Node.js/Express o Go, genera automaticamente OpenAPI/Swagger UI (/docs), valida esquemas con Pydantic v2, soporta I/O asincrono hacia LLMs y ofrece ecosistema criptografico maduro (argon2-cffi, PyJWT, pyotp, cryptography AES-256-GCM/HMAC-SHA256, boto3)."),
    @("Base de Datos", "PostgreSQL 16 (Supabase en prod / Docker en local)", "Frente a MongoDB, SQLite o bases vectoriales, garantiza transacciones ACID, CHECK CONSTRAINTS (RN-07), JSONB para sesiones WA y el indice unico parcial anti-colision (RN-02). Las bases vectoriales se descartaron por sobreingenieria: el LLM nunca hace RAG sobre la HCE (RN-04)."),
    @("Object Storage y Boveda", "Supabase Storage S3 (prod) / MinIO (local) via boto3", "Frente a BYTEA en PostgreSQL o disco efimero de Render, desacopla adjuntos (JPG/PNG/PDF <=10MB) en buckets privados con Signed URLs de 5 min (RN-05) y resguarda backups cifrados .tmbak fuera del contenedor."),
    @("Modelo de IA", "Groq API (llama-3.3-70b-versatile) en prod + Ollama (gemma4:e2b / llama3.2) en local", "Contrato OpenAI-compatible unificado que permite conmutar con una sola variable (LLM_PROVIDER=groq|ollama) entre inferencia cloud de baja latencia y SLM local cuantizado Q4_K_M a costo $0.00/token y soberania total de datos."),
    @("Orquestacion", "Orquestador Hibrido Propio (whatsapp_orchestrator.py + llm_connector.py)", "Frente a LangChain o n8n, elimina dependencias infladas, habilita conmutacion en vivo REGLAS vs LLM, impone guardarrail clinico RN-04 pre y post inferencia y ejecuta fallback automatico ante caidas HTTP 503."),
    @("Despliegue / Hosting", "Netlify + Render + Supabase + GitHub Actions CI/CD", "100% viable en capa gratuita con TLS, headers OWASP en CDN, migraciones Alembic en arranque y pipeline CI/CD (ruff, pytest, tsc, vitest, audit-secrets y smoke E2E) antes de publicar.")
) @(1800, 2600, 4626)))

[void]$body.Append((P-PageBreak))

# SECCION 3: EVIDENCIA EMPIRICA DE SILICIO
[void]$body.Append((P-Heading1 "Seccion 3 - Evidencia Empirica de Silicio"))
[void]$body.Append((P-Heading2 "3.1. Capturas del Frontend en Produccion (https://turnosmed-utn.netlify.app)"))
[void]$body.Append((P-Image "docs/evidencias/01_login_principal_prod.png" "Captura 1: Pantalla principal de Login institucional y accesos publicos en produccion (/login)." 5.8))
[void]$body.Append((P-Image "docs/evidencias/02_flujo_central_reserva_prod.png" "Captura 2: Flujo central de reserva publica con bloqueo atomico activo TTL 04:53 (RN-02) y boton Omitir (RN-05)." 5.8))
[void]$body.Append((P-Image "docs/evidencias/03_salida_ia_whatsapp_prod.png" "Captura 3: Simulador WhatsApp en produccion activando Guardarrail RN-04 y derivacion HANDOFF_RECEPCION." 5.8))

[void]$body.Append((P-Heading2 "3.2. Trazas de Terminal y Logs Reales de Produccion (HTTP 200, ms y tokens)"))
[void]$body.Append((P-Text "Ejecucion verificada en vivo el 2026-12-10T00:27:54Z contra Render y Netlify (artefactos completos en docs/silicon-evidence-prod.json y docs/evidencias/prod-llm-silicon-evidence.json):"))
[void]$body.Append((P-CodeBlock @(
    "[200] GET /api/health                                  | server=1097.86ms | db=ok(548ms) s3=ok(547ms)",
    "[200] GET /docs (Swagger UI)                           | server=0.16ms    | title='TurnosMed API'",
    "[200] GET / (Frontend SPA Netlify)                     | client=1155.50ms | has_root=true",
    "[200] POST /api/v1/auth/login (ADMIN)                  | server=3214.37ms | status=AUTHENTICATED",
    "[403] GET /api/v1/patients as ADMIN (CA-03)            | server=576.90ms  | 403 Forbidden auditado",
    "[200] POST /api/v1/whatsapp/simulator/message (Pre-ID) | server=1717.85ms | paciente=Roberto Diaz",
    "[200] POST /api/v1/whatsapp/simulator/message (RN-04)  | server=1515.77ms | guardrail=true, 0 tokens",
    "[200] GET /api/metrics                                 | server=0.72ms    | 394 reqs, p95=1710.15ms",
    "[200] OLLAMA LOCAL (gemma4:e2b Q4_K_M)                 | latency=87556ms  | tokens=715 (432+283), $0.00"
)))

[void]$body.Append((P-PageBreak))

# SECCION 4: EVALUACION UX/UI Y HEURISTICAS DE NIELSEN
[void]$body.Append((P-Heading1 "Seccion 4 - Evaluacion UX/UI y Heuristicas de Nielsen"))
[void]$body.Append((Build-Table @("Heuristica de Nielsen", "Cumple?", "Evidencia Concreta en el Sistema") @(
    @("1. Visibilidad del estado del sistema", "Si", "Contador regresivo visible TTL 04:53 en reserva publica (PublicBookingPage.tsx); badges en vivo Motor/Modo/HANDOFF/RN-04 en WhatsAppSimulatorPage.tsx; reloj de sesion 30m con aviso a los 28m (AppShell.tsx) e indicador BORRADOR_PENDIENTE en HCE."),
    @("2. Coincidencia con el mundo real", "Si", "Vocabulario clinico-administrativo argentino (DNI, Obra Social, Sobreturno, Matricula MN/MP, Adenda, Sala de Espera) y traduccion de errores HTTP mediante extractFriendlyError en frontend/src/lib/api.ts sin filtrar stacktraces."),
    @("3. Control y libertad del usuario", "Si", "Boton explicito Omitir y Confirmar Turno en carga opcional de adjuntos (RN-05); reinicio de conversacion en Simulador WA; confirmacion previa a cierre inmutable (RN-03) y recuperacion voluntaria de borradores tras timeout (CA-04)."),
    @("5. Prevencion de errores", "Si", "Validacion previa en frontend de MIME (JPG/PNG/PDF) y tamano <=10MB; exigencia de matricula para MEDICO (RN-07); ocultamiento de menus ajenos al rol (CA-03) y bloqueo pre-LLM de consultas clinicas evitando gasto de tokens."),
    @("9. Ayuda para reconocer errores", "Si", "En colision 409 Conflict (CA-01) muestra proximos horarios libres para reintentar en un clic; ante caida de Groq (HTTP 503) informa degradacion controlada y continua por Motor de Reglas sin perder la sesion.")
) @(2300, 1000, 5726)))

[void]$body.Append((P-Heading2 "4.2. Prueba con Usuario Real y Ajustes Implementados"))
[void]$body.Append((P-Text "Sobre el protocolo documentado en docs/PRUEBA_USUARIO_REAL.md (4 tareas guiadas: Reserva Web TTL 5m, Simulador WA RN-04, Handoff Recepcion y Visor Medico HCE), la evaluacion en vivo sobre Netlify + Render permitio detectar y resolver tres fricciones concretas: (UX-01, commits 9676f14 y 69975cc) mapeo de etiquetas humanas en el chat de Handoff, ajuste de altura del drawer de adjuntos y divisor visual de reinicio; (UX-02, commit 56e92f3) incorporacion de iconos y badges diferenciados por rol en la tabla de usuarios Admin para auditar matriculas RN-07; y (UX-03, commit 402bc94) correccion del disparador de simulacion del timer 28m/30m para validar CA-04 en auditoria docente."))

# SECCION 5: LOG DE CIBERSEGURIDAD OWASP
[void]$body.Append((P-Heading1 "Seccion 5 - Log de Ciberseguridad OWASP (5 Controles en Codigo)"))
[void]$body.Append((Build-Table @("Riesgo Identificado", "Tipo / Estandar", "Medida Implementada en Codigo") @(
    @("Inyeccion de Prompt y Evasion de Rol Clinico", "OWASP LLM01", "llm_connector.py: sanitizacion (<=600 chars), deteccion pre-LLM de jailbreak (_INJECTION_PATTERNS) y sintomas/medicacion (_CLINICAL_PATTERNS / RN-04), delimitacion <paciente_mensaje>, aislamiento fisico de clinical_hce y filtro post-LLM."),
    @("Exposicion de Secretos y API Keys", "OWASP API3", "Configuracion 100% por variables de entorno (config.py), validacion fail-fast en produccion (>=32 chars sin placeholders), .gitignore bloqueando .env y *.tmbak, y escaner scripts/audit-secrets.py ejecutado en CI."),
    @("Fuga de Privacidad y Datos de Salud", "Ley 25.326 / Ley 26.529 / GDPR", "Anonimizacion de grilla antes de invocar LLMs (privacy.py), redaccion recursiva [REDACTED] en logs JSON (logging.py), buckets S3 privados con Signed URLs 5m (RN-05) y backups .tmbak cifrados con AES-256-GCM + HMAC-SHA256 + Recovery Key."),
    @("Denegacion de Servicio por Cuota (DoS)", "OWASP API4", "RateLimitMiddleware (rate_limit.py) con cuotas diferenciadas por IP (120/min), usuario autenticado (180/min) y auth (20/min), respuestas HTTP 429 con headers X-RateLimit-* y timeout de 15s en llamadas LLM."),
    @("Escalada de Privilegios / Ruptura de Segregacion", "OWASP API1 / API5 (CA-03)", "AdminSegregationMiddleware + RBAC/ABAC: rol ADMIN bloqueado con 403 Forbidden auditado en pacientes, agenda, sala de espera, handoff y HCE; escritura HCE exclusiva de MEDICO con matricula unica (RN-07).")
) @(2200, 1700, 5126)))

[void]$body.Append((P-PageBreak))

# SECCION 6: REGISTRO CRITICO DE CO-WORK
[void]$body.Append((P-Heading1 "Seccion 6 - Registro Critico de Co-Work en el Desarrollo"))
[void]$body.Append((Build-Table @("Herramienta IA", "Para que se utilizo", "Evaluacion Critica (Aporte vs. Fallos Corregidos)") @(
    @("Gemini (Antigravity Agent)", "Entrevista tecnica (/grill-me), arquitectura modular, desarrollo por fases (FastAPI, Alembic, React/TS, cifrado .tmbak, tests pytest/Vitest) y CI/CD.", "Acelero drasticamente la implementacion y cobertura de tests CA-01 a CA-04. Requirio correccion humana en scripts Windows PowerShell, codificacion UTF-8 y calibracion de estados UI (boton timer 28m/30m y etiquetas Handoff)."),
    @("Groq (llama-3.3-70b-versatile)", "Inferencia cloud del Orquestador Hibrido WhatsApp para clasificacion de intencion sobre grilla horaria anonima.", "Excelente compatibilidad OpenAI SDK y baja latencia; evidencio en produccion la necesidad de fallback automatico a Motor de Reglas ante respuestas HTTP 503 o indisponibilidad externa."),
    @("Ollama Local (gemma4:e2b Q4_K_M)", "Auditoria de inferencia 100% local sobre el modelo de datos PostgreSQL de TurnosMed (Seccion 7).", "Demostro viabilidad a costo $0.00/token y privacidad total sin Internet, pero expuso latencia alta en CPU (~3.65 tok/s), consumo de tokens en modo think y omision de filtros de borde SQL que exigieron revision humana."),
    @("GitHub Actions + Ruff + Vitest", "Validacion continua de lint, tipado estricto, migraciones PostgreSQL reales y deteccion de secretos OWASP API3.", "Red de seguridad indispensable del Co-Work para impedir regresiones o exposicion accidental de credenciales en main.")
) @(2000, 2900, 4126)))

[void]$body.Append((P-Heading2 "Reflexion Obligatoria de Co-Work"))
[void]$body.Append((P-Text "La construccion coordinada del Monolito Modular con 12 entidades relacionales, 4 paneles segregados por rol en React/TypeScript, criptografia hibrida .tmbak (AES-256-GCM + HMAC-SHA256 con restauracion diferencial Modo 2) y la bateria completa de pruebas automatizadas de aceptacion (CA-01 a CA-04, RN-01 a RN-08) hubiera demorado facilmente el triple sin la asistencia de IA en Co-Work. Sin embargo, el criterio del programador fue determinante para evitar fallos silenciosos criticos que habrian comprometido produccion: garantizar que la proteccion anti-colision CA-01 recayera en un indice unico parcial real en PostgreSQL (y no en un SELECT previo vulnerable a race conditions), verificar que AdminSegregationMiddleware ejecutara antes de los routers sin evadir rutas prefijadas, corregir el mapeo de campos del simulador WhatsApp y del disparador del timer de inactividad 28m/30m en frontend, y auditar manualmente el SQL generado por el modelo local para detectar filtros de borde faltantes."))

[void]$body.Append((P-PageBreak))

# SECCION 7: PARTE 2 - IA LOCAL (LLMs / SLMs)
[void]$body.Append((P-Heading1 "Seccion 7 - Parte 2: IA Local en tu Proyecto (LLMs / SLMs)"))

[void]$body.Append((P-Heading2 "1. Sustitucion de Componentes"))
[void]$body.Append((P-Text "El componente candidato inmediato para migrar de la nube (Groq API) a un Small Language Model (SLM) local con Ollama (gemma4:e2b, llama3.2:3b o phi3:mini) es el clasificador de intenciones y extractor de slots del Orquestador Hibrido de WhatsApp (backend/app/domains/scheduling_whatsapp/llm_connector.py). Esta llamada cumple una funcion estrictamente acotada: recibir la grilla horaria anonima (<=10 opciones) y el mensaje delimitado <paciente_mensaje> para devolver un JSON compacto (intent, slot_index, specialty_hint, reply). Gracias al contrato OpenAI-compatible ya implementado (LLM_PROVIDER=groq|ollama), sustituir esta inferencia por Ollama local lleva el costo marginal por token a $0.00, eliminando cuotas externas y preservando intactos los guardarrailes deterministicos RN-04 y OWASP LLM01."))

[void]$body.Append((P-Heading2 "2. Aporte al Negocio"))
[void]$body.Append((P-Text "Para una PyME de salud en Argentina (consultorio multiprofesional o clinica privada), operar con IA local transforma la viabilidad comercial y el cumplimiento regulatorio. Bajo la Ley 25.326 de Proteccion de Datos Personales y la Ley 26.529 de Derechos del Paciente, garantizar por arquitectura que ningun mensaje ni metadato operativo salga del servidor on-premise de la institucion elimina riesgos de transferencia internacional de datos. Ademas, reemplaza un gasto variable en dolares por infraestructura fija predecible y brinda resiliencia ante cortes de Internet o caidas de APIs externas: recepcion, sala de espera, HCE y asistencia conversacional interna siguen funcionando sin interrumpir la atencion medica."))

[void]$body.Append((P-Heading2 "3. Transformacion Profesional"))
[void]$body.Append((P-Text "Gestionar inferencia local en hardware propio exige al programador superar el rol de consumidor de APIs REST y dominar restricciones fisicas de computo: dimensionar VRAM/RAM frente al peso del modelo (gemma4:e2b de 4.6B parametros cuantizado en Q4_K_M ocupa 4.27 GB), evaluar el impacto de la cuantizacion (Q4_K_M vs Q8_0 vs FP16) en la fidelidad de salidas JSON, controlar el context length y el KV-cache para evitar OOM, y ajustar parametros especificos del motor local, como comprobamos con gemma4:e2b donde fue necesario desactivar el modo de razonamiento interno (think: false) para evitar que consumiera todo el presupuesto de tokens antes de emitir la respuesta."))

[void]$body.Append((P-Heading2 "4. Limitaciones Concretas"))
[void]$body.Append((P-Text "Nuestra prueba real en silicio local expuso trade-offs claros frente a la nube: en hardware de escritorio sin GPU dedicada de alta gama, gemma4:e2b (Q4_K_M) proceso 715 tokens totales (432 prompt + 283 completion) en 87.55 segundos (3.65 tok/s), una latencia aceptable para tareas asincronicas o consultas internas, pero insuficiente para atender chats concurrentes de WhatsApp en tiempo real sin GPU dedicada (>=8-16 GB VRAM). Asimismo, se constato degradacion en restricciones finas: aunque el SLM genero un JOIN valido entre TURNOS y PACIENTES respetando el aislamiento HCE (RN-04), omitio filtrar por id_profesional = $1 y la cota superior < CURRENT_DATE + INTERVAL '1 day', demostrando que los SLMs locales requieren validacion deterministica estricta y supervision de ingenieria."))

[void]$body.Append((P-Heading2 "Entregable Opcional (Suma Puntos): Evidencia Real de Ollama en Terminal"))
[void]$body.Append((P-Image "docs/evidencias/04_ollama_local_terminal.png" "Captura 4: Ejecucion real de Ollama local (gemma4:e2b Q4_K_M, 715 tokens, 3.65 tok/s, $0.00) consultando el modelo de datos PostgreSQL de TurnosMed." 6.2))

# SECCION 8: MATRIZ DE EVALUACION FINAL
[void]$body.Append((P-Heading1 "Seccion 8 - Matriz de Evaluacion Final (Verificacion de Cumplimiento)"))
[void]$body.Append((Build-Table @("Criterio Evaluado", "Peso", "Minimo para Aprobar", "Estado TurnosMed") @(
    @("App Funcionando y Enlaces Verificables", "30%", "Sitio activo en vivo y repositorio con commits progresivos reales (sin .zip).", "Cumplido - Netlify + Render + Supabase activos + repo GitHub progresivo."),
    @("Arquitectura y Stack Tecnico Justificado", "20%", "Diagramas completos y tabla justificando cada componente frente a alternativas.", "Cumplido - Secciones 1 y 2 con diagramas PNG/Mermaid y tabla comparativa."),
    @("Evaluacion UX/UI (Nielsen + Usuarios)", "20%", "5 heuristicas contrastadas con evidencia y prueba con usuario real.", "Cumplido - Seccion 4 + docs/PRUEBA_USUARIO_REAL.md + ajustes UX-01/02/03."),
    @("Reflexion Critica IA Local (SLMs)", "20%", "4 preguntas respondidas con criterio tecnico solido (+ captura Ollama).", "Cumplido + Bonus - Seccion 7 + captura real Ollama gemma4:e2b."),
    @("Ciberseguridad y Riesgos OWASP", "10%", "Log de minimo 4 riesgos mitigados en codigo.", "Cumplido - Seccion 5 (5 riesgos OWASP/Regulatorios mitigados y en CI).")
) @(2300, 700, 2900, 3126)))

# ==============================================================================
# ASSEMBLE OOXML FILES INTO CLEAN ZIP (.docx) WITH ZERO DIRECTORY ENTRIES
# ==============================================================================
$documentXml = @"
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <w:body>
    $($body.ToString())
    <w:sectPr>
      <w:footerReference w:type="default" r:id="rId2"/>
      <w:pgSz w:w="11906" w:h="16838"/>
      <w:pgMar w:top="1134" w:right="1440" w:bottom="1134" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>
    </w:sectPr>
  </w:body>
</w:document>
"@

$stylesXml = @'
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI" w:cs="Segoe UI"/>
        <w:color w:val="1E293B"/>
        <w:sz w:val="20"/>
        <w:szCs w:val="20"/>
      </w:rPr>
    </w:rPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:styleId="Normal" w:default="1">
    <w:name w:val="Normal"/>
    <w:qFormat/>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/>
    <w:basedOn w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:keepNext/><w:outlineLvl w:val="0"/></w:pPr>
    <w:rPr><w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI"/><w:b/><w:color w:val="0F172A"/><w:sz w:val="30"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/>
    <w:basedOn w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:keepNext/><w:outlineLvl w:val="1"/></w:pPr>
    <w:rPr><w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI"/><w:b/><w:color w:val="0369A1"/><w:sz w:val="24"/></w:rPr>
  </w:style>
</w:styles>
'@

$footerXml = @'
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:p>
    <w:pPr><w:jc w:val="right"/></w:pPr>
    <w:r>
      <w:rPr><w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI"/><w:color w:val="64748B"/><w:sz w:val="16"/></w:rPr>
      <w:t xml:space="preserve">TurnosMed | UTN FRBA - Entrega 2 (Nivel 2: Co-Work) | Pagina </w:t>
    </w:r>
    <w:r>
      <w:rPr><w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI"/><w:color w:val="64748B"/><w:sz w:val="16"/></w:rPr>
      <w:fldChar w:fldCharType="begin"/>
    </w:r>
    <w:r>
      <w:rPr><w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI"/><w:color w:val="64748B"/><w:sz w:val="16"/></w:rPr>
      <w:instrText xml:space="preserve"> PAGE </w:instrText>
    </w:r>
    <w:r>
      <w:rPr><w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI"/><w:color w:val="64748B"/><w:sz w:val="16"/></w:rPr>
      <w:fldChar w:fldCharType="end"/>
    </w:r>
  </w:p>
</w:ftr>
'@

$docRelsBuilder = New-Object System.Text.StringBuilder
[void]$docRelsBuilder.Append('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">')
[void]$docRelsBuilder.Append('<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>')
[void]$docRelsBuilder.Append('<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>')
foreach ($img in $script:Images) {
    [void]$docRelsBuilder.Append("<Relationship Id=`"$($img.RelId)`" Type=`"http://schemas.openxmlformats.org/officeDocument/2006/relationships/image`" Target=`"media/$($img.MediaName)`"/>")
}
[void]$docRelsBuilder.Append('</Relationships>')

$rootRelsXml = @'
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
'@

$contentTypesXml = @'
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Default Extension="jpg" ContentType="image/jpeg"/>
  <Default Extension="jpeg" ContentType="image/jpeg"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
</Types>
'@

$fullOut = Join-Path (Get-Location) $OutputPath
$outDir = Split-Path -Parent $fullOut
if ($outDir -and -not (Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }
if (Test-Path $fullOut) { Remove-Item $fullOut -Force }

function Add-ZipText($archive, [string]$entryName, [string]$content) {
    $entry = $archive.CreateEntry($entryName, [System.IO.Compression.CompressionLevel]::Optimal)
    $stream = $entry.Open()
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($content)
    $stream.Write($bytes, 0, $bytes.Length)
    $stream.Close()
}

function Add-ZipFile($archive, [string]$entryName, [string]$sourcePath) {
    $entry = $archive.CreateEntry($entryName, [System.IO.Compression.CompressionLevel]::Optimal)
    $stream = $entry.Open()
    $bytes = [System.IO.File]::ReadAllBytes($sourcePath)
    $stream.Write($bytes, 0, $bytes.Length)
    $stream.Close()
}

$fs = [System.IO.File]::Open($fullOut, [System.IO.FileMode]::Create)
$zip = New-Object System.IO.Compression.ZipArchive($fs, [System.IO.Compression.ZipArchiveMode]::Create, $false)

Add-ZipText $zip "[Content_Types].xml" $contentTypesXml
Add-ZipText $zip "_rels/.rels" $rootRelsXml
Add-ZipText $zip "word/document.xml" $documentXml
Add-ZipText $zip "word/styles.xml" $stylesXml
Add-ZipText $zip "word/footer1.xml" $footerXml
Add-ZipText $zip "word/_rels/document.xml.rels" $docRelsBuilder.ToString()

foreach ($img in $script:Images) {
    Add-ZipFile $zip "word/media/$($img.MediaName)" $img.SourcePath
}

$zip.Dispose()
$fs.Close()

$sizeKb = [math]::Round((Get-Item $fullOut).Length / 1KB, 1)
Write-Host "Successfully built: $fullOut ($sizeKb KB, $($script:Images.Count) embedded images)"
