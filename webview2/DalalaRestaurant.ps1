$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Web.Extensions
[Windows.Forms.Application]::EnableVisualStyles()

$global:AppRoot   = $PSScriptRoot
$global:AppTitle  = 'منظومة دلالة للمطاعم والمقاهي'
$global:DataDir   = Join-Path $env:LOCALAPPDATA 'DalalaRestaurant'
$global:LogPath   = Join-Path $global:DataDir 'logs\last-error.txt'
$global:UiPort    = 47631
$global:UiFont    = 'Segoe UI'
$global:Ser       = [Web.Script.Serialization.JavaScriptSerializer]::new()
$global:Ser.MaxJsonLength = [int]::MaxValue
$global:NetSrv = $null; $global:UiSrv = $null; $global:NetErr = ''; $global:LastSaved = ''

function global:Write-AppError([string]$Title, [string]$Details) {
    try {
        New-Item -ItemType Directory -Force -Path (Split-Path $global:LogPath) | Out-Null
        [IO.File]::AppendAllText($global:LogPath, ('[' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '] ' + $Title + [Environment]::NewLine + $Details + [Environment]::NewLine), [Text.Encoding]::UTF8)
    } catch {}
}

# ===================== الحماية: ملفات سليمة + تفعيل مرتبط بالجهاز =====================
function global:Load-Libraries {
    foreach ($n in @('DalalaLicense.dll', 'DalalaCore.dll')) {
        $p = Join-Path $global:AppRoot $n
        if (-not (Test-Path -LiteralPath $p)) { throw ('ملف مفقود: ' + $n + ' — أعد تثبيت المنظومة.') }
        Add-Type -Path $p -ErrorAction Stop
    }
}
function global:Test-LicenseFiles {
    $problem = ''
    $ok = [DalalaRestaurantLicense.Guard]::VerifyFiles($global:AppRoot, [ref]$problem)
    return [PSCustomObject]@{ ok = [bool]$ok; problem = [string]$problem }
}
function global:Show-ActivationDialog {
    $machine = [DalalaRestaurantLicense.Guard]::MachineCode()
    $f = [Windows.Forms.Form]::new()
    $f.Text = 'تفعيل ' + $global:AppTitle; $f.RightToLeft = 'Yes'; $f.RightToLeftLayout = $true
    $f.StartPosition = 'CenterScreen'; $f.FormBorderStyle = 'FixedDialog'; $f.MaximizeBox = $false; $f.MinimizeBox = $false
    $f.ClientSize = [Drawing.Size]::new(620, 470); $f.Font = [Drawing.Font]::new($global:UiFont, 10)
    $iconPath = Join-Path $global:AppRoot 'Dalala.ico'; if (Test-Path -LiteralPath $iconPath) { try { $f.Icon = [Drawing.Icon]::new($iconPath) } catch {} }
    $title = [Windows.Forms.Label]::new(); $title.Text = 'هذه النسخة تحتاج إلى تفعيل'; $title.Font = [Drawing.Font]::new($global:UiFont, 15, [Drawing.FontStyle]::Bold)
    $title.ForeColor = [Drawing.Color]::FromArgb(194, 65, 12); $title.SetBounds(20, 14, 580, 36)
    $help = [Windows.Forms.Label]::new(); $help.SetBounds(20, 54, 580, 70)
    $help.Text = '1) أرسل "رمز الجهاز" الظاهر أدناه إلى مزوّد المنظومة.' + [Environment]::NewLine + '2) سيرسل لك "رقم التفعيل" الخاص بهذا الجهاز فقط.' + [Environment]::NewLine + '3) الصقه في الخانة أدناه واضغط "تفعيل".'
    $l1 = [Windows.Forms.Label]::new(); $l1.Text = 'رمز الجهاز'; $l1.SetBounds(20, 134, 200, 24)
    $tm = [Windows.Forms.TextBox]::new(); $tm.ReadOnly = $true; $tm.Text = $machine; $tm.RightToLeft = 'No'; $tm.TextAlign = 'Center'
    $tm.Font = [Drawing.Font]::new('Consolas', 16, [Drawing.FontStyle]::Bold); $tm.SetBounds(20, 160, 440, 36)
    $copy = [Windows.Forms.Button]::new(); $copy.Text = 'نسخ الرمز'; $copy.SetBounds(470, 160, 130, 36)
    $copy.Add_Click({ try { [Windows.Forms.Clipboard]::SetText($tm.Text) } catch {} }.GetNewClosure())
    $l2 = [Windows.Forms.Label]::new(); $l2.Text = 'رقم التفعيل'; $l2.SetBounds(20, 214, 200, 24)
    $ta = [Windows.Forms.TextBox]::new(); $ta.Multiline = $true; $ta.RightToLeft = 'No'; $ta.Font = [Drawing.Font]::new('Consolas', 11); $ta.SetBounds(20, 240, 580, 90)
    $msg = [Windows.Forms.Label]::new(); $msg.SetBounds(20, 340, 580, 44); $msg.ForeColor = [Drawing.Color]::FromArgb(185, 28, 28)
    $ok = [Windows.Forms.Button]::new(); $ok.Text = 'تفعيل'; $ok.SetBounds(470, 400, 130, 42); $ok.BackColor = [Drawing.Color]::FromArgb(234, 88, 12); $ok.ForeColor = [Drawing.Color]::White; $ok.FlatStyle = 'Flat'
    $paste = [Windows.Forms.Button]::new(); $paste.Text = 'لصق'; $paste.SetBounds(330, 400, 130, 42)
    $paste.Add_Click({ try { if ([Windows.Forms.Clipboard]::ContainsText()) { $ta.Text = [Windows.Forms.Clipboard]::GetText() } } catch {} }.GetNewClosure())
    $exit = [Windows.Forms.Button]::new(); $exit.Text = 'إغلاق'; $exit.SetBounds(20, 400, 130, 42); $exit.DialogResult = 'Cancel'
    $state = @{ done = $false }
    $ok.Add_Click({
        try {
            if ([DalalaRestaurantLicense.Guard]::Activate($ta.Text)) { $state.done = $true; $f.DialogResult = 'OK'; $f.Close() }
            else { $msg.Text = 'رقم التفعيل غير صحيح أو لا يخص هذا الجهاز. تأكد من نسخه كاملاً.' }
        } catch { $msg.Text = 'تعذر حفظ التفعيل: ' + $_.Exception.Message }
    }.GetNewClosure())
    $f.AcceptButton = $ok; $f.CancelButton = $exit
    $f.Controls.AddRange(@($title, $help, $l1, $tm, $copy, $l2, $ta, $msg, $paste, $exit, $ok))
    [void]$f.ShowDialog(); $f.Dispose()
    return [bool]$state.done
}
function global:Invoke-LicenseGate {
    try { Load-Libraries } catch { [Windows.Forms.MessageBox]::Show($_.Exception.Message, $global:AppTitle, 'OK', 'Error') | Out-Null; return $false }
    $chk = Test-LicenseFiles
    if (-not $chk.ok) {
        [Windows.Forms.MessageBox]::Show(('تم اكتشاف تعديل أو نقص في ملفات المنظومة، ولن تعمل حتى تُعاد من نسخة أصلية.' + [Environment]::NewLine + $chk.problem), $global:AppTitle, 'OK', 'Error') | Out-Null
        return $false
    }
    if ([DalalaRestaurantLicense.Guard]::IsActivated()) { return $true }
    return (Show-ActivationDialog)
}
function global:Start-LicenseWatch {
    # يعيد فحص التفعيل وسلامة الملفات كل 5 دقائق أثناء التشغيل
    $global:LicenseTimer = [Windows.Forms.Timer]::new(); $global:LicenseTimer.Interval = 300000
    $global:LicenseTimer.Add_Tick({
        try {
            $bad = ''
            if (-not [DalalaRestaurantLicense.Guard]::IsActivated()) { $bad = 'فُقد تفعيل المنظومة على هذا الجهاز.' }
            else { $c = Test-LicenseFiles; if (-not $c.ok) { $bad = 'تم اكتشاف تعديل في ملفات المنظومة: ' + $c.problem } }
            if ($bad) {
                $global:LicenseTimer.Stop()
                [Windows.Forms.MessageBox]::Show(($bad + [Environment]::NewLine + 'سيتم إغلاق المنظومة.'), $global:AppTitle, 'OK', 'Error') | Out-Null
                [Windows.Forms.Application]::Exit()
            }
        } catch {}
    })
    $global:LicenseTimer.Start()
}

