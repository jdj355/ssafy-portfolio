@echo off
setlocal
cd /d "%~dp0"
call mvnw.cmd clean verify
if errorlevel 1 (
  pause
  exit /b 1
)
if not exist dist mkdir dist
copy /Y "target\nyamnyam-framework-1.0.0.jar" "dist\nyamnyam-framework-1.0.0.jar"
echo Build complete. Run run.cmd to start the server.
endlocal
