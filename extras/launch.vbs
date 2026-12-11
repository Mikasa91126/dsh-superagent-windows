' 启动 Super Agent 派单：后台本地服务 + Edge 无边框应用窗口。
' 放本文件与 webui.py、app.ico 同一目录即可，脚本自定位，可放在任意位置。
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = base
On Error Resume Next
sh.Run "pythonw.exe """ & base & "\webui.py""", 0, False
WScript.Sleep 900
edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
If Not fso.FileExists(edge) Then edge = "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
If fso.FileExists(edge) Then
  sh.Run """" & edge & """ --app=http://127.0.0.1:3083/ --window-size=1160,860", 1, False
Else
  sh.Run "http://127.0.0.1:3083/", 1, False
End If