# ===================== عدة أجهزة بقاعدة بيانات واحدة (الشبكة المحلية) =====================
function global:Get-NetFile { Join-Path $global:DataDir 'network.json' }
function global:Get-NetConfig {
    $c = @{ mode = 'local'; port = 47630; key = ''; host = '' }
    try {
        $o = $global:Ser.DeserializeObject([IO.File]::ReadAllText((Get-NetFile), [Text.Encoding]::UTF8))
        foreach ($k in @('mode', 'port', 'key', 'host')) { if ($o.ContainsKey($k) -and $null -ne $o[$k]) { $c[$k] = $o[$k] } }
    } catch {}
    if (@('local', 'host', 'client') -notcontains [string]$c.mode) { $c.mode = 'local' }
    $c.port = [int]$c.port
    return $c
}
function global:Save-NetConfig($c) {
    New-Item -ItemType Directory -Force -Path $global:DataDir | Out-Null
    [IO.File]::WriteAllText((Get-NetFile), $global:Ser.Serialize($c), [Text.UTF8Encoding]::new($false))
}
function global:Get-LanAddresses {
    # عناوين الشبكة الحقيقية أولًا (التي لها بوابة)، والوهمية (VMware / Hyper-V / VirtualBox / WSL) في الآخر
    $real = @(); $virt = @()
    try {
        foreach ($ni in [Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
            if ($ni.OperationalStatus -ne 'Up' -or $ni.NetworkInterfaceType -eq 'Loopback' -or $ni.NetworkInterfaceType -eq 'Tunnel') { continue }
            $ip = $ni.GetIPProperties()
            $isVirtual = (($ni.Name + ' ' + $ni.Description) -match 'VMware|VirtualBox|Hyper-V|vEthernet|Virtual|TAP|WSL|Bluetooth|Npcap|Loopback')
            $hasGw = (@($ip.GatewayAddresses | Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' -and $_.Address.ToString() -ne '0.0.0.0' }).Count -gt 0)
            foreach ($ua in $ip.UnicastAddresses) {
                if ($ua.Address.AddressFamily -ne 'InterNetwork') { continue }
                $a = $ua.Address.IPAddressToString; if ($a -like '169.254.*') { continue }
                if ($hasGw -and -not $isVirtual) { $real += $a } else { $virt += $a }
            }
        }
    } catch {}
    return @($real + $virt)
}
function global:Ensure-Firewall([int]$Port, [bool]$Force = $false) {
    # قاعدة جدار الحماية للمنفذ. المثبّت ينشئ «Dalala Restaurant <المنفذ>» للمنفذ الافتراضي؛ وإن لم توجد أي قاعدة
    # نطلب صلاحية المدير (UAC) مرة واحدة فقط لكل منفذ، ويُتذكَّر الرفض فلا تعود النافذة عند كل تشغيل.
    # يُمرَّر $Force عند تغيير إعدادات الشبكة لطلبها من جديد.
    try {
        $netsh = "$env:SystemRoot\System32\netsh.exe"
        foreach ($n in @(('Dalala Restaurant LAN ' + $Port), ('Dalala Restaurant ' + $Port))) {
            & $netsh advfirewall firewall show rule name="$n" | Out-Null
            if ($LASTEXITCODE -eq 0) { return }
        }
        $mark = Join-Path $global:DataDir ('fw-asked-' + $Port)
        if (-not $Force -and (Test-Path -LiteralPath $mark)) { return }
        try { [IO.File]::WriteAllText($mark, (Get-Date).ToString('s')) } catch {}
        $rule = 'Dalala Restaurant LAN ' + $Port
        Start-Process -FilePath $netsh -ArgumentList @('advfirewall', 'firewall', 'add', 'rule', "name=$rule", 'dir=in', 'action=allow', 'protocol=TCP', "localport=$Port", 'profile=any') -Verb RunAs -WindowStyle Hidden -Wait | Out-Null
    } catch {}
}
function global:Start-Servers($Net) {
    # الواجهة تُخدَّم من هذا الجهاز فقط (127.0.0.1)، وخادم قاعدة البيانات المشتركة يعمل في وضع «الجهاز الرئيسي» فقط
    $web = Join-Path $global:AppRoot 'web'
    if (-not (Test-Path -LiteralPath (Join-Path $web 'index.html'))) { throw ('ملف الواجهة غير موجود: ' + (Join-Path $web 'index.html')) }
    if ($Net.mode -eq 'host') {
        if (-not $Net.key) { $Net.key = [DalalaRestaurant.NetServer]::NewKey(); Save-NetConfig $Net }
        $dir = Join-Path $global:DataDir 'shared'
        Ensure-Firewall ([int]$Net.port)
        $global:NetSrv = [DalalaRestaurant.NetServer]::new([int]$Net.port, [string]$Net.key, $dir, $null)
        try { $global:NetSrv.WebRoot = (Join-Path $web 'waiter') } catch {}
        try { $global:NetSrv.QrRoot = (Join-Path $web 'qr') } catch {}
        try { $global:NetSrv.Listen(); Write-AppError 'net server' ('listening on port ' + $Net.port) } catch {
            Write-AppError 'net server FAILED' ($_ | Out-String)
            $global:NetErr = $_.Exception.Message
            [Windows.Forms.MessageBox]::Show(('تعذر تشغيل خادم الشبكة على المنفذ ' + $Net.port + [Environment]::NewLine + $_.Exception.Message), $global:AppTitle, 'OK', 'Warning') | Out-Null
            $global:NetSrv = $null
        }
    }
}
function global:Test-NetHost($HostName, $Port, $Key) {
    try {
        $req = [Net.HttpWebRequest]::Create('http://' + $HostName + ':' + $Port + '/api/ping'); $req.Timeout = 4000; $req.Headers.Add('x-dalala-key', [string]$Key)
        $resp = $req.GetResponse(); $sr = [IO.StreamReader]::new($resp.GetResponseStream()); $t = $sr.ReadToEnd(); $sr.Close(); $resp.Close()
        $o = $global:Ser.DeserializeObject($t); $o['ok'] = $true; return $o
    } catch { return @{ ok = $false; error = $_.Exception.Message } }
}

# ===================== النسخ الاحتياطي التلقائي (ملفات على القرص) =====================
function global:Get-BackupDir { Join-Path $global:DataDir 'backups' }
function global:Get-BackupName([string]$n) { return ([regex]::Replace([string]$n, '[^A-Za-z0-9_.-]', '')) }
function global:Save-Backup([string]$Name, [string]$Json) {
    $n = Get-BackupName $Name; if (-not $n -or $n.Length -gt 80 -or -not $Json -or $Json.Length -gt 300MB) { return $false }
    try {
        $dir = Get-BackupDir; New-Item -ItemType Directory -Force -Path $dir | Out-Null
        $f = Join-Path $dir ($n + '.json'); $tmp = $f + '.tmp'
        [IO.File]::WriteAllText($tmp, $Json, [Text.UTF8Encoding]::new($false)); if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force }; Move-Item -LiteralPath $tmp -Destination $f
        $all = @(Get-ChildItem -LiteralPath $dir -Filter '*.json' | Sort-Object LastWriteTime -Descending)
        @($all | Where-Object { $_.Name -like 'auto-*' } | Select-Object -Skip 30) | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force -ErrorAction SilentlyContinue }
        @($all | Where-Object { $_.Name -notlike 'auto-*' } | Select-Object -Skip 40) | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force -ErrorAction SilentlyContinue }
        if ($n -like 'auto-*') { try { Invoke-MailBackupDaily $f } catch { Write-AppError 'mail backup' ($_ | Out-String) } }
        return $true
    } catch { Write-AppError 'backup save' ($_ | Out-String); return $false }
}


# ===================== نسخة احتياطية يومية بالبريد (إعداد خاص بهذا الجهاز) =====================
$global:MailCs = @'
using System;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Net.Security;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;

namespace DalalaMail
{
    // تخزين إعدادات المراسلة: ملف نصي key=value (القيمة مُرمَّزة)، وكلمة مرور البريد مشفّرة بـ DPAPI على مستوى الجهاز.
    public static class Store
    {
        public static Dictionary<string, string> Load(string path)
        {
            var d = new Dictionary<string, string>();
            try
            {
                if (!File.Exists(path)) return d;
                foreach (string line in File.ReadAllLines(path, Encoding.UTF8))
                {
                    int i = line.IndexOf('=');
                    if (i <= 0) continue;
                    d[line.Substring(0, i)] = Uri.UnescapeDataString(line.Substring(i + 1));
                }
            }
            catch { }
            return d;
        }

