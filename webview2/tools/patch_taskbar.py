#!/usr/bin/env python3
"""يحقن هوية شريط المهام (AppUserModelID + أيقونة المنظومة) في DalalaRestaurant.ps1 المشحون.
الاستعمال: patch_taskbar.py IN OUT   — آمن للتكرار (لا يحقن مرتين)."""
import os,sys
src,dst=sys.argv[1],sys.argv[2]
snip=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'taskbar_snippet.ps1'),encoding='utf-8').read()
s=open(src,encoding='utf-8').read()
if 'Initialize-TaskbarIdentity' in s:
    open(dst,'w',encoding='utf-8').write(s);print('already patched');sys.exit(0)
a="function global:Start-WebApp {\n    $net = Get-NetConfig\n"
if s.count(a)!=1: sys.exit('anchor Start-WebApp not found')
s=s.replace(a,snip+a+"    Initialize-TaskbarIdentity 'Dalala.Restaurant.App'\n")
i=s.index('function global:Start-WebApp');o="    $global:MainForm = $form\n";j=s.find(o,i)
if j<0: sys.exit('anchor MainForm not found')
s=s[:j]+o+"    Set-TaskbarWindow $form 'Dalala.Restaurant.App' 'Dalala.exe' 'Dalala.ico' 'منظومة دلالة للمطاعم والمقاهي'\n"+s[j+len(o):]
open(dst,'w',encoding='utf-8').write(s);print('patched')
