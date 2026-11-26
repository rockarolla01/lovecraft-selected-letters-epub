<#
.SYNOPSIS
    Unpack a (Sigil-edited) EPUB back into one volume's src\ folder (pipeline\extract_epub.py).

.DESCRIPTION
    REPLACES lovecraft-selected-letters-<N>\src\ with the contents of
    lovecraft-selected-letters-<N>\lovecraft_selected_letters_<N>.epub (or -Epub). Shows any
    uncommitted git changes in src\ (they would be lost) and asks for confirmation unless -Force
    is given. Review the result with git diff / git status afterwards. Without a volume
    argument, the script asks for one.

.EXAMPLE
    .\scripts\extract_epub.ps1 1
.EXAMPLE
    .\scripts\extract_epub.ps1 1 -Epub C:\Users\me\Desktop\edited.epub -Force
#>
param(
    [Parameter(Position = 0)]
    [string]$Volume,
    [string]$Epub,
    [switch]$Force
)

. "$PSScriptRoot\_common.ps1"

trap {
    Write-Host "ERROR: $_" -ForegroundColor Red
    Wait-Key
    exit 1
}

Write-Title 'Extract EPUB into src\' 'Unpacks an .epub (e.g. one saved by Sigil) into a volume''s src\ folder, REPLACING its current contents.'

$v = Get-Volume $Volume 'extract'
if (-not $Epub) { $Epub = $v.Epub }
Assert-Exists $Epub
Write-Info 'EPUB' $Epub
Write-Info 'Target' "$($v.Src) (will be replaced)"
Write-Host ''

if (-not $Force) {
    $dirty = $null
    if (Get-Command git -ErrorAction SilentlyContinue) {
        $dirty = git -C $RepoRoot status --porcelain -- $v.Src
    }
    if ($dirty) {
        Write-Host "Uncommitted changes in $($v.Src) (they will be overwritten):" -ForegroundColor Yellow
        $dirty | ForEach-Object { Write-Host "  $_" }
    }
    Write-Host "This replaces $($v.Src) with the contents of $Epub."
    $answer = Read-Host 'Continue? [y/N]'
    if ($answer -notmatch '^(y|yes)$') {
        Write-Host 'Cancelled, nothing changed.'
        Wait-Key
        exit 0
    }
}

Invoke-PipelineTool 'extract_epub.py' @($Epub, $v.Src)
Write-Host 'Done. Review the changes with: git status; git diff'
Wait-Key
