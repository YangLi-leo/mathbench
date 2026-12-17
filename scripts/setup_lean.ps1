$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$root = Split-Path -Parent $PSScriptRoot
$leanDir = Join-Path $root 'lean'
$mathlibDir = Join-Path $leanDir 'mathlib4'
$elanBin = Join-Path $env:USERPROFILE '.elan\bin'
$mathlibRev = '9b397f5'

function Log($m) { "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m | Write-Host }

Log "root = $root"

# 1) elan (Lean toolchain manager) -------------------------------------------
if (-not (Test-Path (Join-Path $elanBin 'elan.exe'))) {
    Log 'downloading elan'
    $zip = Join-Path $env:TEMP 'elan-init.zip'
    Invoke-WebRequest -Uri 'https://github.com/leanprover/elan/releases/latest/download/elan-x86_64-pc-windows-msvc.zip' -OutFile $zip
    $ext = Join-Path $env:TEMP 'elan-init'
    if (Test-Path $ext) { Remove-Item $ext -Recurse -Force }
    Expand-Archive -Path $zip -DestinationPath $ext -Force
    Log 'installing elan (default toolchain leanprover/lean4:v4.34.0-rc1)'
    & (Join-Path $ext 'elan-init.exe') -y --default-toolchain 'leanprover/lean4:v4.34.0-rc1'
    if ($LASTEXITCODE -ne 0) { throw "elan-init failed with exit code $LASTEXITCODE" }
} else {
    Log 'elan already installed'
}
$env:Path = "$elanBin;$env:Path"
Log ("elan version: " + (& elan --version))
Log ("curl.exe: " + (Get-Command curl.exe -ErrorAction SilentlyContinue).Source)

# 2) mathlib4 at the pinned commit -------------------------------------------
if (-not (Test-Path (Join-Path $mathlibDir '.git'))) {
    New-Item -ItemType Directory -Force -Path $mathlibDir | Out-Null
    Push-Location $mathlibDir
    try {
        git init -q
        git remote add origin https://github.com/leanprover-community/mathlib4.git
        Log "fetching mathlib4 @ $mathlibRev (shallow)"
        git fetch --depth 1 origin $mathlibRev
        if ($LASTEXITCODE -ne 0) {
            Log 'shallow fetch by short sha failed; falling back to filtered clone'
            git remote set-url origin https://github.com/leanprover-community/mathlib4.git
            git fetch --filter=blob:none origin
            if ($LASTEXITCODE -ne 0) { throw 'git fetch failed' }
            git checkout -q $mathlibRev
        } else {
            git checkout -q FETCH_HEAD
        }
    } finally { Pop-Location }
} else {
    Log 'mathlib4 checkout already present'
}

$sha = (& git -C $mathlibDir rev-parse HEAD).Trim()
Log "mathlib HEAD = $sha"
$tc = (Get-Content (Join-Path $mathlibDir 'lean-toolchain') -Raw).Trim()
Log "mathlib lean-toolchain = $tc"

# 3) toolchain + prebuilt olean cache ----------------------------------------
Push-Location $mathlibDir
try {
    Log 'lake exe cache get (downloads several GB of prebuilt .olean files)'
    $sw = [Diagnostics.Stopwatch]::StartNew()
    & lake exe cache get
    $code = $LASTEXITCODE
    $sw.Stop()
    Log ("cache get exit=$code in {0:N1} min" -f $sw.Elapsed.TotalMinutes)
    if ($code -ne 0) { throw "lake exe cache get failed ($code)" }

    # 4) smoke test ------------------------------------------------------------
    $smoke = Join-Path $leanDir 'smoke.lean'
    $smokeText = @'
import Mathlib

theorem mb_smoke : 1 + 1 = 2 := by decide

#print axioms mb_smoke
'@
    # Lean rejects a UTF-8 BOM, so write the file without one.
    [System.IO.File]::WriteAllText($smoke, $smokeText, (New-Object System.Text.UTF8Encoding $false))

    Log 'smoke test: lake env lean smoke.lean'
    $sw2 = [Diagnostics.Stopwatch]::StartNew()
    $out = & lake env lean $smoke 2>&1
    $code2 = $LASTEXITCODE
    $sw2.Stop()
    Log ("smoke exit=$code2 in {0:N1}s" -f $sw2.Elapsed.TotalSeconds)
    $out | ForEach-Object { Log ("  " + $_) }
    if ($code2 -ne 0) { throw 'smoke test failed' }

    $info = @{
        mathlib_sha = $sha
        toolchain = $tc
        import_seconds = [math]::Round($sw2.Elapsed.TotalSeconds, 1)
        setup_finished = (Get-Date -Format o)
    }
    $info | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $leanDir 'lean_env.json') -Encoding UTF8
    Log 'SETUP_OK'
} finally { Pop-Location }
