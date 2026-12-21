$Root = $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    Write-Host "Virtual environment not found at .venv\Scripts\python.exe" -ForegroundColor Red
    exit 1
}

try {
    Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 2 | Out-Null
    Write-Host "[OK] Ollama is running." -ForegroundColor Green
} catch {
    Write-Host "[WARN] Ollama is not reachable on localhost:11434. Please open the Ollama app." -ForegroundColor Yellow
}

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root'; & '$Python' -m uvicorn backend.app.main:app --reload"

Start-Sleep -Seconds 2

Write-Host "Starting Streamlit Command Center on http://localhost:8501 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root'; & '$Python' -m streamlit run frontend/app.py"