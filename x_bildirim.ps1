# X Inceleme Botu - Windows Toast Bildirimi
# Yeni paylasim tespit edildiginde veya hata bulundugunda calisir.

param(
    [string]$Baslik = "X Inceleme Botu - @koraygetiri",
    [string]$Metin = ""
)

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

if ($Metin -eq "") {
    $Metin = "Yeni paylasim kontrol edildi."
}

$bildirim = New-Object System.Windows.Forms.NotifyIcon

# Icerikte hata varsa uyari ikonu, degilse bilgi ikonu
if ($Metin -match "hata|HATA|bug") {
    $bildirim.Icon = [System.Drawing.SystemIcons]::Warning
} else {
    $bildirim.Icon = [System.Drawing.SystemIcons]::Information
}

$bildirim.BalloonTitle = $Baslik
$bildirim.BalloonText = $Metin
$bildirim.Visible = $true
$bildirim.ShowBalloonTip(20000)

Start-Sleep -Seconds 20
$bildirim.Dispose()
