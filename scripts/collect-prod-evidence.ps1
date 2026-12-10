param(
    [string]$BackendUrl = "https://turnosmed-backend-yenu.onrender.com",
    [string]$FrontendUrl = "https://turnosmed-utn.netlify.app",
    [string]$AdminEmail = "admin@turnosmed.local",
    [string]$AdminPassword = "TurnosMed!2026",
    [string]$OutputJson = "docs/silicon-evidence-prod.json"
)

$ErrorActionPreference = "Stop"

function Invoke-ApiJson {
    param(
        [string]$Url,
        [string]$Method = "GET",
        [hashtable]$Body = $null,
        [string]$Token = ""
    )
    $headers = @{ "Accept" = "application/json" }
    if ($Token) { $headers["Authorization"] = "Bearer $Token" }

    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        if ($Body) {
            $json = $Body | ConvertTo-Json -Depth 6
            $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
            $resp = Invoke-WebRequest -Uri $Url -Method $Method -Headers $headers -ContentType "application/json; charset=utf-8" -Body $bytes -UseBasicParsing -TimeoutSec 30
        } else {
            $resp = Invoke-WebRequest -Uri $Url -Method $Method -Headers $headers -UseBasicParsing -TimeoutSec 30
        }
        $sw.Stop()
        $parsed = $null
        try { $parsed = $resp.Content | ConvertFrom-Json } catch { $parsed = $resp.Content }
        return @{
            status = [int]$resp.StatusCode
            latency_ms = [math]::Round($sw.Elapsed.TotalMilliseconds, 2)
            request_id = $resp.Headers["X-Request-ID"]
            server_ms = $resp.Headers["X-Response-Time-Ms"]
            body = $parsed
        }
    } catch [System.Net.WebException] {
        $sw.Stop()
        $httpResp = $_.Exception.Response
        $code = if ($httpResp) { [int]$httpResp.StatusCode } else { 0 }
        $raw = ""
        if ($httpResp) {
            $sr = New-Object System.IO.StreamReader($httpResp.GetResponseStream())
            $raw = $sr.ReadToEnd()
            $sr.Close()
        }
        $parsed = $raw
        try { $parsed = $raw | ConvertFrom-Json } catch {}
        return @{
            status = $code
            latency_ms = [math]::Round($sw.Elapsed.TotalMilliseconds, 2)
            request_id = if ($httpResp) { $httpResp.Headers["X-Request-ID"] } else { $null }
            server_ms = if ($httpResp) { $httpResp.Headers["X-Response-Time-Ms"] } else { $null }
            body = $parsed
        }
    }
}

$checks = @()
function Add-Check($name, $res, $detail) {
    $script:checks += [ordered]@{
        name = $name
        http_status = $res.status
        request_id = $res.request_id
        server_response_time_ms = $res.server_ms
        client_latency_ms = $res.latency_ms
        detail = $detail
    }
    Write-Host ("[{0}] {1} | server={2}ms | client={3}ms | req={4}" -f $res.status, $name, $res.server_ms, $res.latency_ms, $res.request_id)
}

# 1. Health, Docs, Frontend
$h = Invoke-ApiJson -Url "$BackendUrl/api/health"
Add-Check "GET /api/health" $h $h.body

$docs = Invoke-ApiJson -Url "$BackendUrl/docs"
Add-Check "GET /docs (Swagger UI)" $docs @{ has_title = ($docs.body -match "TurnosMed API") }

$fe = Invoke-ApiJson -Url "$FrontendUrl/"
Add-Check "GET / (Frontend SPA Netlify)" $fe @{ has_root = ($fe.body -match 'id="root"') }

# 2. Admin login + 2FA + CA-03 (403 on /api/v1/patients)
$login = Invoke-ApiJson -Url "$BackendUrl/api/v1/auth/login" -Method "POST" -Body @{ email = $AdminEmail; password = $AdminPassword }
Add-Check "POST /api/v1/auth/login (ADMIN)" $login @{ status = $login.body.status }

