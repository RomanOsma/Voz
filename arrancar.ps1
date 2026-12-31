$py = "C:\Users\roman\AppData\Local\Programs\Python\Python312\python.exe"
if (-not (Test-Path $py)) { $py = "py" }
$script = Join-Path $PSScriptRoot "voz_servidor.py"
$cli = Join-Path $PSScriptRoot "voz_cli.py"
$entrada = Join-Path $PSScriptRoot "entrada.json"

# 1) Servidor local de voz (127.0.0.1:17890)
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:17890/salud" -TimeoutSec 2 | Out-Null
    Write-Host "[voz] El servidor de voz ya estaba arrancado."
} catch {
    Start-Process -FilePath $py -ArgumentList "`"$script`"" -WindowStyle Hidden
    Start-Sleep -Seconds 2
    Write-Host "[voz] Servidor de voz arrancado en http://127.0.0.1:17890"
}

# 2) Entrada de voz propia (solo si entrada.json -> "modo": "propio")
if (Test-Path $entrada) {
    $cfg = Get-Content -Raw -Encoding UTF8 $entrada | ConvertFrom-Json
    if ($cfg.modo -eq "propio") {
        $proceso = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
            Where-Object { $_.CommandLine -like "*push_to_talk.py*" }
        if (-not $proceso) {
            Start-Process -FilePath $py -ArgumentList "`"$PSScriptRoot\push_to_talk.py`"" -WindowStyle Hidden
            Write-Host "[voz] Push-to-talk arrancado (tecla $($cfg.tecla))."
        } else {
            Write-Host "[voz] Push-to-talk ya estaba arrancado."
        }
    } else {
        Write-Host "[voz] Entrada en modo '$($cfg.modo)': usas hex (push-to-talk no arrancado)."
    }
}

# 3) Estado final
& $py $cli estado
