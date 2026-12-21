
' CPU Monitor Pro - Windows Launcher

Option Explicit

Dim fso, shell, folder
Dim pythonPath, appPath

Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("Shell.Application")

folder = fso.GetParentFolderName(WScript.ScriptFullName)

pythonPath = folder & "\.venv\Scripts\pythonw.exe"
appPath = folder & "\main.py"

If Not fso.FileExists(pythonPath) Then
    MsgBox "Python environment not found!", vbCritical, "CPU Monitor Pro"
    WScript.Quit
End If

If Not fso.FileExists(appPath) Then
    MsgBox "main.py not found!", vbCritical, "CPU Monitor Pro"
    WScript.Quit
End If

' Launch without a terminal window.
' Administrator permission is requested for hardware sensors.

shell.ShellExecute pythonPath, """" & appPath & """", folder, "runas", 1

Set shell = Nothing
Set fso = Nothing

    