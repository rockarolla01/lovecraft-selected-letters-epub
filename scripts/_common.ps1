# Shared helpers for the scripts\*.ps1 wrappers. Dot-source it: . "$PSScriptRoot\_common.ps1"
# Each wrapper takes a volume number (or asks for one), runs a pipeline\*.py tool on that volume
# with the repo's .venv Python, and waits for a key before exiting so a double-clicked window
# stays open.

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $RepoRoot '.venv\Scripts\python.exe'

# Book text in tool output is UTF-8; the console default (cp1251/cp866) would garble it.
$env:PYTHONIOENCODING = 'utf-8'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

function Wait-Key {
    # Only pause in an interactive console window. When run from another program, a pipe or
    # with redirected input/output (or with $env:NO_WAIT set), exit straight away instead of
    # blocking on a key press nobody can give.
    $redirected = $false
    try { $redirected = [Console]::IsInputRedirected -or [Console]::IsOutputRedirected } catch {}
    if ($env:NO_WAIT -or $redirected -or -not [Environment]::UserInteractive) { return }
    Write-Host 'Press any key to exit...'
    try { $null = $Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown') } catch {}
}

# Header printed first, so the window says what the script is about to do before any prompt.
function Write-Title([string]$Title, [string]$Description) {
    Write-Host "=== $Title ===" -ForegroundColor Cyan
    Write-Host $Description
    Write-Host ''
}

# One labelled line of what is about to happen, e.g. "  Source:  C:\...\src".
function Write-Info([string]$Label, [string]$Value) {
    Write-Host ("  {0,-8} {1}" -f "${Label}:", $Value)
}

# A step about to start, e.g. "Running build_epub.py ...".
function Write-Step([string]$Message) {
    Write-Host ''
    Write-Host $Message -ForegroundColor Cyan
}

function Stop-WithError([string]$msg, [int]$code = 1) {
    Write-Host "ERROR: $msg" -ForegroundColor Red
    Wait-Key
    exit $code
}

# Ask for the volume if not given, validate it, and return the paths of that volume.
function Get-Volume([string]$Volume, [string]$Verb = 'process') {
    if (-not $Volume) {
        $Volume = Read-Host "Which volume to $Verb? (number)"
    }
    $Volume = "$Volume".Trim()
    if ($Volume -notmatch '^\d+$') {
        Stop-WithError "Volume must be a number, got '$Volume'."
    }
    $n = [int]$Volume
    $dir = Join-Path $RepoRoot "lovecraft-selected-letters-$n"
    if (-not (Test-Path $dir)) { Stop-WithError "Not found: $dir" }
    if (-not (Test-Path $Python)) {
        Stop-WithError "Python venv not found: $Python`nCreate it: python -m venv .venv; .venv\Scripts\python -m pip install pymupdf pillow"
    }
    Write-Info 'Volume' "$n ($dir)"
    [pscustomobject]@{
        N     = $n
        Dir   = $dir
        Src   = Join-Path $dir 'src'
        Order = Join-Path $dir 'epub_files.txt'
        Epub  = Join-Path $dir "lovecraft_selected_letters_$n.epub"
        Release = Join-Path $dir 'release.toml'
        Build   = Join-Path $dir 'build'
    }
}

function Assert-Exists([string[]]$Paths) {
    foreach ($p in $Paths) {
        if (-not (Test-Path $p)) { Stop-WithError "Not found: $p" }
    }
}

# Run pipeline\<Tool> with the venv Python in isolated mode; stop on a non-zero exit code.
function Invoke-PipelineTool([string]$Tool, [string[]]$ToolArgs) {
    $script = Join-Path $RepoRoot "pipeline\$Tool"
    Write-Step "Running pipeline\$Tool ..."
    & $Python -I $script @ToolArgs
    if ($LASTEXITCODE -ne 0) {
        Stop-WithError "$Tool failed (exit code $LASTEXITCODE)." $LASTEXITCODE
    }
}
