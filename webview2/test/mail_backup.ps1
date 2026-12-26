# اختبار النسخة بالبريد (ويندوز 10/11) مقابل smtpd.py — يعمل بـ pwsh
$ErrorActionPreference='Stop'
$src=[IO.File]::ReadAllText((Join-Path $PSScriptRoot '../DalalaRestaurant.ps1'))
function cut1($from,$to){ $a=$src.IndexOf($from);$b=$src.IndexOf($to,$a); if($a -lt 0 -or $b -lt 0){throw "block $from"}; $src.Substring($a,$b-$a) }
$global:DataDir='/tmp/mbr';Remove-Item -Recurse -Force $DataDir -ErrorAction SilentlyContinue;New-Item -ItemType Directory -Force $DataDir|Out-Null
function global:Write-AppError($a,$b){ Write-Host "ERR $a $b" }
Invoke-Expression (cut1 'function global:Get-BackupDir' '# ===================== نسخة احتياطية يومية بالبريد')
$mail=cut1 '# ===================== نسخة احتياطية يومية بالبريد' '# ===================== الطباعة المباشرة'
$mail=$mail -replace "@\('System.Security.dll'\)","@('System.Net.Primitives','System.Net.Sockets','System.Net.Security','System.Security.Cryptography','System.Security.Cryptography.ProtectedData','System.Collections','System.Linq','System.Console','System.Runtime','System.Text.Encoding.Extensions','System.Memory','System.IO.Compression','System.Threading','System.Threading.Thread')"
$mail=$mail -replace 'TimeZone\.CurrentTimeZone\.GetUtcOffset','TimeZoneInfo.Local.GetUtcOffset'
Invoke-Expression $mail
$n=0;$bad=0;function chk($t,$c){ $script:n++; if($c){"PASS $t"}else{$script:bad++;"FAIL $t"} }
function wait1{ Start-Sleep -Milliseconds 200; 1..600|%{ if([DalalaMail.BackupSender]::Busy){Start-Sleep -Milliseconds 100} } }
$json='{"settings":{"name":"مطعم"},"products":['+((1..5000|%{ '{"i":'+$_+'}' }) -join ',')+']}'
chk 'غير مفعّل' (-not (Get-MailBackupInfo).on)
chk 'بريد خاطئ يُرفض' ((Set-MailBackup @{user='abc';pass='x'}).fail)
chk 'بلا نسخة: رسالة' ((Set-MailBackup @{user='u@x.com';pass='good';host='127.0.0.1';port='2525';store='مطعم دلالة'}).fail -match 'لا توجد نسخة')
Remove-Item /tmp/last.eml -ErrorAction SilentlyContinue
chk 'حفظ نسخة تلقائية' (Save-Backup 'auto-2026-01-01' $json); wait1
$i=Get-MailBackupInfo; chk 'أُرسلت مع النسخ التلقائي' ($i.last -and -not $i.error)
$eml=[IO.File]::ReadAllText('/tmp/last.eml'); $att=(($eml -split 'Content-Disposition: attachment')[1] -split "`r`n`r`n")[1]; $att=($att -split "`r`n--")[0]
$ms=[IO.MemoryStream]::new([Convert]::FromBase64String(($att -replace '\s','')));$gz=[IO.Compression.GZipStream]::new($ms,[IO.Compression.CompressionMode]::Decompress);$out=[IO.StreamReader]::new($gz).ReadToEnd()
chk 'المرفق يطابق الأصل بعد فك الضغط' ($out -eq $json)
Remove-Item /tmp/last.eml; [void](Save-Backup 'auto-2026-01-01' $json); wait1; chk 'مرة واحدة في اليوم' (-not (Test-Path /tmp/last.eml))
chk 'كلمة المرور ليست نصاً صريحاً' (-not ([IO.File]::ReadAllText("$DataDir/mail-backup.ini") -match 'pass=good'))
[void](Set-MailBackup @{user='u@x.com';pass='wrong';host='127.0.0.1';port='2525'}); wait1; chk 'كلمة مرور خاطئة: رسالة' ((Get-MailBackupInfo).error -match 'تسجيل الدخول')
[void](Set-MailBackup @{user='u@x.com';pass='good';host='127.0.0.1';port='2525'}); wait1; chk 'تعود تعمل بعد التصحيح' ((Get-MailBackupInfo).last)
chk 'الإيقاف' (-not (Remove-MailBackup).on)
"$($n-$bad) pass $bad fail"
