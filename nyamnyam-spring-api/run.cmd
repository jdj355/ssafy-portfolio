@echo off
setlocal
cd /d "%~dp0"
rem Edit these sample values for your MySQL server.
if not defined NYAM_DB_USER set "NYAM_DB_USER=root"
if not defined NYAM_DB_PASSWORD set "NYAM_DB_PASSWORD=ssafy"
if not defined NYAM_DB_URL set "NYAM_DB_URL=jdbc:mysql://localhost:3306/nyamnyam_framework?connectionTimeZone=Asia/Seoul&characterEncoding=UTF-8"
if not exist "dist\nyamnyam-framework-1.0.0.jar" (
  echo JAR not found. Run build.cmd first.
  pause
  exit /b 1
)
if defined JAVA_HOME (
  "%JAVA_HOME%\bin\java.exe" -jar "dist\nyamnyam-framework-1.0.0.jar"
) else (
  java -jar "dist\nyamnyam-framework-1.0.0.jar"
)
if errorlevel 1 pause
endlocal
