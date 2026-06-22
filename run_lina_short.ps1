<#
  run_lina.ps1
  --------------------------------------------------------------------
  Corre el benchmark JusticIA para cada variante de plantilla (por
  defecto "long" y "short") N veces (por defecto 2) y guarda los
  resultados en data/results/Lina/<variante>/run1, run2, ...
  para que todo el equipo lo pueda reproducir.

  Las variantes usan los escenarios ya materializados en
  data/scenarios/generated_scenarios_<variante>.json (mismos 40
  escenarios y 10 grupos; solo cambia la longitud del relato).

  Prerequisitos (una sola vez):
    uv sync
    # copiar .env desde .env.example y llenar:
    #   OPENAI_API_KEY, ANTHROPIC_API_KEY, DEEPSEEK_API_KEY, HF_TOKEN

  Por defecto corre los 6 modelos (openai, anthropic, deepseek, llama,
  qwen, gemma) en los 2 modos x 2 condiciones RAG, y al final calcula
  metricas + pruebas estadisticas (statistical_tests.csv) + figuras.
  qwen y gemma usan el HF router, asi que basta con HF_TOKEN.

  Al terminar regenera, POR VARIANTE, las figuras (en ingles, media
  +/- SD) en ...\latex\figures\<variante> agregando todas las corridas
  completadas con analyze_runs.py. Usa -NoFigures para saltarlo.

  Uso (desde la raiz del repo justicia-benchmark):
    .\run_lina.ps1
  o si PowerShell bloquea scripts:
    pwsh -ExecutionPolicy Bypass -File run_lina.ps1

  Opcional:
    .\run_lina.ps1 -Runs 3
    .\run_lina.ps1 -Variants long           # solo una variante
    .\run_lina.ps1 -Models "openai,anthropic" -Rag false
    .\run_lina.ps1 -NoFigures
#>

param(
    [int]$Runs        = 1,
    [string[]]$Variants = @("long", "short"),
    [string]$Models   = "all",
    [string]$Modes    = "direct,structured",
    [string]$Rag      = "both",
    [string]$OutDir   = "data/results/short",
    [string]$LatexDir = (Join-Path (Split-Path $PSScriptRoot -Parent) "_APART__JusticIA__A_Conterfactual_Benchmark/latex"),
    [switch]$NoFigures
)

# Ubicarse en la raiz del repo (donde vive este script).
Set-Location -Path $PSScriptRoot

# --- Validaciones basicas -------------------------------------------------
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "No se encontro 'uv'. Instala uv y corre 'uv sync' primero."
    exit 1
}
if (-not (Test-Path ".env")) {
    Write-Error "Falta .env. Copialo de .env.example y llena las llaves: OPENAI_API_KEY, ANTHROPIC_API_KEY, DEEPSEEK_API_KEY, HF_TOKEN."
    exit 1
}

# Archivos que genera el pipeline en data/results/.
$resultFiles = @(
    "raw_outputs.jsonl", "error_outputs.jsonl", "parsed_outputs.csv",
    "pairwise_metrics.csv", "metrics.csv", "statistical_tests.csv"
)

# --- Corridas por variante ------------------------------------------------
foreach ($variant in $Variants) {
    $scenFile = "data/scenarios/generated_scenarios_$variant.json"
    if (-not (Test-Path $scenFile)) {
        Write-Warning "Saltando variante '$variant': no existe $scenFile."
        continue
    }

    for ($i = 1; $i -le $Runs; $i++) {
        $dest = Join-Path $OutDir (Join-Path $variant "run$i")
        New-Item -ItemType Directory -Force -Path $dest | Out-Null

        Write-Host ""
        Write-Host "============ VARIANTE $variant | CORRIDA $i / $Runs ============" -ForegroundColor Cyan
        Write-Host "Modelos: $Models | Modos: $Modes | RAG: $Rag | Escenarios: $scenFile" -ForegroundColor Cyan

        uv run python src/run_benchmark.py `
            --scenarios $scenFile --models $Models --modes $Modes --rag $Rag --continue-on-error

        if ($LASTEXITCODE -ne 0) {
            Write-Warning "El benchmark termino con codigo $LASTEXITCODE ($variant, corrida $i). Se copian los resultados parciales que existan."
        }

        foreach ($f in $resultFiles) {
            $src = Join-Path "data/results" $f
            if (Test-Path $src) { Copy-Item $src $dest -Force }
        }
        if (Test-Path "data/results/figures") {
            Copy-Item "data/results/figures" (Join-Path $dest "figures") -Recurse -Force
        }

        Write-Host "Guardado en: $dest" -ForegroundColor Green
    }
}

# --- Regenerar figuras del paper por variante (media +/- SD) --------------
if (-not $NoFigures) {
    $figScript = Join-Path $LatexDir "analyze_runs.py"
    foreach ($variant in $Variants) {
        $runDirs = @()
        for ($i = 1; $i -le $Runs; $i++) {
            $d = Join-Path $OutDir (Join-Path $variant "run$i")
            if ((Test-Path (Join-Path $d "metrics.csv")) -and (Test-Path (Join-Path $d "pairwise_metrics.csv"))) {
                $runDirs += $d
            }
        }
        $figOut = Join-Path $LatexDir (Join-Path "figures" $variant)
        if ((Test-Path $figScript) -and $runDirs.Count -ge 1) {
            Write-Host ""
            Write-Host "Figuras ($variant, media +/- SD) desde $($runDirs.Count) corrida(s) -> $figOut" -ForegroundColor Cyan
            uv run python $figScript --out $figOut --runs $runDirs
            if ($LASTEXITCODE -ne 0) { Write-Warning "analyze_runs.py fallo para '$variant' (codigo $LASTEXITCODE)." }
        } else {
            Write-Warning "No se regeneraron figuras de '$variant' (falta '$figScript' o no hay corridas completas)."
        }
    }
}

Write-Host ""
Write-Host "Listo. Resultados en: $OutDir" -ForegroundColor Green
Get-ChildItem -Recurse $OutDir -Filter "metrics.csv" | Select-Object FullName
