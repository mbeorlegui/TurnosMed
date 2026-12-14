param(
    [string]$OutDir = "docs/evidencias"
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir -Force | Out-Null }

function New-Color($hex) { [System.Drawing.ColorTranslator]::FromHtml($hex) }

function Draw-RoundedRect($g, $brush, $pen, [float]$x, [float]$y, [float]$w, [float]$h, [float]$r) {
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $d = $r * 2
    $path.AddArc($x, $y, $d, $d, 180, 90)
    $path.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
    $path.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90)
    $path.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
    $path.CloseFigure()
    if ($brush) { $g.FillPath($brush, $path) }
    if ($pen) { $g.DrawPath($pen, $path) }
    $path.Dispose()
}

function Draw-Arrow($g, $pen, [float]$x1, [float]$y1, [float]$x2, [float]$y2, [string]$label = "", $font = $null, $textBrush = $null) {
    $cap = New-Object System.Drawing.Drawing2D.AdjustableArrowCap(5, 6, $true)
    $pen.CustomEndCap = $cap
    $g.DrawLine($pen, $x1, $y1, $x2, $y2)
    if ($label -and $font -and $textBrush) {
        $mx = ($x1 + $x2) / 2
        $my = ($y1 + $y2) / 2 - 18
        $sf = New-Object System.Drawing.StringFormat
        $sf.Alignment = [System.Drawing.StringAlignment]::Center
        $g.DrawString($label, $font, $textBrush, $mx, $my, $sf)
        $sf.Dispose()
    }
    $cap.Dispose()
}

# ==============================================================================
# 1. DIAGRAMA DE ARQUITECTURA EN PRODUCCION
# ==============================================================================
$bmp1 = New-Object System.Drawing.Bitmap(1600, 960)
$g1 = [System.Drawing.Graphics]::FromImage($bmp1)
$g1.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g1.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::ClearTypeGridFit
$g1.Clear((New-Color "#0F172A"))

$fTitle = New-Object System.Drawing.Font("Segoe UI", 22, [System.Drawing.FontStyle]::Bold)
$fSub = New-Object System.Drawing.Font("Segoe UI", 12, [System.Drawing.FontStyle]::Regular)
$fBoxTitle = New-Object System.Drawing.Font("Segoe UI", 12, [System.Drawing.FontStyle]::Bold)
$fBoxBody = New-Object System.Drawing.Font("Segoe UI", 9.5, [System.Drawing.FontStyle]::Regular)
$fBadge = New-Object System.Drawing.Font("Consolas", 8.5, [System.Drawing.FontStyle]::Bold)

$bWhite = New-Object System.Drawing.SolidBrush((New-Color "#F8FAFC"))
$bMuted = New-Object System.Drawing.SolidBrush((New-Color "#94A3B8"))
$bCyan = New-Object System.Drawing.SolidBrush((New-Color "#38BDF8"))
$bAmber = New-Object System.Drawing.SolidBrush((New-Color "#FBBF24"))
$bEmerald = New-Object System.Drawing.SolidBrush((New-Color "#34D399"))
$bRose = New-Object System.Drawing.SolidBrush((New-Color "#FB7185"))

$g1.DrawString("TurnosMed - Arquitectura Tecnica Definitiva en Produccion (Monolito Modular)", $fTitle, $bWhite, 40, 28)
$g1.DrawString("Netlify (Frontend SPA)  ->  Render (FastAPI 3 Dominios Aislados)  ->  Supabase (PostgreSQL 16 + S3 Privado)  +  Groq / Ollama (RN-04)", $fSub, $bMuted, 40, 68)

# Column 1: Clients & Frontend (Netlify)
$bCard = New-Object System.Drawing.SolidBrush((New-Color "#1E293B"))
$pCyan = New-Object System.Drawing.Pen((New-Color "#0EA5E9"), 2.5)
$pEmerald = New-Object System.Drawing.Pen((New-Color "#10B981"), 2.5)
$pAmber = New-Object System.Drawing.Pen((New-Color "#F59E0B"), 2.5)
$pRose = New-Object System.Drawing.Pen((New-Color "#F43F5E"), 2.5)
$pSlate = New-Object System.Drawing.Pen((New-Color "#475569"), 2)
$pDashRose = New-Object System.Drawing.Pen((New-Color "#F43F5E"), 2)
$pDashRose.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash

