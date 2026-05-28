$ErrorActionPreference = "Stop"

$SourceDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$TargetDir = Join-Path $HOME ".claude\skills\generate-similar-exam"
$TargetParent = Split-Path -Parent $TargetDir

New-Item -ItemType Directory -Force -Path $TargetParent | Out-Null

if (Test-Path $TargetDir) {
    $BackupDir = "$TargetDir.backup.$(Get-Date -Format yyyyMMddHHmmss)"
    Move-Item -Path $TargetDir -Destination $BackupDir
    Write-Host "Existing skill backed up to: $BackupDir"
}

New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
Copy-Item -Path (Join-Path $SourceDir "SKILL.md") -Destination $TargetDir -Force
Copy-Item -Path (Join-Path $SourceDir "templates") -Destination $TargetDir -Recurse -Force
Copy-Item -Path (Join-Path $SourceDir "scripts") -Destination $TargetDir -Recurse -Force
Copy-Item -Path (Join-Path $SourceDir "package.json") -Destination $TargetDir -Force

$PackageLock = Join-Path $SourceDir "package-lock.json"
if (Test-Path $PackageLock) {
    Copy-Item -Path $PackageLock -Destination $TargetDir -Force
}

if (Get-Command npm -ErrorAction SilentlyContinue) {
    Push-Location $TargetDir
    npm install
    Pop-Location
} else {
    Write-Host "npm was not found. Install Node.js/npm, then run: cd $TargetDir; npm install"
}

Write-Host "Installed generate-similar-exam skill to: $TargetDir"
Write-Host "Restart opencode for the skill to take effect."