        public static void Save(string path, Dictionary<string, string> d)
        {
            string dir = Path.GetDirectoryName(path);
            if (!string.IsNullOrEmpty(dir) && !Directory.Exists(dir)) Directory.CreateDirectory(dir);
            var sb = new StringBuilder();
            foreach (var kv in d) sb.Append(kv.Key).Append('=').Append(Uri.EscapeDataString(kv.Value ?? "")).Append("\r\n");
            string tmp = path + ".tmp";
            File.WriteAllText(tmp, sb.ToString(), new UTF8Encoding(false));
            if (File.Exists(path)) File.Delete(path);
            File.Move(tmp, path);
        }

        static readonly byte[] Entropy = Encoding.UTF8.GetBytes("DalalaRest.Mail");

        // يعيد "dp:" + base64 للنص المشفّر. إن تعذّرت DPAPI (غير ويندوز) تُستخدم صيغة "b64:" لأغراض الاختبار فقط.
        public static string Protect(string plain)
        {
            if (string.IsNullOrEmpty(plain)) return "";
            byte[] raw = Encoding.UTF8.GetBytes(plain);
            try
            {
                byte[] enc = ProtectedData.Protect(raw, Entropy, DataProtectionScope.LocalMachine);
                return "dp:" + Convert.ToBase64String(enc);
            }
            catch
            {
                return "b64:" + Convert.ToBase64String(raw);
            }
        }

        public static string Unprotect(string stored)
        {
            if (string.IsNullOrEmpty(stored)) return "";
            try
            {
                if (stored.StartsWith("dp:"))
                {
                    byte[] dec = ProtectedData.Unprotect(Convert.FromBase64String(stored.Substring(3)), Entropy, DataProtectionScope.LocalMachine);
                    return Encoding.UTF8.GetString(dec);
                }
                if (stored.StartsWith("b64:")) return Encoding.UTF8.GetString(Convert.FromBase64String(stored.Substring(4)));
            }
            catch { }
            return "";
        }
    }

// عميل SMTP مبسّط: SSL مباشر (465) أو STARTTLS (587) أو بدون تشفير، مع AUTH LOGIN. النص UTF-8.
    public static class Mailer
    {
        const int TlsAny = 3072 | 768 | 192; // Tls12 | Tls11 | Tls
        public static bool AcceptAnyCert = false; // خادم بشهادة غير موثوقة (اختياري من الإعدادات)

        sealed class Conn : IDisposable
        {
            public Stream S;
            public StreamReader R;
            TcpClient tcp;
            string host;
            int timeout;

            public Conn(string host, int port, int timeoutMs)
            {
                this.host = host; this.timeout = timeoutMs;
                tcp = new TcpClient();
                IAsyncResult ar = tcp.BeginConnect(host, port, null, null);
                if (!ar.AsyncWaitHandle.WaitOne(timeoutMs)) { try { tcp.Close(); } catch { } throw new Exception("انتهت مهلة الاتصال بخادم البريد (" + host + ":" + port + ").");
                }
                tcp.EndConnect(ar);
                tcp.ReceiveTimeout = timeoutMs; tcp.SendTimeout = timeoutMs;
                S = tcp.GetStream();
                Reset();
            }

            void Reset() { R = new StreamReader(S, new UTF8Encoding(false)); }

            public void StartTls()
            {
                RemoteCertificateValidationCallback cb = null;
                if (AcceptAnyCert) cb = delegate { return true; };
                var ss = new SslStream(S, false, cb);
                ss.AuthenticateAsClient(host, null, (System.Security.Authentication.SslProtocols)TlsAny, false);
                S = ss; Reset();
            }

            public string Read(int expect)
            {
                var all = new StringBuilder();
                string line; string code = "";
                while ((line = R.ReadLine()) != null)
                {
                    all.AppendLine(line);
                    if (line.Length >= 3) code = line.Substring(0, 3);
                    if (line.Length < 4 || line[3] != '-') break;
                }
                if (line == null && code == "") throw new Exception("أغلق خادم البريد الاتصال.");
                if (expect > 0 && code != expect.ToString()) throw new Exception("ردّ خادم البريد: " + all.ToString().Trim());
                return all.ToString();
            }

            public string Cmd(string c, int expect)
            {
                byte[] b = Encoding.UTF8.GetBytes(c + "\r\n");
                S.Write(b, 0, b.Length); S.Flush();
                return Read(expect);
            }

            public void Dispose() { try { tcp.Close(); } catch { } }
        }

        static string B64(string s) { return Convert.ToBase64String(Encoding.UTF8.GetBytes(s)); }

        static string Hdr(string s)
        {
            bool ascii = true;
            foreach (char ch in s) if (ch > 126 || ch < 32) { ascii = false; break; }
            return ascii ? s : "=?UTF-8?B?" + B64(s) + "?=";
        }

        static string Wrap76(string b64)
        {
            var sb = new StringBuilder();
            for (int i = 0; i < b64.Length; i += 76) sb.Append(b64.Substring(i, Math.Min(76, b64.Length - i))).Append("\r\n");
            return sb.ToString();
        }

        static string Addr(string a)
        {
            a = (a ?? "").Trim();
            int l = a.IndexOf('<'), r = a.IndexOf('>');
            if (l >= 0 && r > l) a = a.Substring(l + 1, r - l - 1);
            return a.Trim();
        }

        // security: none | ssl | starttls
        public static void Send(string host, int port, string security, string user, string pass,
            string fromName, string fromEmail, string toList, string subject, string body, int timeoutMs)
        {
            Send(host, port, security, user, pass, fromName, fromEmail, toList, subject, body, timeoutMs, null, null);
        }

        public static void Send(string host, int port, string security, string user, string pass,
            string fromName, string fromEmail, string toList, string subject, string body, int timeoutMs, string attachName, byte[] attach)
        {
            if (string.IsNullOrEmpty(host)) throw new Exception("لم يُحدَّد خادم البريد (SMTP) في إعدادات النسخ بالبريد.");
            string from = Addr(fromEmail);
            if (from.IndexOf('@') < 1) throw new Exception("بريد المُرسِل غير صحيح في إعدادات النسخ بالبريد.");
            var rcpts = new List<string>();
            foreach (string t in (toList ?? "").Split(new[] { ',', ';', ' ', '\n' }, StringSplitOptions.RemoveEmptyEntries))
            {
                string a = Addr(t);
                if (a.IndexOf('@') > 0 && a.IndexOf('.', a.IndexOf('@')) > 0) rcpts.Add(a);
            }
            if (rcpts.Count == 0) throw new Exception("عنوان المستلم غير صحيح.");
            if (timeoutMs < 5000) timeoutMs = 30000;

            using (var c = new Conn(host, port, timeoutMs))
            {
                if (security == "ssl") c.StartTls();
                c.Read(220);
                string me = "dalala-restaurant";
                c.Cmd("EHLO " + me, 250);
                if (security == "starttls")
                {
                    c.Cmd("STARTTLS", 220);
                    c.StartTls();
                    c.Cmd("EHLO " + me, 250);
                }
                if (!string.IsNullOrEmpty(user))
                {
                    c.Cmd("AUTH LOGIN", 334);
                    c.Cmd(B64(user), 334);
                    try { c.Cmd(B64(pass ?? ""), 235); }
                    catch (Exception ex) { throw new Exception("فشل تسجيل الدخول إلى البريد. المستخدم: " + user + " — طول كلمة المرور المستخدمة: " + (pass ?? "").Length + " (كلمة مرور تطبيق Gmail = 16 حرفاً). " + ex.Message); }
                }
                c.Cmd("MAIL FROM:<" + from + ">", 250);
                int okR = 0; string lastR = "";
                foreach (string r in rcpts)
                {
                    lastR = c.Cmd("RCPT TO:<" + r + ">", 0);
                    if (lastR.StartsWith("250") || lastR.StartsWith("251")) okR++;
                }
                if (okR == 0) throw new Exception("رفض الخادم عنوان المستلم: " + lastR.Trim());
                c.Cmd("DATA", 354);

                var m = new StringBuilder();
                m.Append("From: ").Append(string.IsNullOrEmpty(fromName) ? "" : Hdr(fromName) + " ").Append("<").Append(from).Append(">\r\n");
                m.Append("To: ").Append(string.Join(", ", rcpts.ToArray())).Append("\r\n");
                m.Append("Subject: ").Append(Hdr(subject ?? "")).Append("\r\n");
                m.Append("Date: ").Append(DateTime.Now.ToString("ddd, dd MMM yyyy HH:mm:ss", System.Globalization.CultureInfo.InvariantCulture)).Append(" ").Append(TzOffset()).Append("\r\n");
                m.Append("MIME-Version: 1.0\r\n");
                string boundary = "dalala-" + Guid.NewGuid().ToString("N");
                if (attach != null)
                {
                    m.Append("Content-Type: multipart/mixed; boundary=\"").Append(boundary).Append("\"\r\n\r\n");
                    m.Append("--").Append(boundary).Append("\r\n");
                }
                m.Append("Content-Type: text/plain; charset=utf-8\r\n");
                m.Append("Content-Transfer-Encoding: base64\r\n\r\n");
                m.Append(Wrap76(B64((body ?? "").Replace("\r\n", "\n").Replace("\n", "\r\n"))));
                if (attach != null)
                {
                    m.Append("--").Append(boundary).Append("\r\n");
                    m.Append("Content-Type: application/gzip; name=\"").Append(attachName).Append("\"\r\n");
                    m.Append("Content-Disposition: attachment; filename=\"").Append(attachName).Append("\"\r\n");
                    m.Append("Content-Transfer-Encoding: base64\r\n\r\n");
                    m.Append(Wrap76(Convert.ToBase64String(attach)));
                    m.Append("--").Append(boundary).Append("--\r\n");
                }
                m.Append("\r\n.\r\n");
                byte[] bytes = Encoding.UTF8.GetBytes(m.ToString());
                c.S.Write(bytes, 0, bytes.Length); c.S.Flush();
                c.Read(250);
                try { c.Cmd("QUIT", 0); } catch { }
            }
        }

