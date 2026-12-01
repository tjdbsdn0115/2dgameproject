@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo 설치가 완료되지 않았습니다. Python 설치와 인터넷 연결을 확인해 주세요.
) else (
    echo 설치 완료! run_game.bat으로 게임을 시작하세요.
)
pause
