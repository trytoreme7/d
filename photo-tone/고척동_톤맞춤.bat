@echo off
chcp 65001 >nul
setlocal
REM ===== 고척동 숙소 사진 톤 맞춤 =====
set "SRC=C:\Users\tryto\OneDrive\고척동 꾸미기 사진\새로 업로드 사진"
if not "%~1"=="" set "SRC=%~1"
set "OUT=%SRC%_톤보정"
set "STRENGTH=0.85"

where python >nul 2>nul || (echo [오류] Python이 없습니다. python.org 에서 설치하고 "Add Python to PATH" 체크하세요. & pause & exit /b 1)
python -m pip install -q pillow numpy pillow-heif
python "%~dp0tone_match.py" apply "%SRC%" -o "%OUT%" --tone "%~dp0gocheok_tone.json" --strength %STRENGTH%
echo.
echo 결과 폴더: %OUT%
start "" "%OUT%"
pause
