[CmdletBinding()]
param(
    [switch]$ConfigureGroq,
    [switch]$StartAfterConfig,
    [ValidateRange(1, 65535)]
    [int]$Port = 8000
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$local = Join-Path $root '.local'
$keyFile = Join-Path $local 'groq-key.dpapi'

if ($ConfigureGroq) {
    Import-Module Microsoft.PowerShell.Security -ErrorAction Stop
    $key = Read-Host 'Paste your Groq API key' -AsSecureString
    try {
        if ($key.Length -eq 0) {
            throw 'No key entered. Run this command again when the key is ready.'
        }
        New-Item -ItemType Directory -Path $local -Force | Out-Null
        $key | ConvertFrom-SecureString | Set-Content -LiteralPath $keyFile -Encoding ascii
        Write-Host 'Groq key saved for your Windows account.'
    }
    finally {
        $key.Dispose()
    }
    if (!$StartAfterConfig) {
        return
    }
}

$python = Join-Path $root '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Set up the project virtual environment using README.md first.'
}

$previousKey = $env:GROQ_API_KEY
$previousModel = $env:GROQ_MODEL
Push-Location -LiteralPath $root
try {
    if (!$env:GROQ_API_KEY -and (Test-Path -LiteralPath $keyFile -PathType Leaf)) {
        $key = Get-Content -LiteralPath $keyFile -Raw | ForEach-Object { ConvertTo-SecureString $_.Trim() }
        try {
            $env:GROQ_API_KEY = [System.Net.NetworkCredential]::new('', $key).Password
        }
        finally {
            $key.Dispose()
        }
    }
    if ($env:GROQ_API_KEY -and !$env:GROQ_MODEL) {
        $env:GROQ_MODEL = 'openai/gpt-oss-20b'
    }
    & $python -m uvicorn web.server:app --host 127.0.0.1 --port $Port
    if ($LASTEXITCODE -ne 0) {
        throw "The local server exited with code $LASTEXITCODE."
    }
}
finally {
    $env:GROQ_API_KEY = $previousKey
    $env:GROQ_MODEL = $previousModel
    Pop-Location
}
