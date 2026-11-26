<#
.SYNOPSIS
    Build the EPUB for one volume of Lovecraft, Selected Letters.

.DESCRIPTION
    Deletes lovecraft-selected-letters-<N>\lovecraft_selected_letters_<N>.epub and rebuilds it
    from that volume's src\ folder, in epub_files.txt order (via pipeline\build_epub.py).
    Without an argument, the script asks for the volume number.

.EXAMPLE
    .\build.ps1 1
.EXAMPLE
    .\build.ps1
#>
param(
    [Parameter(Position = 0)]
    [string]$Volume
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot

function Wait-Key {
    Write-Host 'Press any key to exit...'
    # ReadKey throws when there is no interactive console (e.g. input redirected); just skip then.
    try { $null = $Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown') } catch {}
}

function Fail([string]$msg, [int]$code = 1) {
    Write-Host "ERROR: $msg" -ForegroundColor Red
    Wait-Key
    exit $code
}

# Unexpected errors (e.g. the old epub is locked because it is open in Sigil) also wait for a key.
trap {
    Write-Host "ERROR: $_" -ForegroundColor Red
    Wait-Key
    exit 1
}

if (-not $Volume) {
    $Volume = Read-Host 'Which volume to build? (number)'
}
$Volume = $Volume.Trim()
if ($Volume -notmatch '^\d+$') {
    Fail "Volume must be a number, got '$Volume'."
}
$n = [int]$Volume

$volDir = Join-Path $root "lovecraft-selected-letters-$n"
$srcDir = Join-Path $volDir 'src'
$order  = Join-Path $volDir 'epub_files.txt'
$epub   = Join-Path $volDir "lovecraft_selected_letters_$n.epub"
$python = Join-Path $root '.venv\Scripts\python.exe'
$builder = Join-Path $root 'pipeline\build_epub.py'

foreach ($p in @($volDir, $srcDir, $order)) {
    if (-not (Test-Path $p)) {
        Fail "Not found: $p"
    }
}
if (-not (Test-Path $python)) {
    Fail "Python venv not found: $python`nCreate it: python -m venv .venv; .venv\Scripts\python -m pip install pymupdf"
}

if (Test-Path $epub) {
    Remove-Item -LiteralPath $epub -Force
    Write-Host "Removed old $epub"
}

& $python -I $builder $srcDir $epub --order $order
if ($LASTEXITCODE -ne 0) {
    Fail "Build failed (exit code $LASTEXITCODE)." $LASTEXITCODE
}
Write-Host ("Done: {0} ({1:N0} KB)" -f $epub, ((Get-Item $epub).Length / 1KB))
Wait-Key
