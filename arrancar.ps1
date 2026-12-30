$py = "C:\Users\roman\AppData\Local\Programs\Python\Python312\python.exe"
if (-not (Test-Path $py)) { $py = "py" }
$script = Join-Path $PSScriptRoot "voz_servidor.py"
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:17890/salud" -TimeoutSec 2 | Out-Null
    Write-Host "El servidor de voz ya estaba arrancado."
} catch {
    Start-Process -FilePath $py -ArgumentList "`"$script`"" -WindowStyle Hidden
    Start-Sleep -Seconds 2
    Write-Host "Servidor de voz arrancado en http://127.0.0.1:17890"
}
