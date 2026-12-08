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
