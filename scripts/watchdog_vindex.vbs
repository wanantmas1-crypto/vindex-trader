Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""C:\Users\user\VINDEX_AI_TRADER\scripts\watchdog_vindex.ps1""", 0, False
Set WshShell = Nothing