        static string TzOffset()
        {
            TimeSpan o = TimeZone.CurrentTimeZone.GetUtcOffset(DateTime.Now);
            return (o < TimeSpan.Zero ? "-" : "+") + Math.Abs(o.Hours).ToString("00") + Math.Abs(o.Minutes).ToString("00");
        }
    }

// إرسال النسخة الاحتياطية بالبريد في خيط مستقل حتى لا تتجمد المنظومة مع الإنترنت الضعيف
    public static class BackupSender
    {
        public const int MaxBytes = 18 * 1024 * 1024; // بعد الترميز تبقى تحت حد 25 ميجابايت
        static volatile bool busy;
        public static bool Busy { get { return busy; } }

        public static bool Start(string host, int port, string security, string user, string pass, string fromName, string fromEmail,
            string to, string subject, string body, string dataCopy, string attachName, string statusFile, string lastFile)
        {
            lock (typeof(BackupSender)) { if (busy) return false; busy = true; }
            var t = new System.Threading.Thread(delegate()
            {
                try
                {
                    byte[] data;
                    using (var ms = new MemoryStream())
                    {
                        using (var gz = new System.IO.Compression.GZipStream(ms, System.IO.Compression.CompressionMode.Compress, true))
                        using (var f = File.OpenRead(dataCopy)) f.CopyTo(gz);
                        data = ms.ToArray();
                    }
                    if (data.Length > MaxBytes) throw new Exception("حجم النسخة (" + (data.Length / 1048576) + " ميجابايت) أكبر من حد مرفقات البريد.");
                    Mailer.Send(host, port, security, user, pass, fromName, fromEmail, to, subject, body, 180000, attachName, data);
                    string now = DateTime.Now.ToString("yyyy-MM-dd HH:mm", System.Globalization.CultureInfo.InvariantCulture);
                    File.WriteAllText(lastFile, now);
                    File.WriteAllText(statusFile, "");
                }
                catch (Exception ex)
                {
                    Exception e = ex.InnerException ?? ex;
                    try { File.WriteAllText(statusFile, e.Message, Encoding.UTF8); } catch { }
                }
                finally
                {
                    try { File.Delete(dataCopy); } catch { }
                    busy = false;
                }
            });
            t.IsBackground = true;
            t.Start();
            return true;
        }
    }
}
'@
function global:Initialize-Mail {
    if (-not ('DalalaMail.Mailer' -as [type])) { Add-Type -TypeDefinition $global:MailCs -ReferencedAssemblies @('System.Security.dll') }
}
function global:Get-MailFile([string]$Name) { Join-Path $global:DataDir $Name }
function global:Read-MailText([string]$Name) {
    try { $f = Get-MailFile $Name; if ([IO.File]::Exists($f)) { return ([IO.File]::ReadAllText($f, [Text.Encoding]::UTF8)).Trim() } } catch {}
    return ''
}
function global:Get-MailConfig { Initialize-Mail; return [DalalaMail.Store]::Load((Get-MailFile 'mail-backup.ini')) }
function global:Get-MailValue($d, [string]$k) { if ($d.ContainsKey($k)) { return [string]$d[$k] }; return '' }
function global:Get-MailBackupInfo {
    $d = Get-MailConfig
    return @{ user = (Get-MailValue $d 'user'); to = (Get-MailValue $d 'to'); host = (Get-MailValue $d 'host'); port = (Get-MailValue $d 'port'); hasPass = [bool](Get-MailValue $d 'pass'); on = [bool](Get-MailValue $d 'to')
        last = (Read-MailText 'mail-backup-last.txt'); error = (Read-MailText 'mail-backup-error.txt'); sending = [DalalaMail.BackupSender]::Busy }
}
function global:Start-MailBackup([string]$Source) {
    $d = Get-MailConfig
    $to = Get-MailValue $d 'to'; if (-not $to) { return }
    if ([DalalaMail.BackupSender]::Busy) { return }
    $pass = [DalalaMail.Store]::Unprotect((Get-MailValue $d 'pass'))
    if (-not $pass) { [IO.File]::WriteAllText((Get-MailFile 'mail-backup-error.txt'), 'تعذرت قراءة كلمة المرور المحفوظة، أعد إدخالها.', [Text.Encoding]::UTF8); return }
    $port = 587; [void][int]::TryParse((Get-MailValue $d 'port'), [ref]$port)
    $security = 'starttls'; if ($port -eq 465) { $security = 'ssl' } elseif ($port -eq 25 -or (Get-MailValue $d 'host') -eq '127.0.0.1') { $security = 'none' }
    $user = Get-MailValue $d 'user'; $store = Get-MailValue $d 'store'
    $day = (Get-Date).ToString('yyyy-MM-dd', [Globalization.CultureInfo]::InvariantCulture)
    $copy = Get-MailFile 'mail-backup-sending.json'; [IO.File]::Copy($Source, $copy, $true)
    $body = "نسخة احتياطية من منظومة دلالة للمطاعم والمقاهي.`n`nللاستعادة: نزّل المرفق ثم من المنظومة: الإعدادات ← البيانات ← استعادة نسخة، واختر الملف كما هو.`nلا ترسل هذا الملف لأحد فهو يحوي بيانات محلك."
    [void][DalalaMail.BackupSender]::Start((Get-MailValue $d 'host'), $port, $security, $user, $pass, $store, $user, $to, "نسخة احتياطية $day — $store", $body, $copy, "Dalala-Backup-$day.json.gz", (Get-MailFile 'mail-backup-error.txt'), (Get-MailFile 'mail-backup-last.txt'))
}
# تُستدعى مع النسخ التلقائي: ترسل مرة واحدة في اليوم، وتعيد المحاولة لاحقاً إن فشلت
function global:Invoke-MailBackupDaily([string]$Source) {
    if (-not [IO.File]::Exists((Get-MailFile 'mail-backup.ini'))) { return }
    if ((Read-MailText 'mail-backup-last.txt').StartsWith((Get-Date).ToString('yyyy-MM-dd', [Globalization.CultureInfo]::InvariantCulture))) { return }
    Start-MailBackup $Source
}
function global:Get-LatestAutoBackup {
    $f = @(Get-ChildItem -LiteralPath (Get-BackupDir) -Filter 'auto-*.json' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending) | Select-Object -First 1
    if ($f) { return $f.FullName }; return ''
}
function global:Set-MailBackup($A) {
    $d = Get-MailConfig
    $user = ([string]$A['user']).Trim(); $to = ([string]$A['to']).Trim(); if (-not $to) { $to = $user }
    $rx = '^[^@\s]+@[^@\s]+\.[^@\s]+$'
    if ($user -notmatch $rx -or $to -notmatch $rx) { return @{ fail = 'البريد الإلكتروني غير صحيح.' } }
    $pass = ([string]$A['pass']) -replace '\s', ''
    $stored = Get-MailValue $d 'pass'
    if ($pass) { $stored = [DalalaMail.Store]::Protect($pass) } elseif ((Get-MailValue $d 'user') -ne $user) { $stored = '' }
    if (-not $stored) { return @{ fail = 'أدخل كلمة مرور التطبيق.' } }
    $hostName = ([string]$A['host']).Trim(); $port = ([string]$A['port']).Trim()
    if (-not $hostName) {
        $domain = $user.Split('@')[1].ToLowerInvariant()
        if ($domain -match '^(gmail|googlemail)\.com$') { $hostName = 'smtp.gmail.com' } elseif ($domain -match '^(outlook|hotmail|live)\.') { $hostName = 'smtp-mail.outlook.com' } elseif ($domain -match '^yahoo\.') { $hostName = 'smtp.mail.yahoo.com' }
        else { return @{ fail = 'اكتب خادم البريد (SMTP) لهذا النوع من العناوين.' } }
    }
    if (-not $port) { $port = '587' }
    $c = New-Object 'System.Collections.Generic.Dictionary[string,string]'
    $c['user'] = $user; $c['pass'] = $stored; $c['to'] = $to; $c['host'] = $hostName; $c['port'] = $port; $c['store'] = [string]$A['store']
    [DalalaMail.Store]::Save((Get-MailFile 'mail-backup.ini'), $c)
    Remove-Item -LiteralPath (Get-MailFile 'mail-backup-last.txt'), (Get-MailFile 'mail-backup-error.txt') -Force -ErrorAction SilentlyContinue
    return (Invoke-UiMailBackupNow)
}
function global:Invoke-UiMailBackupNow {
    $src = Get-LatestAutoBackup
    if (-not $src) { return @{ fail = 'لا توجد نسخة بعد، أعد المحاولة بعد لحظات.' } }
    Remove-Item -LiteralPath (Get-MailFile 'mail-backup-error.txt') -Force -ErrorAction SilentlyContinue
    Start-MailBackup $src
    return (Get-MailBackupInfo)
}
function global:Remove-MailBackup {
    foreach ($n in 'mail-backup.ini', 'mail-backup-last.txt', 'mail-backup-error.txt') { Remove-Item -LiteralPath (Get-MailFile $n) -Force -ErrorAction SilentlyContinue }
    return (Get-MailBackupInfo)
}

