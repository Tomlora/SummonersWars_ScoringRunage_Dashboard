@echo off

:: Utiliser le projet et sa configuration, même depuis un raccourci.
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Environnement .venv introuvable.
    exit /b 1
)

:: Lancement cloudflared
start cmd /k "C:\Users\Kevin\AppData\Local\Microsoft\WinGet\Packages\Cloudflare.cloudflared_Microsoft.Winget.Source_8wekyb3d8bbwe\cloudflared.exe tunnel run scoringsw"

:: Lancement Streamlit
".venv\Scripts\python.exe" -m streamlit run server.py --server.port 8501