Draw-RoundedRect $g1 $bCard $pCyan 40 120 320 470 14
$g1.DrawString("FRONTEND SPA (NETLIFY CDN)", $fBoxTitle, $bCyan, 60, 138)
$g1.DrawString("https://turnosmed-utn.netlify.app", $fBadge, $bMuted, 60, 164)
$g1.DrawString("React 18 + TypeScript + Vite + Tailwind", $fBoxBody, $bWhite, 60, 186)

$roles = @(
    @("Portal Publico Web (/reservar)", "5 pasos, contador TTL 05:00, adjunto opcional", "#0F172A"),
    @("Simulador WhatsApp (/whatsapp-sim)", "Chat real contra Orquestador Hibrido", "#0F172A"),
    @("Panel Recepcionista", "Agenda, Sobreturnos RN-01, Sala Espera, Handoff", "#0F172A"),
    @("Visor Medico (HCE)", "Banner Alergias, Perfil Basal, Evoluciones RN-03", "#0F172A"),
    @("Panel Administrador (CA-03)", "Usuarios, Bot LLM/Reglas, Backups, Telemetria", "#0F172A")
)
$ry = 220
foreach ($r in $roles) {
    $bInner = New-Object System.Drawing.SolidBrush((New-Color $r[2]))
    Draw-RoundedRect $g1 $bInner $pSlate 58 $ry 284 62 8
    $g1.DrawString($r[0], $fBoxBody, $bWhite, 70, ($ry + 10))
    $g1.DrawString($r[1], $fBadge, $bMuted, 70, ($ry + 32))
    $bInner.Dispose()
    $ry += 72
}

# WhatsApp Cloud API box below Frontend
Draw-RoundedRect $g1 $bCard $pEmerald 40 625 320 145 14
$g1.DrawString("META WHATSAPP CLOUD API", $fBoxTitle, $bEmerald, 60, 643)
$g1.DrawString("Webhook HTTPS + Firma HMAC-SHA256", $fBoxBody, $bWhite, 60, 672)
$g1.DrawString("Recordatorios automaticos (RF-04)", $fBoxBody, $bMuted, 60, 696)
$g1.DrawString("Pre-identificacion DNI obligatoria (RF-03)", $fBoxBody, $bMuted, 60, 720)

# Column 2: Backend Modular Monolith (Render)
Draw-RoundedRect $g1 $bCard $pCyan 440 120 560 760 16
$g1.DrawString("BACKEND API - MONOLITO MODULAR (RENDER)", $fBoxTitle, $bCyan, 462, 138)
$g1.DrawString("https://turnosmed-backend-yenu.onrender.com  |  Swagger /docs  |  /api/metrics", $fBadge, $bMuted, 462, 164)

# Middleware Pipeline Strip
$bStrip = New-Object System.Drawing.SolidBrush((New-Color "#0F172A"))
Draw-RoundedRect $g1 $bStrip $pAmber 462 195 516 58 10
$g1.DrawString("PIPELINE MIDDLEWARE: CORS -> Logger JSON Sanitizado -> RateLimit (API4) -> CA-03", $fBadge, $bAmber, 476, 207)
$g1.DrawString("Headers: X-Request-ID | X-Response-Time-Ms | X-RateLimit-Remaining", $fBadge, $bMuted, 476, 228)

# Domain 1
Draw-RoundedRect $g1 $bStrip $pAmber 462 275 516 165 12
$g1.DrawString("DOMINIO 1: security_admin", $fBoxTitle, $bAmber, 480, 290)
$g1.DrawString("- Auth Argon2id + JWT + 2FA TOTP Diario (pyotp) + Timeout 30m", $fBoxBody, $bWhite, 480, 318)
$g1.DrawString("- RBAC/ABAC estricto: ADMIN bloqueado con 403 en datos clinicos (CA-03)", $fBoxBody, $bWhite, 480, 342)
$g1.DrawString("- Parametros del consultorio, Auditoria tecnica sin PII (Ley 25.326)", $fBoxBody, $bWhite, 480, 366)
$g1.DrawString("- Backups cifrados .tmbak (AES-256-GCM + HMAC-SHA256 + Modos 1 y 2)", $fBoxBody, $bWhite, 480, 390)

