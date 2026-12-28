Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
base = fso.GetParentFolderName(WScript.ScriptFullName)
' Prefer py -3; fall back to python.exe when the Python launcher is unavailable.
cmd = "cmd /c cd /d """ & base & """ && (py -3 server.py --no-browser || python server.py --no-browser) >> """ & base & "\service-startup.log"" 2>&1"
sh.Run cmd, 0, False
