@echo off
setlocal
cd /d "%~dp0"
where ffmpeg.exe >nul 2>&1 || goto :missing
where ffprobe.exe >nul 2>&1 || goto :missing
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m pip install -r station\requirements.txt
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" install.py --project .
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" skills\swarm\scripts\swarm.py doctor
if errorlevel 1 goto :failed
echo Setup complete. Open station\WINDOWS.md to connect accounts and activate the local schedule.
pause
exit /b 0
:missing
echo Install FFmpeg with ffprobe and add both programs to PATH, then reopen this installer.
:failed
echo Setup did not finish. Check the message above and rerun this installer.
pause
exit /b 1