# Domain 2
Draw-RoundedRect $g1 $bStrip $pEmerald 462 460 516 185 12
$g1.DrawString("DOMINIO 2: scheduling_whatsapp", $fBoxTitle, $bEmerald, 480, 475)
$g1.DrawString("- Agendas, Especialidades, Bloqueos y Sala de Espera en vivo (RF-05)", $fBoxBody, $bWhite, 480, 503)
$g1.DrawString("- Reserva atomica TTL 5m (RN-02) + Sobreturnos exclusivos (RN-01)", $fBoxBody, $bWhite, 480, 527)
$g1.DrawString("- Maquina de 9 estados + Cancelar Jornada (H-03) + Ventana RN-06", $fBoxBody, $bWhite, 480, 551)
$g1.DrawString("- Orquestador Hibrido WA (REGLAS vs LLM) + Guardrail RN-04 + LLM01", $fBoxBody, $bWhite, 480, 575)
$g1.DrawString("- AISLAMIENTO TOTAL: Nunca importa ni consulta tablas de clinical_hce", $fBadge, $bRose, 480, 605)

# Domain 3
Draw-RoundedRect $g1 $bStrip $pRose 462 665 516 190 12
$g1.DrawString("DOMINIO 3: clinical_hce (ZONA PROTEGIDA LEYES 25.326 / 26.529)", $fBoxTitle, $bRose, 480, 680)
$g1.DrawString("- Perfil Clinico Basal: Alergias, Antecedentes, Medicacion (activo=false)", $fBoxBody, $bWhite, 480, 708)
$g1.DrawString("- Evoluciones Episodicas Inmutables (RN-03) con firma de Matricula (RN-07)", $fBoxBody, $bWhite, 480, 732)
$g1.DrawString("- Adendas vinculadas (id_entrada_padre) + Autoguardado Borrador (CA-04)", $fBoxBody, $bWhite, 480, 756)
$g1.DrawString("- Adjuntos segregados ADMINISTRATIVO vs CLINICO (Signed URLs 5 min)", $fBoxBody, $bWhite, 480, 780)
$g1.DrawString("- Acceso exclusivo MEDICO (escritura) / Autorizado HCE (lectura auditada)", $fBadge, $bMuted, 480, 810)

# Column 3: Data, Storage & AI Inference
# PostgreSQL (Supabase)
Draw-RoundedRect $g1 $bCard $pCyan 1090 120 470 235 14
$g1.DrawString("POSTGRESQL 16 (SUPABASE)", $fBoxTitle, $bCyan, 1112, 138)
$g1.DrawString("12 Entidades ACID + Migraciones Alembic", $fBoxBody, $bWhite, 1112, 168)
$g1.DrawString("- Indice unico parcial anti-colision TURNOS (RN-02)", $fBoxBody, $bMuted, 1112, 194)
$g1.DrawString("- CHECK matricula obligatoria MEDICO (RN-07)", $fBoxBody, $bMuted, 1112, 218)
$g1.DrawString("- Triggers/Reglas de inmutabilidad HCE (RN-03)", $fBoxBody, $bMuted, 1112, 242)
$g1.DrawString("- Sesiones WA en JSONB + Auditoria inmutable", $fBoxBody, $bMuted, 1112, 266)
$g1.DrawString("- TLS + Session Pooler en produccion", $fBadge, $bEmerald, 1112, 300)

# Object Storage (Supabase S3 / MinIO)
Draw-RoundedRect $g1 $bCard $pAmber 1090 385 470 190 14
$g1.DrawString("OBJECT STORAGE S3 (SUPABASE / MINIO)", $fBoxTitle, $bAmber, 1112, 403)
$g1.DrawString("2 Buckets Estrictamente Privados (Public=OFF):", $fBoxBody, $bWhite, 1112, 433)
$g1.DrawString("1) turnosmed-attachments (JPG/PNG/PDF <=10MB)", $fBoxBody, $bMuted, 1112, 460)
$g1.DrawString("   Descarga exclusiva via Signed URLs (TTL 5 min)", $fBadge, $bAmber, 1112, 484)
$g1.DrawString("2) turnosmed-backups (Boveda .tmbak cifrada)", $fBoxBody, $bMuted, 1112, 512)
$g1.DrawString("   AES-256-GCM + HMAC-SHA256 + Recovery Key", $fBadge, $bAmber, 1112, 536)

