param([Parameter(Mandatory = $true)][string]$Ruta)

# Reproductor nativo de Windows para MP3 (PresentationCore / WPF).
# Usa la salida por defecto de Windows y espera a que termine el audio.
Add-Type -AssemblyName PresentationCore
$player = New-Object System.Windows.Media.MediaPlayer
$player.Open([System.Uri]::new($Ruta))
$player.Play()

# El reproductor tarda un instante en abrir el archivo: empezamos a contar la
# duracion solo cuando NaturalDuration esta disponible y anadimos 1,5 s de
# margen para no cortar el ultimo segundo de la frase.
$reloj = [System.Diagnostics.Stopwatch]::StartNew()
$inicio = $null
$margen = [System.TimeSpan]::FromSeconds(1.5)
while ($reloj.Elapsed.TotalSeconds -lt 40) {
    Start-Sleep -Milliseconds 100
    if ($player.NaturalDuration.HasTimeSpan) {
        if ($null -eq $inicio) { $inicio = $reloj.Elapsed }
        $fin = $player.NaturalDuration.TimeSpan + $margen
        if (($reloj.Elapsed - $inicio) -ge $fin) { break }
    }
}
$player.Close()
