@echo off
rem PurrRock song editor launcher. Put this file into D:\purrrock-site (next to the tools folder).
cd /d "%~dp0tools"
where pyw >nul 2>&1 && (start "" pyw -3 editor.py & goto :eof)
where pythonw >nul 2>&1 && (start "" pythonw editor.py & goto :eof)
py -3 editor.py || python editor.py
pause
