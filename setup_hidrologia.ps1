
$ErrorActionPreference = "Stop"

# La raiz es la carpeta donde vive este script
$RAIZ = $PSScriptRoot
if ([string]::IsNullOrEmpty($RAIZ)) {
    $RAIZ = (Get-Location).Path
}
$RAIZ_ESPERADA = "C:\Users\juann1\Documents\hidrologia"

Write-Host "=================================================="
Write-Host "  PASO 0/5: Verificar raiz"
Write-Host "=================================================="
Write-Host "  Raiz del script : $RAIZ"
Write-Host "  Raiz esperada   : $RAIZ_ESPERADA"
if ($RAIZ -ne $RAIZ_ESPERADA) {
    Write-Host "  AVISO: la raiz no coincide con la esperada." -ForegroundColor Yellow
    Write-Host "  El script continuara usando la raiz del script." -ForegroundColor Yellow
} else {
    Write-Host "  OK: raiz correcta." -ForegroundColor Green
}
Set-Location -LiteralPath $RAIZ

Write-Host ""
Write-Host "=================================================="
Write-Host "  PASO 1/5: Crear estructura de carpetas"
Write-Host "=================================================="
$carpetas = @(
    "config",
    "data\raw\sentinel2",
    "data\raw\landsat",
    "data\raw\dem",
    "data\raw\metadatos",
    "data\interim\reflectancia",
    "data\interim\indices",
    "data\interim\mascaras",
    "data\processed\vectores",
    "data\processed\topografia",
    "data\processed\reportes",
    "src\io",
    "src\preprocess",
    "src\indices",
    "src\terrain",
    "src\vectorize",
    "src\db",
    "src\viz",
    "sql\queries",
    "notebooks",
    "scripts",
    "tests"
)
foreach ($c in $carpetas) {
    New-Item -ItemType Directory -Path (Join-Path $RAIZ $c) -Force | Out-Null
}
Write-Host "  Carpetas creadas: $($carpetas.Count)"

Write-Host ""
Write-Host "=================================================="
Write-Host "  PASO 2/5: Crear archivos __init__.py"
Write-Host "=================================================="
$inits = @(
    "src\__init__.py",
    "src\io\__init__.py",
    "src\preprocess\__init__.py",
    "src\indices\__init__.py",
    "src\terrain\__init__.py",
    "src\vectorize\__init__.py",
    "src\db\__init__.py",
    "src\viz\__init__.py",
    "tests\__init__.py"
)
foreach ($f in $inits) {
    $p = Join-Path $RAIZ $f
    if (-not (Test-Path -LiteralPath $p)) {
        New-Item -ItemType File -Path $p -Force | Out-Null
    }
}
Write-Host "  __init__.py creados: $($inits.Count)"

Write-Host ""
Write-Host "=================================================="
Write-Host "  PASO 3/5: Crear archivos base (solo si no existen)"
Write-Host "=================================================="
$utf8 = [System.Text.UTF8Encoding]::new($false)

if (-not (Test-Path -LiteralPath (Join-Path $RAIZ "README.md"))) {
    New-Item -ItemType File -Path (Join-Path $RAIZ "README.md") -Force | Out-Null
}

if (-not (Test-Path -LiteralPath (Join-Path $RAIZ ".gitignore"))) {
    $gitignore = @"
# Entornos virtuales (VS Code / py -3.14 -m venv ...)
.hidrologia_1/
.venv/
venv/

# Python
__pycache__/
*.pyc
*.pyo
.ipynb_checkpoints/

# Datos (no versionar, son grandes o descargables)
data/raw/
data/interim/
data/processed/

# VS Code (opcional: quitar si quieres compartir settings)
.vscode/

# Secretos y logs
.env
*.log
"@
    [System.IO.File]::WriteAllText((Join-Path $RAIZ ".gitignore"), $gitignore, $utf8)
    Write-Host "  .gitignore escrito (UTF-8 sin BOM)."
}

if (-not (Test-Path -LiteralPath (Join-Path $RAIZ "requirements.txt"))) {
    $req = @"
numpy
requests
tifffile
matplotlib
"@
    [System.IO.File]::WriteAllText((Join-Path $RAIZ "requirements.txt"), $req, $utf8)
    Write-Host "  requirements.txt escrito."
}

$vacios = @(
    "config\settings.yaml",
    "config\bandas.yaml",
    "sql\00_extensions.sql",
    "sql\01_schema.sql",
    "sql\02_indexes.sql"
)
foreach ($f in $vacios) {
    $p = Join-Path $RAIZ $f
    if (-not (Test-Path -LiteralPath $p)) {
        New-Item -ItemType File -Path $p -Force | Out-Null
    }
}
Write-Host "  Archivos vacios de configuracion y SQL listos."

Write-Host ""
Write-Host "=================================================="
Write-Host "  PASO 4/5: Verificacion"
Write-Host "=================================================="
Write-Host "  Contenido de la raiz:"
Get-ChildItem -LiteralPath $RAIZ -Force | Select-Object Mode, Name | Format-Table -AutoSize

Write-Host "  Chequeo de rutas clave:"
$checks = @(
    ".gitignore",
    "requirements.txt",
    "src\io\__init__.py",
    "src\indices\__init__.py",
    "sql\00_extensions.sql",
    "config\settings.yaml"
)
foreach ($f in $checks) {
    $p = Join-Path $RAIZ $f
    if (Test-Path -LiteralPath $p) {
        Write-Host "    OK    $f" -ForegroundColor Green
    } else {
        Write-Host "    FALTA $f" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "  Sin BOM en .gitignore (debe imprimir False):"
(Get-Content (Join-Path $RAIZ ".gitignore") -Encoding Byte -TotalCount 3) -join ',' -eq '239,187,191'

Write-Host ""
Write-Host "=================================================="
Write-Host "  PASO 5/5: Siguiente paso (crear venv en VS Code)"
Write-Host "=================================================="
Write-Host "  El script NO creo entorno virtual. Crealo tu:"
Write-Host ""
Write-Host "    1) Ctrl+Shift+P -> Python: Create Environment..."
Write-Host "         -> Venv -> Python 3.14"
Write-Host "         -> nombre sugerido: .hidrologia_1"
Write-Host ""
Write-Host "    2) O en la terminal PowerShell:"
Write-Host "         py -3.14 -m venv .hidrologia_1"
Write-Host "         .\.hidrologia_1\Scripts\Activate.ps1"
Write-Host "         python -m pip install --upgrade pip"
Write-Host "         pip install -r requirements.txt"
Write-Host "         pip freeze > data\processed\reportes\pip_freeze_inicial.txt"
Write-Host ""
Write-Host "Listo. Estructura creada en: $RAIZ"