# ===================== الطباعة المباشرة (بدون نافذة) على طابعة محددة =====================
$global:PrnQueue = [Collections.Queue]::new(); $global:PrnBusy = $false; $global:PrnJob = $null
$global:PrnView = $null; $global:PrnReady = $false; $global:PrnNav = $false; $global:PrnTimer = $null
function global:Get-PrinterList {
    $out = @(); $def = ''
    try { $def = (New-Object System.Drawing.Printing.PrinterSettings).PrinterName } catch {}
    try { foreach ($n in [System.Drawing.Printing.PrinterSettings]::InstalledPrinters) { $out += @{ name = [string]$n; isDefault = ([string]$n -eq $def) } } } catch {}
    return $out
}
function global:Send-PrintReply($Id, $Ok, $Err) {
    try { $global:WebView.CoreWebView2.PostWebMessageAsString($global:Ser.Serialize(@{ id = [int]$Id; v = @{ ok = [bool]$Ok; error = [string]$Err } })) } catch { Write-AppError 'print reply' ($_ | Out-String) }
}
function global:Add-PrintJob($Id, $Arg) {
    $global:PrnQueue.Enqueue(@{ id = $Id; a = $Arg })
    Start-PrintPump
}
function global:Start-PrintPump {
    if ($global:PrnBusy -or $global:PrnQueue.Count -eq 0) { return }
    $j = $global:PrnQueue.Dequeue(); $global:PrnBusy = $true
    $global:PrnLastRasterError = ''; $global:PrnJob = @{ id = $j.id; a = $j.a; stage = 'init'; raster = $false; h = 0.0; ms = $null; t1 = $null; t0 = [DateTime]::UtcNow; task = $null; file = '' }
    if (-not $global:PrnTimer) {
        $global:PrnTimer = [Windows.Forms.Timer]::new(); $global:PrnTimer.Interval = 150
        $global:PrnTimer.Add_Tick({ try { Step-PrintJob } catch { Complete-PrintJob $false ('خطأ: ' + $_.Exception.Message); Write-AppError 'print step' ($_ | Out-String) } })
    }
    $global:PrnTimer.Start()
}
function global:Complete-PrintJob($Ok, $Err) {
    $j = $global:PrnJob; $global:PrnJob = $null
    if ($j) {
        if ($j.file) { try { Remove-Item -LiteralPath $j.file -Force -ErrorAction SilentlyContinue } catch {} }
        Send-PrintReply $j.id $Ok $Err
    }
    $global:PrnBusy = $false
    if ($global:PrnQueue.Count -gt 0) { Start-PrintPump } else { $global:PrnTimer.Stop() }
}
function global:Print-Bitmap([Drawing.Bitmap]$Bmp, [string]$Printer, [int]$Copies) {
    # طباعة صورة الإيصال مباشرة عبر تعريف الطابعة (GDI) بلا أي نافذة؛ أوثق مع الطابعات الحرارية
    $pd = New-Object System.Drawing.Printing.PrintDocument
    try {
        if ($Printer) { $pd.PrinterSettings.PrinterName = $Printer }
        if (-not $pd.PrinterSettings.IsValid) { throw ('الطابعة غير متاحة: ' + $pd.PrinterSettings.PrinterName) }
        $pd.PrinterSettings.Copies = [int16][Math]::Max(1, $Copies)
        $pd.DefaultPageSettings.Margins = New-Object System.Drawing.Printing.Margins(0, 0, 0, 0)
        $pd.DocumentName = 'Dalala'
        $st = @{ y = 0.0 }
        $pd.add_PrintPage({
            param($sender, $e)
            $g = $e.Graphics; $g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
            $vc = $g.VisibleClipBounds
            $scale = $vc.Width / $Bmp.Width
            $srcH = [Math]::Min($Bmp.Height - $st.y, $vc.Height / $scale)
            $dest = New-Object Drawing.RectangleF($vc.X, $vc.Y, $vc.Width, ($srcH * $scale))
            $src = New-Object Drawing.RectangleF(0, $st.y, $Bmp.Width, $srcH)
            $g.DrawImage($Bmp, $dest, $src, [Drawing.GraphicsUnit]::Pixel)
            $st.y = $st.y + $srcH
            $e.HasMorePages = ($Bmp.Height - $st.y) -gt 2
        }.GetNewClosure())
        $pd.Print()
    } finally { $pd.Dispose() }
}
function global:Start-AsyncPrint($j, [double]$h) {
    $core = $global:PrnView.CoreWebView2
    $ps = $core.Environment.CreatePrintSettings()
    $paper = 80; try { $paper = [int]$j.a['paper'] } catch {}
    if ($paper -ge 200) { $ps.PageWidth = 8.27; $ps.PageHeight = 11.69; $ps.MarginTop = 0.4; $ps.MarginBottom = 0.4; $ps.MarginLeft = 0.4; $ps.MarginRight = 0.4 }
    else {
        $ps.PageWidth = [Math]::Round($paper / 25.4, 3); $ps.PageHeight = [Math]::Round([Math]::Max(1.5, $h / 96 + 0.25), 3)
        $ps.MarginTop = 0; $ps.MarginBottom = 0; $ps.MarginLeft = 0; $ps.MarginRight = 0
    }
    $ps.ShouldPrintBackgrounds = $true; $ps.ShouldPrintHeaderAndFooter = $false
    $cp = 1; try { $cp = [Math]::Max(1, [Math]::Min(5, [int]$j.a['copies'])) } catch {}
    $ps.Copies = $cp
    $name = [string]$j.a['deviceName']; if ($name) { $ps.PrinterName = $name }
    $j.task = $core.PrintAsync($ps)
    $j.stage = 'waitprint'
}
function global:Initialize-PrintView {
    $pv = [Microsoft.Web.WebView2.WinForms.WebView2]::new()
    $pv.Bounds = [Drawing.Rectangle]::new(0, 0, 420, 700)
    # مهم: نفس بيئة النافذة الرئيسية، لأن اختلاف خيارات المتصفح على نفس مجلد البيانات يُفشل التهيئة (0x8007139F)
    $pv.Add_CoreWebView2InitializationCompleted({
        param($s, $e)
        if ($e.IsSuccess) { $s.CoreWebView2.add_NavigationCompleted({ $global:PrnNav = $true }); $global:PrnReady = $true }
        else { Write-AppError 'print view init' ($e.InitializationException | Out-String) }
    })
    $global:MainForm.Controls.Add($pv); $pv.SendToBack()   # خلف الواجهة الرئيسية فلا يظهر
    $global:PrnView = $pv
    [void]$pv.EnsureCoreWebView2Async($global:WebView.CoreWebView2.Environment)
}
function global:Step-PrintJob {
    $j = $global:PrnJob; if (-not $j) { return }
    if (([DateTime]::UtcNow - $j.t0).TotalSeconds -gt 40) { Complete-PrintJob $false 'انتهت مهلة الطباعة'; return }
    switch ($j.stage) {
        'init' {
            if (-not $global:PrnView) { Initialize-PrintView }
            $j.stage = 'waitinit'
        }
        'waitinit' {
            if (-not $global:PrnReady) { return }
            $html = [string]$j.a['html']
            if (-not $html) { Complete-PrintJob $false 'لا يوجد محتوى للطباعة'; return }
            $f = Join-Path ([IO.Path]::GetTempPath()) ('dalala-print-' + [Guid]::NewGuid().ToString('N') + '.html')
            [IO.File]::WriteAllText($f, $html, [Text.UTF8Encoding]::new($true)); $j.file = $f
            $global:PrnNav = $false
            $paper0 = 80; try { $paper0 = [int]$j.a['paper'] } catch {}
            $j.raster = ($paper0 -lt 200)
            try {
                if ($j.raster) { $global:PrnView.ZoomFactor = 2.5; $global:PrnView.Size = [Drawing.Size]::new([int][Math]::Round($paper0 / 25.4 * 96 * 2.5), 900) }
                else { $global:PrnView.ZoomFactor = 1.0; $global:PrnView.Size = [Drawing.Size]::new(794, 900) }
            } catch { $j.raster = $false }
            $global:PrnView.CoreWebView2.Navigate([Uri]::new($f).AbsoluteUri)
            $j.stage = 'waitnav'
        }
        'waitnav' {
            if (-not $global:PrnNav) { return }
            $j.task = $global:PrnView.CoreWebView2.ExecuteScriptAsync('Math.ceil(document.body.getBoundingClientRect().height + 2)')
            $j.stage = 'waitheight'
        }
        'waitheight' {
            if (-not $j.task.IsCompleted) { return }
            if ($j.task.IsFaulted) { Complete-PrintJob $false 'تعذر قياس الصفحة'; return }
            $h = 0.0; [void][double]::TryParse([string]$j.task.Result, [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$h)
            $j.h = $h
            if ($j.raster) {
                try {
                    $global:PrnView.Size = [Drawing.Size]::new($global:PrnView.Width, [int][Math]::Min(15000, [Math]::Ceiling($h * 2.5) + 4))
                    $j.t1 = [DateTime]::UtcNow; $j.stage = 'settle'
                } catch { Write-AppError 'print raster resize' ($_ | Out-String); $j.raster = $false; Start-AsyncPrint $j $h }
            } else { Start-AsyncPrint $j $h }
        }
        'settle' {
            if (([DateTime]::UtcNow - $j.t1).TotalMilliseconds -lt 500) { return }
            try {
                $j.ms = [IO.MemoryStream]::new()
                $j.task = $global:PrnView.CoreWebView2.CapturePreviewAsync([Microsoft.Web.WebView2.Core.CoreWebView2CapturePreviewImageFormat]::Png, $j.ms)
                $j.stage = 'waitcap'
            } catch { Write-AppError 'print raster capture' ($_ | Out-String); $j.raster = $false; Start-AsyncPrint $j $j.h }
        }
        'waitcap' {
            if (-not $j.task.IsCompleted) { return }
            $okRaster = $false
            try {
                if ($j.task.IsFaulted) { throw $j.task.Exception.GetBaseException() }
                $j.ms.Position = 0
                $tmp = [Drawing.Bitmap]::new($j.ms); $bmp = [Drawing.Bitmap]::new($tmp); $tmp.Dispose()
                try {
                    $cp = 1; try { $cp = [Math]::Max(1, [Math]::Min(5, [int]$j.a['copies'])) } catch {}
                    Print-Bitmap $bmp ([string]$j.a['deviceName']) $cp
                    $okRaster = $true
                } finally { $bmp.Dispose() }
            } catch {
                Write-AppError 'print raster failed (falling back to PrintAsync)' ($_ | Out-String)
                $global:PrnLastRasterError = $_.Exception.Message
            }
            try { $j.ms.Dispose() } catch {}
            try { $global:PrnView.ZoomFactor = 1.0; $global:PrnView.Size = [Drawing.Size]::new(420, 700) } catch {}
            if ($okRaster) { Write-AppError 'print ok (raster)' ([string]$j.a['deviceName']); Complete-PrintJob $true ''; return }
            Start-AsyncPrint $j $j.h
        }
        'waitprint' {
            if (-not $j.task.IsCompleted) { return }
            if ($j.task.IsFaulted) { Complete-PrintJob $false ([string]$j.task.Exception.GetBaseException().Message + $(if ($global:PrnLastRasterError) { ' | ' + $global:PrnLastRasterError } else { '' })); return }
            $st = [string]$j.task.Result
            Write-AppError 'print PrintAsync result' ($st + ' / ' + [string]$j.a['deviceName'])
            if ($st -eq 'Succeeded') { Complete-PrintJob $true '' }
            elseif ($st -eq 'PrinterUnavailable') { Complete-PrintJob $false 'الطابعة غير متاحة، تحقق من اسمها وأنها تعمل' }
            else { Complete-PrintJob $false ('فشلت الطباعة (' + $st + ')') }
        }
    }
}

# ===================== جسر الرسائل بين الواجهة والبرنامج =====================
function global:Invoke-HostCall([string]$Method, $Arg) {
    switch ($Method) {
        'net.info' {
            $c = Get-NetConfig
            $srv = $null; if ($global:NetSrv) { $srv = $global:Ser.DeserializeObject($global:NetSrv.StatusJson()) }
            return @{ mode = $c.mode; port = $c.port; key = $c.key; host = $c.host; ips = @(Get-LanAddresses); hostname = [Environment]::MachineName; server = $srv; serverError = $(if ($global:NetSrv) { [string]$global:NetSrv.LastError } else { [string]$global:NetErr }) }
        }
        'net.test' { return (Test-NetHost ([string]$Arg['host']).Trim() ([int]$Arg['port']) ([string]$Arg['key']).Trim().ToUpper()) }
        'net.set' {
            $cur = Get-NetConfig
            $mode = [string]$Arg['mode']; if (@('local', 'host', 'client') -notcontains $mode) { $mode = 'local' }
            $port = 47630; try { $port = [Math]::Min(65000, [Math]::Max(1024, [int]$Arg['port'])) } catch {}
            $next = @{ mode = $mode; port = $port; host = ([string]$Arg['host']).Trim(); key = $(if ($mode -eq 'client') { ([string]$Arg['key']).Trim().ToUpper() } else { [string]$cur.key }) }
            Save-NetConfig $next
            if ($mode -eq 'host') { Ensure-Firewall $port $true }
            $global:RelaunchRequested = $true
            $global:MainForm.BeginInvoke([Action]{ $global:MainForm.Close() }) | Out-Null
            return $true
        }
        'prn.list' { return @(Get-PrinterList) }
        'bk.mailInfo' { return (Get-MailBackupInfo) }
        'bk.mailSet' { return (Set-MailBackup $Arg) }
        'bk.mailNow' { return (Invoke-UiMailBackupNow) }
        'bk.mailOff' { return (Remove-MailBackup) }
        'bk.save' { return (Save-Backup ([string]$Arg['name']) ([string]$Arg['json'])) }
        'bk.list' {
            $dir = Get-BackupDir; if (-not (Test-Path -LiteralPath $dir)) { return @() }
            return @(Get-ChildItem -LiteralPath $dir -Filter '*.json' | Sort-Object LastWriteTime -Descending | ForEach-Object {
                @{ name = $_.BaseName; size = [long]$_.Length; mtime = [long]([DateTimeOffset]$_.LastWriteTimeUtc).ToUnixTimeMilliseconds() } })
        }
        'bk.read' { $n = Get-BackupName ([string]$Arg['name']); try { return [IO.File]::ReadAllText((Join-Path (Get-BackupDir) ($n + '.json')), [Text.Encoding]::UTF8) } catch { return '' } }
        'bk.open' { New-Item -ItemType Directory -Force -Path (Get-BackupDir) | Out-Null; Start-Process explorer.exe -ArgumentList ('"' + (Get-BackupDir) + '"'); return $true }
        'file.openLast' { if ($global:LastSaved -and (Test-Path -LiteralPath $global:LastSaved)) { Start-Process -FilePath $global:LastSaved; return $true }; return $false }
        default { return $null }
    }
}
function global:ConvertTo-PlainData($x, [int]$Depth = 0) {
    # يحوّل أي ناتج إلى أنواع بسيطة (نص/رقم/قاموس/مصفوفة) كي لا يفشل التسلسل (مرجع دائري PSParameterizedProperty)
    if ($null -eq $x) { return $null }
    if ($Depth -gt 8) { return [string]$x }
    if ($x -is [PSObject] -and $x.PSObject.BaseObject -isnot [PSObject]) { $x = $x.PSObject.BaseObject }
    if ($x -is [string] -or $x -is [bool] -or $x -is [int] -or $x -is [long] -or $x -is [double] -or $x -is [decimal] -or $x -is [int16] -or $x -is [uint32]) { return $x }
    if ($x -is [Collections.IDictionary]) { $h = @{}; foreach ($k in @($x.Keys)) { $h[[string]$k] = ConvertTo-PlainData $x[$k] ($Depth + 1) }; return $h }
    if ($x -is [Collections.IEnumerable]) { $l = [Collections.ArrayList]::new(); foreach ($i in $x) { [void]$l.Add((ConvertTo-PlainData $i ($Depth + 1))) }; return ,$l.ToArray() }
    return [string]$x
}
function global:Invoke-UiMessage([string]$Text) {
    $id = 0
    try {
        $m = $global:Ser.DeserializeObject($Text); $id = [int]$m['id']
        if ([string]$m['m'] -eq 'prn.print') { Add-PrintJob $id $m['a']; return $null }
        $v = Invoke-HostCall ([string]$m['m']) $m['a']
        return $global:Ser.Serialize(@{ id = $id; v = (ConvertTo-PlainData $v) })
    } catch { Write-AppError ('host call [' + [string]$m['m'] + ']') ($_ | Out-String); return $global:Ser.Serialize(@{ id = $id; v = $null; error = [string]$_.Exception.Message }) }
}
function global:Get-PageShim($Net) {
    $lic = [DalalaRestaurantLicense.Guard]::MachineCode()
    $url = ''; if ($Net.mode -eq 'host') { $url = 'http://127.0.0.1:' + $Net.port } elseif ($Net.mode -eq 'client') { $url = 'http://' + $Net.host + ':' + $Net.port }
    $cfg = $global:Ser.Serialize(@{
        desktop = @{ licensed = $true; customer = ''; expiry = ''; issued = ''; deviceId = $lic; product = 'restaurant' }
        net = @{ mode = $Net.mode; key = [string]$Net.key; port = [int]$Net.port; host = [string]$Net.host; name = [Environment]::MachineName; url = $url }
    })
    $js = @'
(function(){
 var cfg = __CFG__;
 var pend = {}, seq = 0;
 function call(m, a) { return new Promise(function (res) { var id = ++seq; pend[id] = res; window.chrome.webview.postMessage(JSON.stringify({ id: id, m: m, a: a === undefined ? null : a })); }); }
 window.chrome.webview.addEventListener('message', function (e) { var r = e.data; if (typeof r === 'string') { try { r = JSON.parse(r); } catch (x) { return; } } var f = pend[r.id]; if (f) { delete pend[r.id]; f(r.v); } });
 function def(n, v) { Object.defineProperty(window, n, { value: Object.freeze(v), writable: false, configurable: false }); }
 def('dalalaDesktop', cfg.desktop);
 def('dalalaNet', { config: Object.freeze(cfg.net), info: function () { return call('net.info'); }, test: function (o) { return call('net.test', o); }, set: function (o) { return call('net.set', o); } });
 def('dalalaBackup', { save: function (n, j) { return call('bk.save', { name: n, json: j }); }, list: function () { return call('bk.list'); }, read: function (n) { return call('bk.read', { name: n }); }, open: function () { return call('bk.open'); }, mailInfo: function () { return call('bk.mailInfo'); }, mailSet: function (o) { return call('bk.mailSet', o); }, mailNow: function () { return call('bk.mailNow'); }, mailOff: function () { return call('bk.mailOff'); } });
 def('dalalaPrint', { printers: function () { return call('prn.list'); }, print: function (html, o) { o = o || {}; return call('prn.print', { html: html, deviceName: o.deviceName || '', copies: o.copies || 1, paper: o.paper || 80 }); } });
 def('dalalaFiles', { onSaved: function (cb) { window.__dalalaSaved = cb; }, openLast: function () { return call('file.openLast'); } });
})();
'@
    return $js.Replace('__CFG__', $cfg)
}

# ===================== النافذة الرئيسية (WebView2) =====================
function global:Initialize-WebView2Library {
    $dir = Join-Path $global:AppRoot 'webview2'
    $core = Join-Path $dir 'Microsoft.Web.WebView2.Core.dll'; $wf = Join-Path $dir 'Microsoft.Web.WebView2.WinForms.dll'
    foreach ($f in @($core, $wf)) { if (-not (Test-Path -LiteralPath $f)) { throw ('ملف مكتبة العرض مفقود: ' + $f) } }
    $arch = if ([Environment]::Is64BitProcess) { if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64' -or $env:PROCESSOR_ARCHITEW6432 -eq 'ARM64') { 'arm64' } else { 'x64' } } else { 'x86' }
    $loader = Join-Path (Join-Path $dir $arch) 'WebView2Loader.dll'
    if (-not (Test-Path -LiteralPath $loader)) { throw ('WebView2Loader.dll مفقود: ' + $loader) }
    if (-not ('DalalaNative.Loader' -as [type])) {
        Add-Type -TypeDefinition 'using System;using System.Runtime.InteropServices;namespace DalalaNative{public static class Loader{[DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)]public static extern IntPtr LoadLibraryW(string path);}}'
    }
    if ([DalalaNative.Loader]::LoadLibraryW($loader) -eq [IntPtr]::Zero) { throw ('تعذر تحميل ' + $loader + ' (رمز الخطأ ' + [Runtime.InteropServices.Marshal]::GetLastWin32Error() + ')') }
    Add-Type -Path $core; Add-Type -Path $wf
}
function global:Show-WebViewMissingMessage([string]$Detail) {
    $msg = 'تعذر تشغيل محرك العرض الحديث (Microsoft Edge WebView2).' + [Environment]::NewLine + [Environment]::NewLine +
           'ثبّت «WebView2 Runtime» من موقع مايكروسوفت ثم أعد تشغيل المنظومة:' + [Environment]::NewLine + 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' + [Environment]::NewLine + [Environment]::NewLine + 'التفاصيل: ' + $Detail
    [Windows.Forms.MessageBox]::Show($msg, $global:AppTitle, 'OK', 'Warning') | Out-Null
}
# ===== هوية شريط المهام: معرّف تطبيق مستقل + أيقونة المنظومة (حتى لا يظهر الزر بأيقونة PowerShell) =====
function global:Initialize-TaskbarIdentity([string]$AppId) {
    try {
        if (-not ('DlalaShell' -as [type])) {
            Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class DlalaShell
{
    [DllImport("shell32.dll")]
    static extern int SetCurrentProcessExplicitAppUserModelID([MarshalAs(UnmanagedType.LPWStr)] string appID);
    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    struct PROPERTYKEY { public Guid fmtid; public uint pid; }
    [StructLayout(LayoutKind.Explicit)]
    struct PROPVARIANT
    {
        [FieldOffset(0)] public ushort vt;
        [FieldOffset(8)] public IntPtr ptr;
        [FieldOffset(16)] public IntPtr pad;
    }
    [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IPropertyStore
    {
        void GetCount(out uint cProps);
        void GetAt(uint iProp, out PROPERTYKEY pkey);
        void GetValue(ref PROPERTYKEY key, out PROPVARIANT pv);
        void SetValue(ref PROPERTYKEY key, ref PROPVARIANT pv);
        void Commit();
    }
    [DllImport("shell32.dll")]
    static extern int SHGetPropertyStoreForWindow(IntPtr hwnd, ref Guid riid, [MarshalAs(UnmanagedType.Interface)] out IPropertyStore store);
    static void SetStr(IPropertyStore s, uint pid, string v)
    {
        PROPERTYKEY k = new PROPERTYKEY(); k.fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"); k.pid = pid;
        PROPVARIANT pv = new PROPVARIANT(); pv.vt = 31; pv.ptr = Marshal.StringToCoTaskMemUni(v);
        try { s.SetValue(ref k, ref pv); } finally { Marshal.FreeCoTaskMem(pv.ptr); }
    }
    public static int SetAppId(string id) { return SetCurrentProcessExplicitAppUserModelID(id); }
    public static int SetWindow(IntPtr hwnd, string appId, string relaunchCmd, string iconRes, string displayName)
    {
        Guid iid = new Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99");
        IPropertyStore st;
        int hr = SHGetPropertyStoreForWindow(hwnd, ref iid, out st);
        if (hr != 0 || st == null) return hr;
        try
        {
            SetStr(st, 5, appId);
            if (!string.IsNullOrEmpty(relaunchCmd)) { SetStr(st, 2, relaunchCmd); SetStr(st, 4, displayName); }
            if (!string.IsNullOrEmpty(iconRes)) SetStr(st, 3, iconRes);
            st.Commit();
        }
        finally { Marshal.ReleaseComObject(st); }
        return 0;
    }
}
'@
        }
        [void][DlalaShell]::SetAppId($AppId)
    } catch {}
}
function global:Set-TaskbarWindow($Form,[string]$AppId,[string]$ExeName,[string]$IconName,[string]$DisplayName) {
    try {
        $exe = Join-Path $global:AppRoot $ExeName; $ico = Join-Path $global:AppRoot $IconName
        $cmd = $(if (Test-Path -LiteralPath $exe) { '"' + $exe + '"' } else { '' })
        $res = $(if (Test-Path -LiteralPath $ico) { $ico + ',0' } else { '' })
        $apply = { try { [void][DlalaShell]::SetWindow($Form.Handle, $AppId, $cmd, $res, $DisplayName) } catch {} }.GetNewClosure()
        $Form.Add_Shown($apply)
    } catch {}
}
function global:Start-WebApp {
    $net = Get-NetConfig
    Initialize-TaskbarIdentity 'Dalala.Restaurant.App'
    Initialize-WebView2Library
    Start-Servers $net
    $form = [Windows.Forms.Form]::new()
    $form.Text = $global:AppTitle; $form.StartPosition = 'CenterScreen'; $form.WindowState = 'Maximized'; $form.MinimumSize = [Drawing.Size]::new(1000, 640)
    $form.BackColor = [Drawing.Color]::FromArgb(15, 23, 42)
    $icon = Join-Path $global:AppRoot 'Dalala.ico'; if (Test-Path -LiteralPath $icon) { try { $form.Icon = [Drawing.Icon]::new($icon) } catch {} }
    $global:MainForm = $form
    Set-TaskbarWindow $form 'Dalala.Restaurant.App' 'Dalala.exe' 'Dalala.ico' 'منظومة دلالة للمطاعم والمقاهي'
    $wv = [Microsoft.Web.WebView2.WinForms.WebView2]::new()
    $wv.Dock = 'Fill'; $wv.DefaultBackgroundColor = [Drawing.Color]::FromArgb(15, 23, 42)
    $props = [Microsoft.Web.WebView2.WinForms.CoreWebView2CreationProperties]::new()
    $props.UserDataFolder = Join-Path $global:DataDir 'webview2-data'
    # الواجهة محلية فقط: نمنع تمرير الاتصال عبر أي وكيل (Proxy/VPN) لأنه قد يعيد تعيين الاتصال
    $props.AdditionalBrowserArguments = '--lang=en-US --no-proxy-server --allow-running-insecure-content --disable-features=LocalNetworkAccessChecks,BlockInsecurePrivateNetworkRequests,PrivateNetworkAccessSendPreflights,PrivateNetworkAccessRespectPreflightResults'
    $wv.CreationProperties = $props
    $form.Controls.Add($wv); $global:WebView = $wv
    $shim = Get-PageShim $net
    $uiUrl = 'https://dalala-restaurant.app/index.html'
    $wv.Add_CoreWebView2InitializationCompleted({
        param($s, $e)
        if (-not $e.IsSuccess) { Write-AppError 'WebView2 init' ($e.InitializationException | Out-String); Show-WebViewMissingMessage ([string]$e.InitializationException.Message); $global:MainForm.Close(); return }
        try {
            $core = $s.CoreWebView2; $st = $core.Settings
            foreach ($kv in @(@('AreDevToolsEnabled', $false), @('AreDefaultContextMenusEnabled', $false), @('IsStatusBarEnabled', $false), @('IsZoomControlEnabled', $false), @('AreBrowserAcceleratorKeysEnabled', $false))) {
                try { $st.($kv[0]) = $kv[1] } catch { }
            }
            $core.add_NavigationCompleted({ param($a, $b) if (-not $b.IsSuccess) { Write-AppError 'NavigationCompleted failed' ('WebErrorStatus=' + [string]$b.WebErrorStatus + ' server=' + [DalalaRestaurant.MiniHttp]::LastError) } })
            $core.add_ContainsFullScreenElementChanged({
                param($a, $b)
                try {
                    $f = $global:MainForm
                    if ($global:WebView.CoreWebView2.ContainsFullScreenElement) {
                        $f.WindowState = 'Normal'; $f.FormBorderStyle = 'None'
                        $f.Bounds = [Windows.Forms.Screen]::FromControl($f).Bounds
                    } else {
                        $f.FormBorderStyle = 'Sizable'; $f.WindowState = 'Maximized'
                    }
                } catch { Write-AppError 'fullscreen' ($_ | Out-String) }
            })
            $core.add_NewWindowRequested({ param($a, $b) $b.Handled = $true })
            $core.add_NavigationStarting({ param($a, $b) if (-not ([string]$b.Uri).StartsWith('https://dalala-restaurant.app/')) { $b.Cancel = $true; if ([string]$b.Uri -match '^https?://') { try { Start-Process ([string]$b.Uri) } catch {} } } })
            $core.add_WebMessageReceived({
                param($a, $b)
                $resp = $null
                try { $resp = Invoke-UiMessage ([string]$b.TryGetWebMessageAsString()) } catch { Write-AppError 'WebMessage' ($_ | Out-String); $resp = '{"id":0,"error":"internal"}' }
                if ($null -ne $resp) { try { $a.PostWebMessageAsString($resp) } catch { Write-AppError 'PostWebMessage' ($_ | Out-String) } }
            })
            $core.add_DownloadStarting({
                param($a, $b)
                try {
                    $b.Handled = $true
                    $dlg = [Windows.Forms.SaveFileDialog]::new(); $dlg.Title = 'حفظ الملف — Save file'
                    $dlg.InitialDirectory = [Environment]::GetFolderPath('MyDocuments'); $dlg.FileName = [IO.Path]::GetFileName([string]$b.ResultFilePath)
                    if ($dlg.ShowDialog($global:MainForm) -eq 'OK') {
                        $b.ResultFilePath = $dlg.FileName; $global:LastSaved = $dlg.FileName
                        $op = $b.DownloadOperation
                        $op.add_StateChanged({ param($x, $y) try { if ([string]$x.State -eq 'Completed') { $global:WebView.CoreWebView2.ExecuteScriptAsync('window.__dalalaSaved&&window.__dalalaSaved(' + $global:Ser.Serialize($global:LastSaved) + ')') | Out-Null } } catch {} })
                    } else { $b.Cancel = $true }
                } catch { Write-AppError 'download' ($_ | Out-String) }
            })
            $core.SetVirtualHostNameToFolderMapping('dalala-restaurant.app', (Join-Path $global:AppRoot 'web'), [Microsoft.Web.WebView2.Core.CoreWebView2HostResourceAccessKind]::Allow)
            $core.AddScriptToExecuteOnDocumentCreatedAsync($shim) | Out-Null
            $core.Navigate($uiUrl)
        } catch { Write-AppError 'WebView2 setup' ($_ | Out-String); Show-WebViewMissingMessage $_.Exception.Message; $global:MainForm.Close() }
    })
    $form.Add_Shown({ try { $global:WebView.EnsureCoreWebView2Async($null) | Out-Null } catch { Write-AppError 'EnsureCoreWebView2Async' ($_ | Out-String); Show-WebViewMissingMessage $_.Exception.Message; $global:MainForm.Close() } })
    $form.Add_FormClosing({ try { if ($global:NetSrv) { $global:NetSrv.Close() } } catch {}; try { if ($global:UiSrv) { $global:UiSrv.Stop() } } catch {} })
    Start-LicenseWatch
    [void][Windows.Forms.Application]::Run($form)
}

# ===================== التشغيل =====================
try {
    New-Item -ItemType Directory -Force -Path $global:DataDir | Out-Null
    if (-not (Invoke-LicenseGate)) { return }
    $global:RelaunchRequested = $false
    Start-WebApp
    if ($global:RelaunchRequested) {
        # إعادة التشغيل بعد تغيير إعدادات الشبكة: ننتظر قليلاً حتى يتحرر قفل النسخة الواحدة ثم نفتح البرنامج من جديد
        $exe = Join-Path $global:AppRoot 'Dalala.exe'
        Start-Process -FilePath "$env:SystemRoot\System32\cmd.exe" -ArgumentList ('/c ping -n 4 127.0.0.1 >nul & start "" "' + $exe + '"') -WindowStyle Hidden
    }
} catch {
    Write-AppError 'startup' ($_ | Out-String)
    [Windows.Forms.MessageBox]::Show(('تعذر تشغيل المنظومة: ' + $_.Exception.Message + [Environment]::NewLine + 'التفاصيل في: ' + $global:LogPath), $global:AppTitle, 'OK', 'Error') | Out-Null
    exit 1
}
