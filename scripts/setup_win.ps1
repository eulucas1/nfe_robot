<# 
Setup inicial no Windows 10 (executar no PowerShell como Administrador):
- Verifica Python/Pip/Pipenv
- Instala dependências do projeto
- (Opcional) Instala Tesseract via winget
- Lembra sobre Google Cloud SDK e Docker Desktop
#>

Write-Host "=== nfe_robot | Setup Windows 10 ==="

# Python
python --version
if ($LASTEXITCODE -ne 0) {
  Write-Host "❌ Python não encontrado. Instale Python 3.11 em https://www.python.org/downloads/windows/ e marque 'Add to PATH'."
  exit 1
}

# Pip upgrade e pipenv
python -m pip install --upgrade pip
python -m pip install pipenv

# Dependências do projeto
pipenv --python 3.11
pipenv install -r requirements.txt

Write-Host "✔ Dependências instaladas no ambiente Pipenv."

# Tesseract (opcional, se não instalado)
$tess = (Get-Command tesseract.exe -ErrorAction SilentlyContinue)
if (-not $tess) {
  Write-Host "ℹ Tesseract não encontrado. Tentando instalar via winget..."
  winget install --id UB-Mannheim.TesseractOCR -e --accept-package-agreements --accept-source-agreements
} else {
  Write-Host "✔ Tesseract encontrado."
}

Write-Host "⚠ Lembretes manuais:"
Write-Host " - Instale o Google Cloud SDK: https://cloud.google.com/sdk/docs/install"
Write-Host " - Instale Docker Desktop (requer WSL2): https://docs.docker.com/desktop/install/windows-install/"
Write-Host " - Copie .env.example para .env e configure variáveis."
Write-Host " - Crie/baixe a credencial do Service Account e aponte em GOOGLE_APPLICATION_CREDENTIALS."
