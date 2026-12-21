@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
    python "%~dp0build_omnimix.py" %*
) else (
    where py >nul 2>nul
    if %errorlevel%==0 (
        py -3 "%~dp0build_omnimix.py" %*
    ) else (
        echo No se ha encontrado Python. Instala Python 3.10 o superior y vuelve a intentarlo.
    )
)
echo.
pause
