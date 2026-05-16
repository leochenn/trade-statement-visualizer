@echo off
setlocal

set "PROJECT_ROOT=%~dp0"
set "BACKEND_PORT=8000"

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$content = Get-Content -LiteralPath '%~f0' -Raw; $marker = '# POWERSHELL'; $index = $content.LastIndexOf($marker); if ($index -lt 0) { Write-Error 'PowerShell section not found.'; exit 1 }; $script = $content.Substring($index + $marker.Length); Invoke-Expression $script"
set "EXIT_CODE=%ERRORLEVEL%"

pause
exit /b %EXIT_CODE%

# POWERSHELL
$ErrorActionPreference = 'Stop'

$port = [int]$env:BACKEND_PORT
$repoRoot = (Resolve-Path -LiteralPath $env:PROJECT_ROOT).Path
$backendRoot = Join-Path $repoRoot 'backend'

function Get-ListeningProcessIds {
  param([int]$Port)

  try {
    $ids = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop |
      Select-Object -ExpandProperty OwningProcess -Unique |
      Where-Object { $_ -gt 0 }
    if ($ids) {
      return @($ids | Sort-Object -Unique)
    }
  } catch {
    # Fall back to netstat below for older Windows environments.
  }

  $pattern = "^\s*TCP\s+\S+:$Port\s+\S+\s+LISTENING\s+(\d+)\s*$"
  $ids = foreach ($line in netstat -ano) {
    if ($line -match $pattern) {
      [int]$Matches[1]
    }
  }
  return @($ids | Sort-Object -Unique)
}

function Get-ProcessRecord {
  param([int]$ProcessId)

  $record = Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId" -ErrorAction SilentlyContinue
  if ($record) {
    return $record
  }

  $basic = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
  if (-not $basic) {
    return $null
  }

  [pscustomobject]@{
    ProcessId = $basic.Id
    ParentProcessId = 0
    Name = $basic.ProcessName
    ExecutablePath = $basic.Path
    CommandLine = $null
  }
}

function Format-CommandLine {
  param($Process)

  if ($Process.CommandLine) {
    return $Process.CommandLine
  }
  if ($Process.ExecutablePath) {
    return $Process.ExecutablePath
  }
  return $Process.Name
}

function Test-BackendRelated {
  param($Process)

  $text = (@($Process.CommandLine, $Process.ExecutablePath) -join "`n")
  return (
    $text -like "*$backendRoot*" -or
    $text -like '*app.main:app*' -or
    $text -like '*uvicorn*'
  )
}

function Add-Candidate {
  param(
    [hashtable]$Candidates,
    $Process,
    [string]$Reason,
    [int]$Depth
  )

  $key = [string]$Process.ProcessId
  if (-not $Candidates.ContainsKey($key) -or $Depth -gt $Candidates[$key].Depth) {
    $Candidates[$key] = [pscustomobject]@{
      Process = $Process
      Reason = $Reason
      Depth = $Depth
    }
  }
}

$listenerIds = @(Get-ListeningProcessIds -Port $port)

if ($listenerIds.Count -eq 0) {
  Write-Host "Port $port is not in use."
  exit 0
}

$listeners = @($listenerIds | ForEach-Object { Get-ProcessRecord -ProcessId $_ } | Where-Object { $_ })

if ($listeners.Count -eq 0) {
  Write-Warning "Port $port is in use, but the owning process could not be inspected."
  exit 2
}

Write-Host "Port $port is currently used by:"
foreach ($process in $listeners) {
  Write-Host ""
  Write-Host "PID:  $($process.ProcessId)"
  Write-Host "Name: $($process.Name)"
  Write-Host "Path: $($process.ExecutablePath)"
  Write-Host "Cmd:  $(Format-CommandLine -Process $process)"
}

$candidates = @{}
foreach ($listener in $listeners) {
  $current = $listener
  $depth = 0
  $seen = @{}

  while ($current) {
    $currentId = [int]$current.ProcessId
    if ($seen.ContainsKey($currentId)) {
      break
    }
    $seen[$currentId] = $true

    if (Test-BackendRelated -Process $current) {
      Add-Candidate -Candidates $candidates -Process $current -Reason 'backend-related process' -Depth $depth
    }

    $parentId = [int]$current.ParentProcessId
    if ($parentId -le 0 -or $parentId -eq $currentId) {
      break
    }

    $current = Get-ProcessRecord -ProcessId $parentId
    $depth += 1
  }
}

$fallbackMode = $false
if ($candidates.Count -eq 0) {
  $fallbackMode = $true
  foreach ($listener in $listeners) {
    Add-Candidate -Candidates $candidates -Process $listener -Reason 'port listener' -Depth 0
  }
}

Write-Host ""
if ($fallbackMode) {
  Write-Warning "Could not confirm that the listener belongs to this project's backend. Stopping it may close another service."
  Write-Host "Candidate process(es) to stop:"
} else {
  Write-Host "Backend-related process(es) to stop:"
}

$targets = @(
  $candidates.Values |
    Sort-Object `
      @{ Expression = 'Depth'; Descending = $true },
      @{ Expression = { $_.Process.ProcessId }; Ascending = $true }
)
foreach ($target in $targets) {
  $process = $target.Process
  Write-Host "PID $($process.ProcessId) $($process.Name) - $($target.Reason)"
}

Write-Host ""
$answer = Read-Host "Type Y and press Enter to stop the listed process(es), or anything else to cancel"
if ($answer -ne 'Y' -and $answer -ne 'y') {
  Write-Host "Cancelled. No process was stopped."
  exit 1
}

foreach ($target in $targets) {
  $processId = [int]$target.Process.ProcessId
  try {
    Stop-Process -Id $processId -Force -ErrorAction Stop
    Write-Host "Stopped PID $processId."
  } catch {
    Write-Warning "Failed to stop PID ${processId}: $($_.Exception.Message)"
  }
}

Start-Sleep -Milliseconds 800
$remainingIds = @(Get-ListeningProcessIds -Port $port)

if ($remainingIds.Count -eq 0) {
  Write-Host "Port $port is now free. You can run start-backend.bat again."
  exit 0
}

Write-Warning "Port $port is still in use by PID(s): $($remainingIds -join ', ')."
Write-Warning "If this is the backend reloader or a protected process, close its terminal window or run this script as Administrator."
exit 2
