$py = "C:\Users\roman\AppData\Local\Programs\Python\Python312\python.exe"
if (-not (Test-Path $py)) { $py = "py" }
$cli = Join-Path $PSScriptRoot "voz_cli.py"

# 1) Parar el servidor de voz limpio (POST /salir)
& $py $cli salir | Out-Null

# 2) Matar el push-to-talk propio si estaba arrancado (push_to_talk.py)
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -like '*push_to_talk.py*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

# 3) Por si quedara algun voz_servidor.py colgado
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -like '*voz_servidor.py*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

Write-Host "[voz] Todo detenido: servidor y push-to-talk (si estaban arrancados)."
