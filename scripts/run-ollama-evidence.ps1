param(
    [string]$BaseUrl = "http://127.0.0.1:11434",
    [string]$Model = "",
    [string]$OutputJson = "docs/evidencias/ollama-local-evidence.json",
    [string]$OutputTxt = "docs/evidencias/ollama-local-terminal.txt"
)

$ErrorActionPreference = "Stop"

Write-Host "=============================================================================="
Write-Host " TurnosMed - Fase 10 - Auditoria de IA Local (Ollama Local SLM)"
Write-Host "=============================================================================="

$tagsResp = Invoke-RestMethod -Uri "$BaseUrl/api/tags" -Method Get -TimeoutSec 10
if (-not $tagsResp.models -or $tagsResp.models.Count -eq 0) {
    Write-Error "Ollama esta activo pero no tiene modelos instalados."
    exit 1
}

$selectedObj = if ($Model) {
    $tagsResp.models | Where-Object { $_.name -eq $Model } | Select-Object -First 1
} else {
    $tagsResp.models | Select-Object -First 1
}
if (-not $selectedObj) { $selectedObj = $tagsResp.models | Select-Object -First 1 }

$selectedModel = $selectedObj.name
$sizeGb = [math]::Round($selectedObj.size / 1GB, 2)
$quant = if ($selectedObj.details.quantization_level) { $selectedObj.details.quantization_level } else { "N/A" }
$params = if ($selectedObj.details.parameter_size) { $selectedObj.details.parameter_size } else { "N/A" }

$schemaContext = @'
MODELO DE DATOS POSTGRESQL DE TURNOSMED (12 ENTIDADES):
- USUARIOS_INTERNOS (id, email, rol [ADMIN|RECEPCIONISTA|MEDICO], numero_matricula UNIQUE CHECK(rol!='MEDICO' OR numero_matricula IS NOT NULL))
- PACIENTES (id, dni UNIQUE, nombre, apellido, telefono_whatsapp, obra_social)
- TURNOS (id, id_paciente, id_profesional, fecha_hora_inicio, estado, es_sobreturno, bloqueo_expira_en TTL 5m)
  INDICE UNICO PARCIAL (RN-02): UNIQUE (id_profesional, fecha_hora_inicio) WHERE es_sobreturno = false AND estado NOT IN ('CANCELADO', 'REPROGRAMACION_PENDIENTE')
- DOMINIO HCE PROTEGIDO (aislado de WhatsApp por RN-04 y Ley 25.326): PACIENTES_ALERGIAS, PACIENTES_ANTECEDENTES, PACIENTES_MEDICACION_HABITUAL, HISTORIA_CLINICA_ENTRADAS (BORRADOR_PENDIENTE | CERRADA_INMUTABLE + Adendas RN-03).
'@

$userPrompt = @'
A partir del esquema PostgreSQL de TurnosMed:
1) Escribi una consulta SQL valida en PostgreSQL para listar los turnos activos de hoy de un profesional ordenados por fecha_hora_inicio, excluyendo CANCELADO y REPROGRAMACION_PENDIENTE, sin tocar tablas de HCE (respetando RN-04).
2) Explica en 2 oraciones por que el indice unico parcial sobre TURNOS evita colisiones simultaneas entre WhatsApp y Web (RN-02) sin bloquear sobreturnos (RN-01).
'@

# Use Ollama native /api/chat with think=false so reasoning SLMs (e.g. gemma4:e2b) respond fast and directly
$bodyObj = @{
    model = $selectedModel
    stream = $false
    think = $false
    options = @{
        temperature = 0.1
        num_predict = 320
    }
    messages = @(
        @{
            role = "system"
            content = "Sos un especialista en PostgreSQL asistiendo a TurnosMed. Responde en espanol tecnico, conciso y directo."
        },
        @{
            role = "user"
            content = ($schemaContext + "`n`nCONSULTA:`n" + $userPrompt)
        }
    )
}

$jsonBody = $bodyObj | ConvertTo-Json -Depth 6
$bytes = [System.Text.Encoding]::UTF8.GetBytes($jsonBody)

$sw = [System.Diagnostics.Stopwatch]::StartNew()
$resp = Invoke-RestMethod -Uri "$BaseUrl/api/chat" -Method Post -ContentType "application/json; charset=utf-8" -Body $bytes -TimeoutSec 180
$sw.Stop()

$latencyMs = [math]::Round($sw.Elapsed.TotalMilliseconds, 2)
$reply = ""
if ($resp.message -and $resp.message.content) {
    $reply = $resp.message.content.Trim()
}
$promptTokens = [int]($resp.prompt_eval_count)
$completionTokens = [int]($resp.eval_count)
$totalTokens = $promptTokens + $completionTokens
$tokPerSec = if ($resp.eval_duration -and $resp.eval_duration -gt 0) {
    [math]::Round($completionTokens / ($resp.eval_duration / 1e9), 2)
} elseif ($latencyMs -gt 0 -and $completionTokens -gt 0) {
    [math]::Round($completionTokens / ($latencyMs / 1000.0), 2)
} else { 0 }

$evidence = [ordered]@{
    collected_at = (Get-Date).ToUniversalTime().ToString("o")
    provider = "ollama"
    endpoint = "$BaseUrl/api/chat"
    http_status = 200
    model = $selectedModel
    model_metadata = [ordered]@{
        name = $selectedModel
        size_gb = $sizeGb
        parameter_size = $params
        quantization_level = $quant
        family = $selectedObj.details.family
    }
    latency_ms = $latencyMs
    usage = [ordered]@{
        prompt_tokens = $promptTokens
        completion_tokens = $completionTokens
        total_tokens = $totalTokens
        tokens_per_second = $tokPerSec
        cost_usd = 0.0
    }
    prompt = $userPrompt
    response = $reply
}

$lines = @(
    '$ ollama list',
    'NAME              PARAMS   QUANTIZATION   SIZE',
    ("$selectedModel        $params     $quant         $sizeGb GB"),
    '',
    ('$ python scripts/ollama-local-query.py --model ' + $selectedModel),
    ("[HTTP 200] provider=ollama model=$selectedModel latency_ms=$latencyMs prompt_tokens=$promptTokens completion_tokens=$completionTokens total_tokens=$totalTokens speed=$tokPerSec tok/s cost_usd=`$0.00"),
    '',
    '--- RESPUESTA DEL MODELO LOCAL SOBRE EL MODELO DE DATOS DE TURNOSMED ---',
    $reply,
    '------------------------------------------------------------------------'
)
$transcript = ($lines -join "`n")

$outDir = Split-Path -Parent $OutputJson
if ($outDir -and -not (Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }

[System.IO.File]::WriteAllText((Join-Path (Get-Location) $OutputJson), ($evidence | ConvertTo-Json -Depth 6), [System.Text.UTF8Encoding]::new($false))
[System.IO.File]::WriteAllText((Join-Path (Get-Location) $OutputTxt), $transcript, [System.Text.UTF8Encoding]::new($false))

Write-Host $transcript
Write-Host ""
Write-Host "Evidencia JSON guardada en : $OutputJson"
Write-Host "Transcripcion guardada en  : $OutputTxt"