# AI Inference Layer (Groq Cloud / Ollama Local)
Draw-RoundedRect $g1 $bCard $pEmerald 1090 605 470 275 14
$g1.DrawString("MOTOR DE INFERENCIA IA (SDK OPENAI-COMPAT)", $fBoxTitle, $bEmerald, 1112, 623)
$g1.DrawString("Produccion (Nube): Groq API", $fBoxBody, $bWhite, 1112, 654)
$g1.DrawString("  Modelo: llama-3.3-70b-versatile (LLM_PROVIDER=groq)", $fBadge, $bCyan, 1112, 678)
$g1.DrawString("Local (On-Premise / SLM): Ollama", $fBoxBody, $bWhite, 1112, 712)
$g1.DrawString("  Modelo: gemma4:e2b / llama3.2 (LLM_PROVIDER=ollama)", $fBadge, $bEmerald, 1112, 736)
$g1.DrawString("Recibe SOLO grilla horaria anonima + texto delimitado", $fBoxBody, $bWhite, 1112, 774)
$g1.DrawString("PROHIBIDO: Acceso a HCE, DNI o datos clinicos (RN-04)", $fBadge, $bRose, 1112, 804)
$g1.DrawString("Fallback automatico a Motor de Reglas ante error/timeout", $fBadge, $bMuted, 1112, 832)

# Arrows
$pArrCyan = New-Object System.Drawing.Pen((New-Color "#38BDF8"), 2.5)
$pArrEm = New-Object System.Drawing.Pen((New-Color "#34D399"), 2.5)
$pArrAmb = New-Object System.Drawing.Pen((New-Color "#FBBF24"), 2.5)

Draw-Arrow $g1 $pArrCyan 360 320 440 320 "HTTPS / JWT" $fBadge $bCyan
Draw-Arrow $g1 $pArrEm 360 695 440 560 "Webhook WA" $fBadge $bEmerald
Draw-Arrow $g1 $pArrCyan 1000 260 1090 230 "SQL ACID" $fBadge $bCyan
Draw-Arrow $g1 $pArrAmb 1000 480 1090 480 "boto3 S3" $fBadge $bAmber
Draw-Arrow $g1 $pArrEm 1000 595 1090 710 "Grilla Anonima" $fBadge $bEmerald

# Crossed dashed red line between HCE and AI
$g1.DrawLine($pDashRose, 978, 760, 1090, 760)
$g1.DrawString("X BLOQUEADO RN-04", $fBadge, $bRose, 985, 768)

# Footer
$g1.DrawString("TurnosMed | UTN FRBA | Entrega 2 (Nivel 2: Co-Work) | Arquitectura verificada en produccion", $fBadge, $bMuted, 40, 915)

$archPath = Join-Path $OutDir "diagrama_arquitectura_prod.png"
$bmp1.Save($archPath, [System.Drawing.Imaging.ImageFormat]::Png)
$g1.Dispose(); $bmp1.Dispose()

# ==============================================================================
# 2. DIAGRAMA UML DE SECUENCIA (CONCURRENCIA TTL 5M + ORQUESTADOR WA RN-04)
# ==============================================================================
$bmp2 = New-Object System.Drawing.Bitmap(1600, 960)
$g2 = [System.Drawing.Graphics]::FromImage($bmp2)
$g2.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g2.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::ClearTypeGridFit
$g2.Clear((New-Color "#0F172A"))

$g2.DrawString("TurnosMed - Diagrama UML de Secuencia: Reserva Atomica (RN-02) y Orquestador WA (RN-04)", $fTitle, $bWhite, 40, 28)
$g2.DrawString("Contratos JSON, bloqueo TTL 5m con indice unico parcial PostgreSQL, guardarrailes OWASP LLM01/RN-04 y Handoff a Recepcion", $fSub, $bMuted, 40, 68)

$actors = @(
    @{ Name = "Paciente`n(Web / WA)"; X = 155; Color = "#0EA5E9" },
    @{ Name = "FastAPI`nscheduling_whatsapp"; X = 465; Color = "#10B981" },
    @{ Name = "LLM Connector`n(RN-04 / LLM01)"; X = 790; Color = "#F59E0B" },
    @{ Name = "Groq / Ollama`n(OpenAI SDK)"; X = 1110; Color = "#A855F7" },
    @{ Name = "PostgreSQL 16`n(TURNOS / HANDOFF)"; X = 1430; Color = "#38BDF8" }
)

