param(
  [string]$BaseUrl = "http://127.0.0.1:8080",
  [string]$Email = "local@quantsaas.test",
  [string]$Password = "local-dev-password-123",
  [string]$EventsPath = "data/hkipo_recent_events.json",
  [switch]$ForceCalibrate
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot

function Invoke-Json {
  param(
    [Parameter(Mandatory = $true)][string]$Method,
    [Parameter(Mandatory = $true)][string]$Uri,
    [hashtable]$Headers = @{},
    [object]$Body = $null,
    [string]$ContentType = "application/json"
  )

  $params = @{
    Method  = $Method
    Uri     = $Uri
    Headers = $Headers
  }
  if ($null -ne $Body) {
    $params.ContentType = $ContentType
    if ($Body -is [string]) {
      $params.Body = $Body
    } else {
      $params.Body = ($Body | ConvertTo-Json -Depth 20)
    }
  }
  Invoke-RestMethod @params
}

function Get-AuthToken {
  $body = @{ email = $Email; password = $Password }
  try {
    $auth = Invoke-Json -Method "Post" -Uri "$BaseUrl/api/v1/auth/register" -Body $body
    Write-Host "Created local user $Email"
  } catch {
    $auth = Invoke-Json -Method "Post" -Uri "$BaseUrl/api/v1/auth/login" -Body $body
    Write-Host "Using existing local user $Email"
  }
  $auth.token
}

function Promote-Model {
  param(
    [Parameter(Mandatory = $true)][hashtable]$Headers,
    [Parameter(Mandatory = $true)][uint32]$ModelID
  )
  Invoke-Json -Method "Post" -Uri "$BaseUrl/api/v1/research/hkipo/model-components/$ModelID/promote" -Headers $Headers | Out-Null
}

function Ensure-CalibratedChampion {
  param(
    [Parameter(Mandatory = $true)][hashtable]$Headers,
    [Parameter(Mandatory = $true)][string]$ModelType
  )

  $components = Invoke-Json -Method "Get" -Uri "$BaseUrl/api/v1/research/hkipo/model-components" -Headers $Headers
  $existing = @($components.components | Where-Object { $_.model_type -eq $ModelType -and $_.is_champion })
  if ($existing.Count -gt 0 -and -not $ForceCalibrate) {
    Write-Host "$ModelType champion already exists: $($existing[0].id)"
    return
  }

  $request = @{
    model_type   = $ModelType
    test_ratio   = 0.25
    ridge_lambda = 0.35
  }
  if ($ModelType -eq "subscription") {
    $request.subscription_prediction_shrinkage = 0.55
    $request.subscription_baseline_quantile = 0.5
    $request.subscription_training_weighting = "recent"
  }

  $calibration = Invoke-Json -Method "Post" -Uri "$BaseUrl/api/v1/research/hkipo/calibrate" -Headers $Headers -Body $request
  Promote-Model -Headers $Headers -ModelID $calibration.model_id
  Write-Host "Calibrated and promoted $ModelType champion: gene:$($calibration.model_id)"
}

$health = Invoke-WebRequest -UseBasicParsing "$BaseUrl/" -TimeoutSec 10
if ($health.StatusCode -ne 200) {
  throw "QuantSaaS is not responding at $BaseUrl"
}

$token = Get-AuthToken
$headers = @{ Authorization = "Bearer $token" }

$eventsFullPath = Resolve-Path $EventsPath
$payload = Get-Content -Raw -Encoding UTF8 $eventsFullPath
$upsert = Invoke-Json -Method "Post" -Uri "$BaseUrl/api/v1/research/hkipo/events" -Headers $headers -Body $payload -ContentType "application/json; charset=utf-8"
Write-Host "Upserted HKIPO events: $($upsert.upserted)"

Ensure-CalibratedChampion -Headers $headers -ModelType "return"
Ensure-CalibratedChampion -Headers $headers -ModelType "subscription"

$summary = Invoke-Json -Method "Get" -Uri "$BaseUrl/api/v1/research/hkipo/summary?limit=5000" -Headers $headers
$predictions = Invoke-Json -Method "Get" -Uri "$BaseUrl/api/v1/research/hkipo/predictions?limit=200&financing_leverage=10" -Headers $headers
$live = Invoke-Json -Method "Get" -Uri "$BaseUrl/api/v1/research/hkipo/live-comparison?limit=20&financing_leverage=10" -Headers $headers
$components = Invoke-Json -Method "Get" -Uri "$BaseUrl/api/v1/research/hkipo/model-components" -Headers $headers

$componentCounts = @($components.components | Group-Object model_type | ForEach-Object { "$($_.Name):$($_.Count)" }) -join ", "
Write-Host "Summary events: $($summary.count)"
Write-Host "Predictions: $($predictions.predictions.Count)"
Write-Host "Live batches: $($live.batches.Count)"
Write-Host "Live candidates: $($live.candidates.Count)"
Write-Host "Model components: $componentCounts"
Write-Host "Bundle: $($components.bundle.allocation_model_id), $($components.bundle.subscription_model_id), $($components.bundle.return_model_id), $($components.bundle.decision_model_id)"
