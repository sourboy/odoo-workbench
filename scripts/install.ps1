# Instalador en un solo comando para Odoo Workbench (Windows PowerShell).
# Uso:
#   irm https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.ps1 | iex
#   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.ps1))) -Full
param(
    [switch]$Full,
    [switch]$Ssh,
    [string]$Ref = "main",
    [switch]$LinkAgents,
    [switch]$Uninstall
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoSlug = "sourboy/odoo-workbench"
$PkgName = "odoo-dev-toolkit"
$InstallRoot = Join-Path $env:LOCALAPPDATA "odoo-workbench"
$VenvDir = Join-Path $InstallRoot "venv"
$ScriptsDir = Join-Path $VenvDir "Scripts"

function Write-Info([string]$Msg) {
    Write-Host "[odoo-workbench] $Msg" -ForegroundColor Magenta
}

if ($Uninstall) {
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        & uv tool uninstall $PkgName 2>$null
    }
    if (Get-Command pipx -ErrorAction SilentlyContinue) {
        & pipx uninstall $PkgName 2>$null
    }
    if (Test-Path $InstallRoot) {
        Remove-Item -Recurse -Force $InstallRoot
    }
    Write-Info "Odoo Workbench desinstalado limpiamente."
    exit 0
}

$RepoUrl = if ($Ssh) {
    "git+ssh://git@github.com/$RepoSlug.git@$Ref"
} else {
    "git+https://github.com/$RepoSlug.git@$Ref"
}

$Spec = if ($Full) {
    "${PkgName}[mcp,lab] @ $RepoUrl"
} else {
    $RepoUrl
}

if (Get-Command uv -ErrorAction SilentlyContinue) {
    Write-Info "Instalando con uv tool ($Spec)..."
    & uv tool install --upgrade --force $Spec
} elseif (Get-Command pipx -ErrorAction SilentlyContinue) {
    Write-Info "Instalando con pipx ($Spec)..."
    & pipx install --force $Spec
} else {
    $Py = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } elseif (Get-Command python -ErrorAction SilentlyContinue) { "python" } else { "" }
    if (-not $Py) {
        throw "Necesitas Python 3.10+ o uv (https://docs.astral.sh/uv/) para instalar Odoo Workbench."
    }
    Write-Info "Creando entorno aislado en $VenvDir..."
    New-Item -ItemType Directory -Force -Path $InstallRoot | Out-Null
    & $Py -m venv $VenvDir
    $VenvPy = Join-Path $ScriptsDir "python.exe"
    & $VenvPy -m pip install --quiet --upgrade pip
    & $VenvPy -m pip install --upgrade $Spec

    $UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (-not $UserPath) { $UserPath = "" }
    if ($UserPath.Split(";") -notcontains $ScriptsDir) {
        [Environment]::SetEnvironmentVariable("Path", "$ScriptsDir;$UserPath", "User")
        $env:Path = "$ScriptsDir;$env:Path"
        Write-Info "Se agregó $ScriptsDir a tu PATH de usuario."
    }
}

$Cmd = Get-Command odoo-workbench -ErrorAction SilentlyContinue
if ($Cmd) {
    $Ver = & odoo-workbench --version
    Write-Info "Instalado: $Ver"
    if ($LinkAgents) {
        Write-Info "Instalando skill breve en asistentes IA detectados..."
        & odoo-workbench install --detected --yes
    }
    Write-Info "Listo. Ejecuta 'odoo-workbench' para abrir el centro de trabajo."
} else {
    Write-Warning "Abre una nueva terminal de PowerShell y ejecuta 'odoo-workbench --version'."
}