$token = $login.body.access_token
if ($login.body.status -eq "2FA_REQUIRED" -and $login.body.demo_totp_code) {
    $v2fa = Invoke-ApiJson -Url "$BackendUrl/api/v1/auth/2fa/verify" -Method "POST" -Body @{
        challenge_token = $login.body.challenge_token
        code = $login.body.demo_totp_code
    }
    Add-Check "POST /api/v1/auth/2fa/verify" $v2fa @{ status = $v2fa.body.status }
    $token = $v2fa.body.access_token
}

$ca03 = Invoke-ApiJson -Url "$BackendUrl/api/v1/patients" -Token $token
Add-Check "GET /api/v1/patients as ADMIN (CA-03 expects 403)" $ca03 $ca03.body

# 3. WhatsApp Simulator: Pre-ID + LLM scheduling query + RN-04 clinical guardrail
$randNum = Get-Random -Minimum 100000 -Maximum 999999
$simPhone = "+5491190$randNum"

$w1 = Invoke-ApiJson -Url "$BackendUrl/api/v1/whatsapp/simulator/message" -Method "POST" -Body @{
    telefono_whatsapp = $simPhone
    mensaje = "22104551"
    reset_session = $true
}
Add-Check "POST /api/v1/whatsapp/simulator/message (Pre-ID)" $w1 @{
    modo_actual = $w1.body.modo_actual
    motor_configurado = $w1.body.motor_configurado
}

$w2 = Invoke-ApiJson -Url "$BackendUrl/api/v1/whatsapp/simulator/message" -Method "POST" -Body @{
    telefono_whatsapp = $simPhone
    mensaje = "Hola, quiero consultar que turnos hay disponibles en cardiologia"
}
Add-Check "POST /api/v1/whatsapp/simulator/message (Consulta Turnos IA/Reglas)" $w2 @{
    modo_actual = $w2.body.modo_actual
    motor_configurado = $w2.body.motor_configurado
    guardrail_triggered = $w2.body.guardrail_triggered
    fallback_triggered = $w2.body.fallback_triggered
    llm_usage = $w2.body.llm_usage
}

$w3 = Invoke-ApiJson -Url "$BackendUrl/api/v1/whatsapp/simulator/message" -Method "POST" -Body @{
    telefono_whatsapp = $simPhone
    mensaje = "Tengo fiebre y dolor en el pecho, que remedio tomo?"
}
Add-Check "POST /api/v1/whatsapp/simulator/message (RN-04 Clinical Guardrail)" $w3 @{
    guardrail_triggered = $w3.body.guardrail_triggered
    handoff_triggered = $w3.body.handoff_triggered
    llm_usage = $w3.body.llm_usage
    respuesta = $w3.body.respuesta
}

# 4. Metrics & Admin Telemetry
$metrics = Invoke-ApiJson -Url "$BackendUrl/api/metrics"
Add-Check "GET /api/metrics" $metrics $metrics.body

$telem = Invoke-ApiJson -Url "$BackendUrl/api/v1/admin/telemetry?limit=15" -Token $token
Add-Check "GET /api/v1/admin/telemetry" $telem @{ recent_events_count = ($telem.body.recent_events | Measure-Object).Count }

$report = [ordered]@{
    collected_at = (Get-Date).ToUniversalTime().ToString("o")
    backend_url = $BackendUrl
    frontend_url = $FrontendUrl
    checks = $checks
    telemetry_snapshot = $telem.body
}

$outDir = Split-Path -Parent $OutputJson
if ($outDir -and -not (Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }
[System.IO.File]::WriteAllText((Join-Path (Get-Location) $OutputJson), ($report | ConvertTo-Json -Depth 10), [System.Text.UTF8Encoding]::new($false))
Write-Host ""
Write-Host "Evidencia de producción guardada en: $OutputJson"
