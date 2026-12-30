# Windows Toast Bildirimi - Borsa Ajan Sistemi
# Gunluk 2 tweet hazirligini ve HEDEF bildirimlerini bildirir.

param(
    [string]$KazanmaOrani = "",
    [int]$TutanSayisi = 0,
    [int]$TutmayanSayisi = 0,
    [string]$SonucMetni = "",
    [string]$HedefBildirimi = ""
)

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

# Bildirim metni olustur
$metin = "Gunluk 2 tweetiniz hazirlandi.`n`n"
$metin += "Tweet 1: Dusuk riskli hisse analizi (3 yillik trend)`n"
$metin += "Tweet 2: Temettu getirisi analizi`n`n"

# HEDEF BILDIRIMLERI (en onemli - en ustte)
if ($HedefBildirimi -ne "") {
    $metin += "=== HEDEF YAKALANDI ===`n"
    $metin += "$HedefBildirimi`n`n"
}

# Gerceklestirme sonucu ekle
if ($TutanSayisi -gt 0 -or $TutmayanSayisi -gt 0) {
    $metin += "--- ONCEKI TAHMINLER ---`n"
    if ($TutanSayisi -gt 0) {
        $metin += "TUTAN: $TutanSayisi tahmin`n"
    }
    if ($TutmayanSayisi -gt 0) {
        $metin += "TUTMAYAN: $TutmayanSayisi tahmin`n"
    }
    if ($KazanmaOrani -ne "") {
        $metin += "Kazanma Orani: %$KazanmaOrani`n"
    }
    $metin += "`n"
}

if ($SonucMetni -ne "") {
    $metin += "$SonucMetni`n`n"
}

$metin += "Dosyalar: x_paylasim klasorunde`n"
$metin += "Dashboard: data/dashboard/dashboard.html"

# Baslik - hedef varsa farkli baslik
$baslik = "Borsa Ajan Sistemi - Gunluk Rapor Hazir"
if ($HedefBildirimi -ne "") {
    $baslik = "Borsa Ajan Sistemi - HEDEF YAKALANDI!"
}

# Bildirim ikonu
$bildirim = New-Object System.Windows.Forms.NotifyIcon
if ($HedefBildirimi -ne "") {
    $bildirim.Icon = [System.Drawing.SystemIcons]::Warning
} else {
    $bildirim.Icon = [System.Drawing.SystemIcons]::Information
}
$bildirim.BalloonTitle = $baslik
$bildirim.BalloonText = $metin
$bildirim.Visible = $true
$bildirim.ShowBalloonTip(25000)

Start-Sleep -Seconds 25
$bildirim.Dispose()
