param(
    [string]$OutputPath = 'docs/Entrega_2_N2_TurnosMed.docx'
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.Drawing

function Esc([string]$s) {
    if ($null -eq $s) { return '' }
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

function P-Text([string]$text, [string]$style = '', [bool]$bold = $false, [bool]$italic = $false, [string]$color = '1E293B', [int]$sizeHalfPt = 20, [int]$before = 0, [int]$after = 120, [string]$align = 'left', [string]$font = 'Segoe UI', [string]$shading = '') {
    $pPr = '<w:pPr>'
    if ($style) { $pPr += "<w:pStyle w:val=`"$style`"/>" }
    if ($align -ne 'left') { $pPr += "<w:jc w:val=`"$align`"/>" }
    $pPr += "<w:spacing w:before=`"$before`" w:after=`"$after`" w:line=`"276`" w:lineRule=`"auto`"/>"
    if ($shading) { $pPr += "<w:shd w:val=`"clear`" w:color=`"auto`" w:fill=`"$shading`"/>" }
    $pPr += '</w:pPr>'

    $rPr = "<w:rPr><w:rFonts w:ascii=`"$font`" w:hAnsi=`"$font`" w:cs=`"$font`"/>"
    if ($bold) { $rPr += '<w:b/>' }
    if ($italic) { $rPr += '<w:i/>' }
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
    return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
}

function P-CodeBlock([string[]]$lines) {
    $sb = New-Object System.Text.StringBuilder
    for ($i = 0; $i -lt $lines.Length; $i++) {
        $before = if ($i -eq 0) { 80 } else { 0 }
        $after = if ($i -eq $lines.Length - 1) { 120 } else { 20 }
        [void]$sb.Append((P-Text $lines[$i] '' $false $false 'E2E8F0' 16 $before $after 'left' 'Consolas' '0F172A'))
    }
    return $sb.ToString()
}

function P-Image([string]$relPath, [string]$caption = '', [double]$maxWidthInches = 6.3) {
    $img = Register-Image $relPath $maxWidthInches
    $hasCaption = -not [string]::IsNullOrWhiteSpace($caption)
    $afterSpacing = if ($hasCaption) { '60' } else { '100' }
    $keepNextXml = if ($hasCaption) { '<w:keepNext/>' } else { '' }
    $drawing = @"
<w:p>
  <w:pPr><w:jc w:val="center"/><w:spacing w:before="80" w:after="$afterSpacing"/>$keepNextXml</w:pPr>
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
    if ($hasCaption) {
        $capXml = P-Text $caption '' $false $true '475569' 18 0 160 'center' 'Segoe UI'
        return $drawing + $capXml
    }
    return $drawing
}

function Build-Table([string[]]$headers, [object[]]$rows, [int[]]$colWidthsDxa) {
    $totalW = ($colWidthsDxa | Measure-Object -Sum).Sum
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append("<w:tbl><w:tblPr><w:tblW w:w=`"$totalW`" w:type=`"dxa`"/><w:tblBorders>")
    [void]$sb.Append('<w:top w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>')
    [void]$sb.Append('<w:bottom w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>')
    [void]$sb.Append('<w:left w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>')
    [void]$sb.Append('<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>')
    [void]$sb.Append('<w:insideH w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>')
    [void]$sb.Append('<w:insideV w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>')
    [void]$sb.Append('</w:tblBorders><w:tblCellMar><w:top w:w="90" w:type="dxa"/><w:left w:w="120" w:type="dxa"/><w:bottom w:w="90" w:type="dxa"/><w:right w:w="120" w:type="dxa"/></w:tblCellMar></w:tblPr>')
    [void]$sb.Append('<w:tblGrid>')
    foreach ($w in $colWidthsDxa) { [void]$sb.Append("<w:gridCol w:w=`"$w`"/>") }
    [void]$sb.Append('</w:tblGrid>')

    # Header row
    [void]$sb.Append('<w:tr><w:trPr><w:tblHeader/></w:trPr>')
    for ($c = 0; $c -lt $headers.Length; $c++) {
        $cw = $colWidthsDxa[$c]
        [void]$sb.Append("<w:tc><w:tcPr><w:tcW w:w=`"$cw`" w:type=`"dxa`"/><w:shd w:val=`"clear`" w:color=`"auto`" w:fill=`"0F172A`"/></w:tcPr>")
        [void]$sb.Append((P-Text $headers[$c] '' $true $false 'F8FAFC' 18 0 0 'left' 'Segoe UI'))
        [void]$sb.Append('</w:tc>')
    }
    [void]$sb.Append('</w:tr>')

    # Data rows
    for ($r = 0; $r -lt $rows.Length; $r++) {
        $fill = if ($r % 2 -eq 1) { 'F8FAFC' } else { 'FFFFFF' }
        [void]$sb.Append('<w:tr>')
        $row = $rows[$r]
        for ($c = 0; $c -lt $row.Length; $c++) {
            $cw = $colWidthsDxa[$c]
            $isFirst = ($c -eq 0)
            [void]$sb.Append("<w:tc><w:tcPr><w:tcW w:w=`"$cw`" w:type=`"dxa`"/><w:shd w:val=`"clear`" w:color=`"auto`" w:fill=`"$fill`"/></w:tcPr>")
            [void]$sb.Append((P-Text ([string]$row[$c]) '' $isFirst $false '1E293B' 18 0 0 'left' 'Segoe UI'))
            [void]$sb.Append('</w:tc>')
        }
        [void]$sb.Append('</w:tr>')
    }
    [void]$sb.Append('</w:tbl>')
    [void]$sb.Append((P-Text '' '' $false $false '1E293B' 10 0 80))
    return $sb.ToString()
}

# ==============================================================================
# BUILD DOCUMENT BODY (Total printable width on A4 with 1" margins = 9026 DXA)
# Note: All text literals use single quotes ('...') so $0.00 and $1 are preserved
# ==============================================================================
$body = New-Object System.Text.StringBuilder

# COVER HEADER & INSTITUTIONAL BANNER
[void]$body.Append((P-Text 'UNIVERSIDAD TECNOLÓGICA NACIONAL · FRBA · CENTRO DE E-LEARNING' '' $true $false '0369A1' 18 0 40 'center'))
[void]$body.Append((P-Text 'CURSO DE INTELIGENCIA ARTIFICIAL PARA PROGRAMADORES' '' $true $false '475569' 18 0 80 'center'))
[void]$body.Append((P-Image 'docs/brand/png/turnosmed-horizontal-color.png' '' 2.6))
[void]$body.Append((P-Text 'Trabajo de Fin de Ciclo — Entrega 2: Aplicación Real, Repositorio y Auditoría de Silicio' '' $true $false '0284C7' 24 20 40 'center'))
[void]$body.Append((P-Text 'Nivel 2: Desarrollo de Software en Co-Work  |  Diciembre 2026' '' $false $true '64748B' 19 0 100 'center'))

[void]$body.Append((P-Image 'docs/evidencias/portada_ingenieria_turnosmed.jpg' 'Identidad Co-Work: Revisión crítica de telemetría en producción, logs y CI/CD.' 5.8))

# PORTADA FORMAL Y FICHA TÉCNICA
[void]$body.Append((P-Heading1 'Portada Formal y Ficha Técnica'))
[void]$body.Append((Build-Table @('Campo de Ficha Técnica', 'Especificación del Equipo') @(
    @('Nombre del Proyecto', 'TurnosMed — Sistema de Gestión de Turnos Multicanal, Sala de Espera e Historia Clínica Electrónica'),
    @('Integrantes y Roles', 'Matías Beorlegui (Arquitectura, Lógica Backend y Cómputo/DevOps) · Nicolás Biancaniello (Frontend, UX/UI y CI/CD) · Nicolás Eduardo Pérez (Modelo de Datos y Reglas de Negocio) · Guillermo Scatturice (Seguridad, Auditoría y Análisis Funcional)'),
    @('Área / Dominio de Aplicación', 'Salud — Gestión Clínica, Turnos Multicanal e Historia Clínica Electrónica (Marco Legal Argentino: Ley 25.326 y Ley 26.529)'),
    @('Organización Destinataria', 'Consultorios Médicos Multiprofesionales y Policonsultorios Privados (PyMEs de Salud en Argentina)'),
    @('Resumen Ejecutivo (Abstract)', 'Los consultorios multiprofesionales sufren fragmentación operativa cuando las reservas ingresan en simultáneo por WhatsApp, web y recepción sin sincronización atómica con la sala de espera ni aislamiento de la Historia Clínica Electrónica (HCE). TurnosMed resuelve este problema mediante un Monolito Modular en producción (React/Vite en Netlify, FastAPI en Render y PostgreSQL 16 + Storage S3 privado en Supabase) dividido en tres dominios con fronteras estrictas: security_admin, scheduling_whatsapp y clinical_hce. El sistema implementa bloqueo temporal atómico de 5 minutos (RN-02) con índice único parcial anti-colisión, calendario mensual interactivo con autogestión de horarios médicos y excepciones por fecha, un Orquestador Híbrido de WhatsApp conmutable en vivo entre Motor de Reglas y LLM (Groq llama-3.3-70b-versatile en nube / Ollama gemma4:e2b en local) blindado por el guardarraíl clínico RN-04 y defensa OWASP LLM01, segregación estricta de funciones (CA-03: ADMIN bloqueado con 403 en datos clínicos y consola técnica de métricas), 2FA diario TOTP anti-replay, evolución clínica inmutable con Adendas (RN-03), autoguardado por inactividad (CA-04) y backups cifrados .tmbak (AES-256-GCM + HMAC-SHA256). Desarrollado mediante Co-Work asistido por IA con historial progresivo de commits y CI/CD automatizado, elimina colisiones de agenda, protege datos sensibles de salud y habilita operación híbrida con IA local a costo cero por token.')
) @(2600, 6426)))

# TABLA OBLIGATORIA DE ACCESO DIRECTO
[void]$body.Append((P-Heading1 'Tabla Obligatoria de Acceso Directo (Verificable en Vivo)'))
[void]$body.Append((Build-Table @('Recurso Obligatorio', 'URL / Enlace Directo', 'Criterio de Auditoría Docente') @(
    @('Repositorio de Código (GitHub)', 'https://github.com/mbeorlegui/TurnosMed', 'Repositorio público con historial progresivo real (80+ commits en ramas por fase y PRs de QA, seguridad, Core Web Vitals, dashboard técnico, identidad visual y calendario interactivo), CI/CD en GitHub Actions y cero archivos .zip/.rar.'),
    @('Aplicación en Vivo (Producción)', 'https://turnosmed-utn.netlify.app', 'Frontend SPA React 18 / Vite activo en Netlify (optimizado en Core Web Vitals/Lighthouse + identidad visual Custodia) conectado al backend en producción (DEMO_MODE=true para auditoría en vivo de 2FA, /reservar y /whatsapp-sim).'),
    @('Consola / Logs / Swagger / Dashboards', 'Swagger: https://turnosmed-backend-yenu.onrender.com/docs | Health: https://turnosmed-backend-yenu.onrender.com/api/health | Metrics: https://turnosmed-backend-yenu.onrender.com/api/metrics', 'Documentación OpenAPI 3 interactiva, estado en vivo de PostgreSQL y buckets S3 privados, y métricas técnicas sanitizadas (HTTP, latencia p95 en ms y telemetría LLM sin PII). Nota operativa: la instancia gratuita de Render hiberna tras ~15 min sin tráfico (cold start inicial ~30–50 s).'),
    @('Video Demo Demostrativo (Opcional)', 'No requerido — Aplicación 100% activa y accesible públicamente en vivo.', 'Todos los flujos (Login, 2FA, Portal Público TTL 5m con calendario, Simulador WhatsApp RN-04, Agenda con horarios médicos, HCE y Panel Admin de Métricas) son verificables en directo desde las URLs anteriores.')
) @(2200, 3400, 3426)))

[void]$body.Append((P-PageBreak))

# SECCIÓN 1: ARQUITECTURA Y UML
[void]$body.Append((P-Heading1 'Sección 1 · Arquitectura Técnica Definitiva y Modelo UML'))
[void]$body.Append((P-Text 'TurnosMed implementa un Monolito Modular en producción con 13 entidades relacionales (incluyendo AGENDA_EXCEPCIONES_DIA para autogestión de horarios médicos por fecha) y separación estricta en tres dominios (security_admin, scheduling_whatsapp y clinical_hce) desplegado en Netlify, Render y Supabase, garantizando transacciones ACID, segregación de funciones (CA-03), consola técnica de métricas para ADMIN y aislamiento total de la Historia Clínica frente a modelos de IA externos (RN-04).'))
[void]$body.Append((P-Heading2 '1.1. Diagrama de Arquitectura Completo en Producción'))
[void]$body.Append((P-Image 'docs/evidencias/diagrama_arquitectura_prod.png' 'Figura 1.1: Arquitectura técnica en producción de TurnosMed (Netlify + Render + Supabase + Groq/Ollama).' 6.3))
[void]$body.Append((P-Heading2 '1.2. Diagrama UML de Secuencia (Concurrencia TTL 5m y Orquestador WA RN-04)'))
[void]$body.Append((P-Image 'docs/evidencias/uml_secuencia_turnos_wa.png' 'Figura 1.2: UML de Secuencia — Reserva atómica anti-colisión (RN-02) y Orquestador Híbrido WhatsApp (RN-04 / OWASP LLM01).' 6.3))

[void]$body.Append((P-PageBreak))

# SECCIÓN 2: STACK TECNOLÓGICO JUSTIFICADO
[void]$body.Append((P-Heading1 'Sección 2 · Stack Tecnológico Justificado'))
[void]$body.Append((Build-Table @('Componente', 'Tecnología Seleccionada', 'Justificación Técnica (¿Por qué esta y no otra?)') @(
    @('Frontend', 'React 18 + TypeScript + Vite + Tailwind CSS', 'Frente a Next.js o Jinja2/HTMX, una SPA pura ofrece latencia mínima entre vistas clínicas, tipado estricto de contratos API y control preciso de temporizadores en vivo (TTL 05:00 en /reservar, calendario mensual interactivo y reloj de inactividad 28m/30m con autoguardado CA-04 en Visor Médico).'),
    @('Backend', 'Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic', 'Frente a Node.js/Express o Go, genera automáticamente OpenAPI/Swagger UI (/docs), valida esquemas con Pydantic v2, soporta I/O asíncrono hacia LLMs y ofrece ecosistema criptográfico maduro (argon2-cffi, PyJWT, pyotp, cryptography AES-256-GCM/HMAC-SHA256, boto3).'),
    @('Base de Datos', 'PostgreSQL 16 (Supabase en prod / Docker en local)', 'Frente a MongoDB, SQLite o bases vectoriales, garantiza transacciones ACID, CHECK CONSTRAINTS (RN-07), JSONB para sesiones WA y el índice único parcial anti-colisión (RN-02). Las bases vectoriales se descartaron por sobreingeniería: el LLM nunca hace RAG sobre la HCE (RN-04).'),
    @('Object Storage y Bóveda', 'Supabase Storage S3 (prod) / MinIO (local) vía boto3', 'Frente a BYTEA en PostgreSQL o disco efímero de Render, desacopla adjuntos (JPG/PNG/PDF ≤ 10 MB) en buckets privados con Signed URLs de 5 min (RN-05) y resguarda backups cifrados .tmbak fuera del contenedor.'),
    @('Modelo de IA', 'Groq API (llama-3.3-70b-versatile) en prod + Ollama (gemma4:e2b / llama3.2) en local', 'Contrato OpenAI-compatible unificado que permite conmutar con una sola variable (LLM_PROVIDER=groq|ollama) entre inferencia cloud de baja latencia y SLM local cuantizado Q4_K_M a costo $0.00/token y soberanía total de datos.'),
    @('Orquestación', 'Orquestador Híbrido Propio (whatsapp_orchestrator.py + llm_connector.py)', 'Frente a LangChain o n8n, elimina dependencias infladas, habilita conmutación en vivo REGLAS vs. LLM, impone guardarraíl clínico RN-04 pre y post inferencia y ejecuta fallback automático ante caídas HTTP 503.'),
    @('Despliegue / Hosting', 'Netlify + Render + Supabase + GitHub Actions CI/CD', '100% viable en capa gratuita con TLS, headers OWASP en CDN, migraciones Alembic en arranque y pipeline CI/CD (ruff, 68 tests pytest, tsc, 35 tests vitest, audit-secrets y smoke E2E Docker) antes de publicar.')
) @(1800, 2600, 4626)))

[void]$body.Append((P-PageBreak))

# SECCIÓN 3: EVIDENCIA EMPÍRICA DE SILICIO
[void]$body.Append((P-Heading1 'Sección 3 · Evidencia Empírica de Silicio'))
[void]$body.Append((P-Heading2 '3.1. Capturas del Frontend en Producción (https://turnosmed-utn.netlify.app)'))
[void]$body.Append((P-Image 'docs/evidencias/01_login_principal_prod.png' 'Captura 1: Pantalla principal de Login institucional y accesos públicos en producción (/login).' 5.8))
[void]$body.Append((P-Image 'docs/evidencias/02_flujo_central_reserva_prod.png' 'Captura 2: Flujo central de reserva pública con bloqueo atómico activo TTL 04:53 (RN-02) y botón Omitir (RN-05).' 5.8))
[void]$body.Append((P-Image 'docs/evidencias/03_salida_ia_whatsapp_prod.png' 'Captura 3: Simulador WhatsApp en producción activando Guardarraíl RN-04 y derivación HANDOFF_RECEPCION.' 5.8))

[void]$body.Append((P-Heading2 '3.2. Trazas de Terminal y Logs Reales de Producción (HTTP 200, ms y tokens)'))
[void]$body.Append((P-Text 'Ejecución verificada en vivo el 2026-12-10T00:27:54Z contra Render y Netlify (artefactos completos en docs/silicon-evidence-prod.json y docs/evidencias/prod-llm-silicon-evidence.json):'))
[void]$body.Append((P-CodeBlock @(
    '[200] GET /api/health                                  | server=1097.86ms | db=ok(548ms) s3=ok(547ms)',
    '[200] GET /docs (Swagger UI)                           | server=0.16ms    | title=''TurnosMed API''',
    '[200] GET / (Frontend SPA Netlify)                     | client=1155.50ms | has_root=true',
    '[200] POST /api/v1/auth/login (ADMIN)                  | server=3214.37ms | status=AUTHENTICATED',
    '[403] GET /api/v1/patients as ADMIN (CA-03)            | server=576.90ms  | 403 Forbidden auditado',
    '[200] POST /api/v1/whatsapp/simulator/message (Pre-ID) | server=1717.85ms | paciente=Roberto Díaz',
    '[200] POST /api/v1/whatsapp/simulator/message (RN-04)  | server=1515.77ms | guardrail=true, 0 tokens',
    '[200] GET /api/metrics                                 | server=0.72ms    | 394 reqs, p95=1710.15ms',
    '[200] OLLAMA LOCAL (gemma4:e2b Q4_K_M)                 | latency=87556ms  | tokens=715 (432+283), $0.00'
)))

[void]$body.Append((P-PageBreak))

# SECCIÓN 4: EVALUACIÓN UX/UI Y HEURÍSTICAS DE NIELSEN
[void]$body.Append((P-Heading1 'Sección 4 · Evaluación UX/UI y Heurísticas de Nielsen'))
[void]$body.Append((Build-Table @('Heurística de Nielsen', '¿Cumple?', 'Evidencia Concreta en el Sistema') @(
    @('1. Visibilidad del estado del sistema', 'Sí', 'Contador regresivo visible TTL 04:53 y calendario mensual coloreado en reserva pública (PublicBookingPage.tsx); mini-calendario interactivo en sidebar/popover con indicadores por día y grilla cronológica unificada (ReceptionAgendaView.tsx); badges en vivo Motor/Modo/HANDOFF/RN-04 en WhatsAppSimulatorPage.tsx; reloj de sesión 30m con aviso a los 28m (AppShell.tsx) y dashboard técnico en vivo Métricas y Servidor para ADMIN.'),
    @('2. Coincidencia con el mundo real', 'Sí', 'Vocabulario clínico-administrativo argentino (DNI, Obra Social / Prepaga, Sobreturno, Matrícula MN/MP, Adenda, Sala de Espera), identidad visual institucional (TurnosMedLogo) y traducción de errores HTTP mediante extractFriendlyError en frontend/src/lib/api.ts sin filtrar jamás stacktraces.'),
    @('3. Control y libertad del usuario', 'Sí', 'Botón explícito Omitir y Confirmar Turno en carga opcional de adjuntos (RN-05); reinicio de conversación en Simulador WA; autogestión de horarios generales y excepciones por fecha extendibles desde Mi Horario (DoctorSchedulePanel.tsx); confirmación previa a cierre inmutable (RN-03) y recuperación voluntaria de borradores tras timeout (CA-04).'),
    @('5. Prevención de errores', 'Sí', 'Validación previa en frontend de MIME (JPG/PNG/PDF) y tamaño ≤ 10 MB; exigencia de matrícula para MEDICO (RN-07), contador de 1000 caracteres en Handoff y validación de fechas en HCE/Reservas; ocultamiento de menús ajenos al rol (CA-03) y bloqueo pre-LLM de consultas clínicas evitando gasto innecesario de tokens.'),
    @('9. Ayuda para reconocer errores', 'Sí', 'En colisión 409 Conflict (CA-01) muestra próximos horarios libres para reintentar en un clic; ante caída de Groq (HTTP 503) informa degradación controlada y continúa por Motor de Reglas sin perder la sesión.')
) @(2300, 1000, 5726)))

[void]$body.Append((P-Heading2 '4.2. Prueba con Usuario Real y Ajustes Implementados (UX-01 a UX-05)'))
[void]$body.Append((P-Text 'Sobre el protocolo documentado en docs/PRUEBA_USUARIO_REAL.md (4 tareas guiadas: Reserva Web TTL 5m, Simulador WA RN-04, Handoff Recepción y Visor Médico HCE), las sesiones de validación sobre Netlify + Render permitieron detectar y resolver cinco bloques concretos de mejoras: (UX-01, commits 9676f14 y 69975cc) mapeo de etiquetas humanas en el chat de Handoff, altura del drawer de adjuntos y divisor visual de reinicio; (UX-02, commit 56e92f3) íconos y badges diferenciados por rol en la tabla Admin para auditar matrículas RN-07; (UX-03, commit 402bc94) corrección del disparador de simulación del timer 28m/30m para validar CA-04; (UX-04, PRs #15, #16, #21, #23 y #24) resolución de 29 hallazgos QA/responsive/seguridad, optimización Core Web Vitals/Lighthouse, manifiestos agénticos llms.txt/ard.json e identidad visual Custodia; y (UX-05, PR #22) calendario mensual interactivo coloreado, grilla unificada libres/ocupados con + Asignar, selección rápida por médico en Recepción y panel Mi Horario para configuración general y excepciones por fecha extendibles.'))

# SECCIÓN 5: LOG DE CIBERSEGURIDAD OWASP
[void]$body.Append((P-Heading1 'Sección 5 · Log de Ciberseguridad OWASP (5 Controles en Código)'))
[void]$body.Append((Build-Table @('Riesgo Identificado', 'Tipo / Estándar', 'Medida Implementada en Código') @(
    @('Inyección de Prompt y Evasión de Rol Clínico', 'OWASP LLM01', 'llm_connector.py: sanitización (≤ 600 chars), detección pre-LLM de jailbreak (_INJECTION_PATTERNS) y síntomas/medicación (_CLINICAL_PATTERNS / RN-04), delimitación <paciente_mensaje>, aislamiento físico de clinical_hce y filtro post-LLM.'),
    @('Exposición de Secretos y API Keys', 'OWASP API3', 'Configuración 100% por variables de entorno (config.py), validación fail-fast en producción (≥ 32 chars sin placeholders), .gitignore bloqueando .env y *.tmbak, contenedor backend no-root (appuser), headers HTTP endurecidos (netlify.toml + middleware.py) y escáner scripts/audit-secrets.py ejecutado en CI.'),
    @('Fuga de Privacidad y Datos de Salud', 'Ley 25.326 / Ley 26.529 / GDPR', 'Anonimización de grilla y calendario público antes de invocar LLMs o exponer disponibilidad (privacy.py, /api/v1/public/availability/calendar con 0 PII), redacción recursiva [REDACTED] en logs JSON (logging.py), enmascarado de DNI y compuerta DEMO_MODE en simulador WA, buckets S3 privados con Signed URLs 5m (RN-05) y backups .tmbak cifrados con AES-256-GCM + HMAC-SHA256 + Recovery Key.'),
    @('Denegación de Servicio por Cuota (DoS)', 'OWASP API4', 'RateLimitMiddleware (rate_limit.py) con cuotas diferenciadas por IP (120/min), usuario autenticado (180/min) y auth (20/min), poda acotada max_keys contra memory exhaustion, control trust_proxy_headers, lectura de cargas en chunks de 64 KB con rechazo 413 (≤ 10 MB adjuntos / ≤ 100 MB backups) y timeout de 15s en llamadas LLM.'),
    @('Escalada de Privilegios / Ruptura de Segregación', 'OWASP API1 / API5 (CA-03)', 'AdminSegregationMiddleware con verificación en base de datos + RBAC/ABAC: rol ADMIN bloqueado con 403 Forbidden auditado en pacientes, agenda, calendario, sala de espera, handoff y HCE; revocación inmediata de JWT (iat_ts) en logout/cambio de clave, TOTP anti-replay, aislamiento cruzado entre médicos en borradores HCE, bloqueos y horarios propios (RN-07), y escritura HCE exclusiva de MEDICO.')
) @(2200, 1700, 5126)))

[void]$body.Append((P-PageBreak))

# SECCIÓN 6: REGISTRO CRÍTICO DE CO-WORK
[void]$body.Append((P-Heading1 'Sección 6 · Registro Crítico de Co-Work en el Desarrollo'))
[void]$body.Append((Build-Table @('Herramienta IA', '¿Para qué se utilizó?', 'Evaluación Crítica (Aporte vs. Fallos Corregidos)') @(
    @('Gemini (Antigravity Agent)', 'Entrevista técnica (/grill-me), arquitectura modular, desarrollo por fases (FastAPI, Alembic, React/TS, cifrado .tmbak, calendario interactivo, tests pytest/Vitest) y CI/CD.', 'Aceleró drásticamente la implementación, cobertura de tests CA-01 a CA-04, resolución de 29 bugfixes QA/seguridad y hardening OWASP. Requirió corrección humana en scripts Windows PowerShell, codificación UTF-8, calibración de estados UI (timer 28m/30m, etiquetas Handoff) y manejo de zona horaria Argentina bajo runners UTC.'),
    @('Groq (llama-3.3-70b-versatile)', 'Inferencia cloud del Orquestador Híbrido WhatsApp para clasificación de intención sobre grilla horaria anónima.', 'Excelente compatibilidad OpenAI SDK y baja latencia; evidenció en producción la necesidad de fallback automático a Motor de Reglas ante respuestas HTTP 503 o indisponibilidad externa.'),
    @('Ollama Local (gemma4:e2b Q4_K_M)', 'Auditoría de inferencia 100% local sobre el modelo de datos PostgreSQL de TurnosMed (Sección 7).', 'Demostró viabilidad a costo $0.00/token y privacidad total sin Internet, pero expuso latencia alta en CPU (~3.65 tok/s), consumo de tokens en modo think y omisión de filtros de borde SQL que exigieron revisión humana.'),
    @('GitHub Actions + Ruff + Vitest', 'Validación continua de lint, tipado estricto, migraciones PostgreSQL reales (68 tests Pytest + 35 tests Vitest), Smoke E2E Docker y detección de secretos OWASP API3.', 'Red de seguridad indispensable del Co-Work: detectó un error real de poda max_keys en el rate limiter, una diferencia de zona horaria UTC vs. Argentina en frontend e impidió regresiones o exposición accidental de credenciales en main.')
) @(2000, 2900, 4126)))

[void]$body.Append((P-Heading2 'Reflexión Obligatoria de Co-Work'))
[void]$body.Append((P-Text 'La construcción coordinada del Monolito Modular con 13 entidades relacionales (incluyendo AGENDA_EXCEPCIONES_DIA), 4 paneles segregados por rol en React/TypeScript con calendario mensual interactivo y dashboard técnico, criptografía híbrida .tmbak (AES-256-GCM + HMAC-SHA256 con restauración diferencial Modo 2) y la batería completa de pruebas automatizadas (68 Pytest + 35 Vitest cubriendo CA-01 a CA-04, RN-01 a RN-08 y 29 bugfixes QA/Seguridad) hubiera demorado fácilmente el triple sin la asistencia de IA en Co-Work. Sin embargo, el criterio del programador fue determinante para evitar fallos silenciosos críticos que habrían comprometido producción: garantizar que la protección anti-colisión CA-01 recayera en un índice único parcial real en PostgreSQL (y no en un SELECT previo vulnerable a race conditions), verificar que AdminSegregationMiddleware validara el rol en base de datos antes de los routers sin evadir rutas prefijadas, detectar y corregir la poda max_keys del rate limiter y el formateo de zona horaria Argentina bajo runners UTC, y auditar manualmente el SQL generado por el modelo local para detectar filtros de borde faltantes.'))

[void]$body.Append((P-PageBreak))

# SECCIÓN 7: PARTE 2 - IA LOCAL (LLMs / SLMs)
[void]$body.Append((P-Heading1 'Sección 7 · Parte 2: IA Local en tu Proyecto (LLMs / SLMs)'))

[void]$body.Append((P-Heading2 '1. Sustitución de Componentes'))
[void]$body.Append((P-Text 'El componente candidato inmediato para migrar de la nube (Groq API) a un Small Language Model (SLM) local con Ollama (gemma4:e2b, llama3.2:3b o phi3:mini) es el clasificador de intenciones y extractor de slots del Orquestador Híbrido de WhatsApp (backend/app/domains/scheduling_whatsapp/llm_connector.py). Esta llamada cumple una función estrictamente acotada: recibir la grilla horaria anónima (≤ 10 opciones) y el mensaje delimitado <paciente_mensaje> para devolver un JSON compacto (intent, slot_index, specialty_hint, reply). Gracias al contrato OpenAI-compatible ya implementado (LLM_PROVIDER=groq|ollama), sustituir esta inferencia por Ollama local lleva el costo marginal por token a $0.00, eliminando cuotas externas y preservando intactos los guardarraíles determinísticos RN-04 y OWASP LLM01.'))

[void]$body.Append((P-Heading2 '2. Aporte al Negocio'))
[void]$body.Append((P-Text 'Para una PyME de salud en Argentina (consultorio multiprofesional o clínica privada), operar con IA local transforma la viabilidad comercial y el cumplimiento regulatorio. Bajo la Ley 25.326 de Protección de Datos Personales y la Ley 26.529 de Derechos del Paciente, garantizar por arquitectura que ningún mensaje ni metadato operativo salga del servidor on-premise de la institución elimina riesgos de transferencia internacional de datos. Además, reemplaza un gasto variable en dólares por infraestructura fija predecible y brinda resiliencia ante cortes de Internet o caídas de APIs externas: recepción, sala de espera, HCE y asistencia conversacional interna siguen funcionando sin interrumpir la atención médica.'))

[void]$body.Append((P-Heading2 '3. Transformación Profesional'))
[void]$body.Append((P-Text 'Gestionar inferencia local en hardware propio exige al programador superar el rol de consumidor de APIs REST y dominar restricciones físicas de cómputo: dimensionar VRAM/RAM frente al peso del modelo (gemma4:e2b de 4.6B parámetros cuantizado en Q4_K_M ocupa 4.27 GB), evaluar el impacto de la cuantización (Q4_K_M vs. Q8_0 vs. FP16) en la fidelidad de salidas JSON, controlar el context length y el KV-cache para evitar OOM, y ajustar parámetros específicos del motor local, como comprobamos con gemma4:e2b donde fue necesario desactivar el modo de razonamiento interno (think: false) para evitar que consumiera todo el presupuesto de tokens antes de emitir la respuesta.'))

[void]$body.Append((P-Heading2 '4. Limitaciones Concretas'))
[void]$body.Append((P-Text 'Nuestra prueba real en silicio local expuso trade-offs claros frente a la nube: en hardware de escritorio sin GPU dedicada de alta gama, gemma4:e2b (Q4_K_M) procesó 715 tokens totales (432 prompt + 283 completion) en 87.55 segundos (3.65 tok/s), una latencia aceptable para tareas asincrónicas o consultas internas, pero insuficiente para atender chats concurrentes de WhatsApp en tiempo real sin GPU dedicada (≥ 8–16 GB VRAM). Asimismo, se constató degradación en restricciones finas: aunque el SLM generó un JOIN válido entre TURNOS y PACIENTES respetando el aislamiento HCE (RN-04), omitió filtrar por id_profesional = $1 y la cota superior < CURRENT_DATE + INTERVAL ''1 day'', demostrando que los SLMs locales requieren validación determinística estricta y supervisión de ingeniería.'))

[void]$body.Append((P-Heading2 'Entregable Opcional (Suma Puntos): Evidencia Real de Ollama en Terminal'))
[void]$body.Append((P-Image 'docs/evidencias/04_ollama_local_terminal.png' 'Captura 4: Ejecución real de Ollama local (gemma4:e2b Q4_K_M, 715 tokens, 3.65 tok/s, $0.00) consultando el modelo de datos PostgreSQL de TurnosMed.' 6.2))

# SECCIÓN 8: MATRIZ DE EVALUACIÓN FINAL
[void]$body.Append((P-Heading1 'Sección 8 · Matriz de Evaluación Final (Verificación de Cumplimiento)'))
[void]$body.Append((Build-Table @('Criterio Evaluado', 'Peso', 'Mínimo para Aprobar', 'Estado TurnosMed') @(
    @('App Funcionando y Enlaces Verificables', '30%', 'Sitio activo en vivo y repositorio con commits progresivos reales (sin .zip).', 'Cumplido — Netlify + Render + Supabase activos + repo GitHub progresivo (80+ commits).'),
    @('Arquitectura y Stack Técnico Justificado', '20%', 'Diagramas completos y tabla justificando cada componente frente a alternativas.', 'Cumplido — Secciones 1 y 2 con diagramas PNG/Mermaid y tabla comparativa.'),
    @('Evaluación UX/UI (Nielsen + Usuarios)', '20%', '≥ 5 heurísticas contrastadas con evidencia y prueba con usuario real.', 'Cumplido — Sección 4 + docs/PRUEBA_USUARIO_REAL.md + ajustes UX-01 a UX-05.'),
    @('Reflexión Crítica IA Local (SLMs)', '20%', '4 preguntas respondidas con criterio técnico sólido (+ captura Ollama).', 'Cumplido + Bonus — Sección 7 + captura real Ollama gemma4:e2b.'),
    @('Ciberseguridad y Riesgos OWASP', '10%', 'Log de mínimo 4 riesgos mitigados en código.', 'Cumplido — Sección 5 (5 riesgos OWASP/Regulatorios mitigados y en CI).')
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
      <w:t xml:space="preserve">TurnosMed · UTN FRBA — Entrega 2 (Nivel 2: Co-Work) · Página </w:t>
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

Add-ZipText $zip '[Content_Types].xml' $contentTypesXml
Add-ZipText $zip '_rels/.rels' $rootRelsXml
Add-ZipText $zip 'word/document.xml' $documentXml
Add-ZipText $zip 'word/styles.xml' $stylesXml
Add-ZipText $zip 'word/footer1.xml' $footerXml
Add-ZipText $zip 'word/_rels/document.xml.rels' $docRelsBuilder.ToString()

foreach ($img in $script:Images) {
    Add-ZipFile $zip "word/media/$($img.MediaName)" $img.SourcePath
}

$zip.Dispose()
$fs.Close()

$sizeKb = [math]::Round((Get-Item $fullOut).Length / 1KB, 1)
Write-Host "Successfully built: $fullOut ($sizeKb KB, $($script:Images.Count) embedded images)"
