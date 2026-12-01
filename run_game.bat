@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo Python 3을 설치한 뒤 다시 실행해 주세요.
    pause
    exit /b 1
)
python -c "import pico2d.pico2d" >nul 2>nul
if errorlevel 1 (
    echo 먼저 install_game.bat을 실행해 게임 실행에 필요한 라이브러리를 설치해 주세요.
    pause
    exit /b 1
)
python main.py
if errorlevel 1 pause