$pLife = New-Object System.Drawing.Pen((New-Color "#475569"), 2)
$pLife.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash

foreach ($a in $actors) {
    $penA = New-Object System.Drawing.Pen((New-Color $a.Color), 2.5)
    Draw-RoundedRect $g2 $bCard $penA ($a.X - 105) 115 210 64 10
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = [System.Drawing.StringAlignment]::Center
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
    $rect = New-Object System.Drawing.RectangleF(($a.X - 105), 115, 210, 64)
    $g2.DrawString($a.Name, $fBoxBody, $bWhite, $rect, $sf)
    $g2.DrawLine($pLife, $a.X, 179, $a.X, 895)
    $penA.Dispose(); $sf.Dispose()
}

# Section A box: Atomic TTL 5m Reservation (CA-01 / RN-02)
$bSecA = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(30, 14, 165, 233))
Draw-RoundedRect $g2 $bSecA $pCyan 40 205 1520 265 10
$g2.DrawString("FLUJO A: RESERVA MULTICANAL ATOMICA CON BLOQUEO TTL 5 MINUTOS (CA-01 / RN-02)", $fBadge, $bCyan, 58, 215)

Draw-Arrow $g2 $pArrCyan 155 265 465 265 "1. POST /public/appointments/hold {dni, slot}" $fBadge $bWhite
Draw-Arrow $g2 $pArrCyan 465 315 1430 315 "2. INSERT TURNOS (estado=SOLICITADO, bloqueo_expira_en=now+5m)" $fBadge $bWhite
Draw-Arrow $g2 $pArrEm 1430 365 465 365 "3a. OK (Commit ACID)  |  3b. UniqueViolation (Indice Parcial RN-02)" $fBadge $bEmerald
Draw-Arrow $g2 $pArrCyan 465 420 155 420 "4a. HTTP 201 {ttl=300s} | 4b. 409 Conflict" $fBadge $bAmber

# Section B box: WhatsApp Hybrid Orchestrator + RN-04 + LLM01
$bSecB = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(30, 16, 185, 129))
Draw-RoundedRect $g2 $bSecB $pEmerald 40 495 1520 385 10
$g2.DrawString("FLUJO B: ORQUESTADOR HIBRIDO WHATSAPP + GUARDARRAIL CLINICO RN-04 / OWASP LLM01", $fBadge, $bEmerald, 58, 505)

Draw-Arrow $g2 $pArrEm 155 555 465 555 "5. POST /whatsapp/simulator/message {tel, msg}" $fBadge $bWhite
Draw-Arrow $g2 $pArrEm 465 600 1430 600 "6. Pre-ID obligatorio (DNI -> PACIENTES) + Leer grilla anonima" $fBadge $bWhite
Draw-Arrow $g2 $pArrAmb 465 645 790 645 "7. analyze_message_with_llm(sanitized, slots)" $fBadge $bAmber

# Alt 1: Normal scheduling -> Groq/Ollama
Draw-Arrow $g2 $pArrAmb 790 700 1110 700 "8a. [Admin] POST /v1/chat/completions" $fBadge $bWhite
Draw-Arrow $g2 $pArrEm 1110 745 790 745 "9a. HTTP 200 JSON {intent, reply} + tokens/ms" $fBadge $bEmerald

# Alt 2: Clinical/Injection -> Guardrail & Handoff
$pArrRose = New-Object System.Drawing.Pen((New-Color "#FB7185"), 2.5)
Draw-Arrow $g2 $pArrRose 790 795 465 795 "8b. [RN-04 / LLM01] BLOQUEO PRE-LLM -> DERIVAR" $fBadge $bRose
Draw-Arrow $g2 $pArrRose 465 840 1430 840 "9b. UPSERT SESIONES_WHATSAPP_HANDOFF (ticket Recepcion) -> HTTP 200 al paciente" $fBadge $bRose

$g2.DrawString("TurnosMed | UTN FRBA | Entrega 2 | Contratos OpenAPI /docs + Auditoria de Silicio", $fBadge, $bMuted, 40, 915)

$seqPath = Join-Path $OutDir "uml_secuencia_turnos_wa.png"
$bmp2.Save($seqPath, [System.Drawing.Imaging.ImageFormat]::Png)
$g2.Dispose(); $bmp2.Dispose()

Write-Host "Generated: $archPath"
Write-Host "Generated: $seqPath"
