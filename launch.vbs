Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
appDir = fso.GetParentFolderName(WScript.ScriptFullName)
mainFile = fso.BuildPath(appDir, "main.py")
quote = Chr(34)

commands = Array( _
    "pyw -3 " & quote & mainFile & quote, _
    "pythonw " & quote & mainFile & quote, _
    "py -3 " & quote & mainFile & quote, _
    "python " & quote & mainFile & quote _
)

For Each command In commands
    On Error Resume Next
    Err.Clear
    shell.Run command, 0, False
    If Err.Number = 0 Then
        WScript.Quit 0
    End If
    On Error GoTo 0
Next

MsgBox "Python was not found. Install Python 3.10 or newer and enable Add python.exe to PATH.", 16, "SSH Tunnel Launcher"

