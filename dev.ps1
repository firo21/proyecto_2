# Servidor de desarrollo con recarga automatica.
Set-Location $PSScriptRoot
& .\.venv\Scripts\python.exe -m uvicorn src.main:app --reload
