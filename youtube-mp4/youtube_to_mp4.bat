@echo off
setlocal EnableExtensions
chcp 65001 >nul
title YouTube to MP4 / Wallpaper / GIF
cd /d "%~dp0"

set "TOOLS=%~dp0tools"
set "OUT=%~dp0output"
if not exist "%TOOLS%" mkdir "%TOOLS%"
if not exist "%OUT%" mkdir "%OUT%"
set "PATH=%TOOLS%;%PATH%"

rem ============================================================
rem  1. Setup: yt-dlp, ffmpeg, deno - first run only
rem ============================================================
if exist "%TOOLS%\yt-dlp.exe" goto have_ytdlp
echo [Setup] Downloading yt-dlp ...
curl -L --fail -o "%TOOLS%\yt-dlp.exe" "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
if errorlevel 1 goto fail_setup
:have_ytdlp

if exist "%TOOLS%\ffmpeg.exe" goto have_ffmpeg
echo [Setup] Downloading ffmpeg - about 150MB, please wait ...
curl -L --fail -o "%TOOLS%\ffmpeg.zip" "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
if errorlevel 1 goto fail_setup
tar -xf "%TOOLS%\ffmpeg.zip" -C "%TOOLS%"
if errorlevel 1 goto fail_setup
copy /y "%TOOLS%\ffmpeg-master-latest-win64-gpl\bin\ffmpeg.exe" "%TOOLS%\" >nul
copy /y "%TOOLS%\ffmpeg-master-latest-win64-gpl\bin\ffprobe.exe" "%TOOLS%\" >nul
rmdir /s /q "%TOOLS%\ffmpeg-master-latest-win64-gpl"
del /q "%TOOLS%\ffmpeg.zip"
if not exist "%TOOLS%\ffmpeg.exe" goto fail_setup
:have_ffmpeg

if exist "%TOOLS%\deno.exe" goto have_deno
echo [Setup] Downloading deno - JavaScript runtime that yt-dlp needs for YouTube ...
curl -L --fail -o "%TOOLS%\deno.zip" "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip"
if errorlevel 1 goto fail_setup
tar -xf "%TOOLS%\deno.zip" -C "%TOOLS%"
del /q "%TOOLS%\deno.zip"
if not exist "%TOOLS%\deno.exe" goto fail_setup
:have_deno

echo [Setup] Updating yt-dlp to the latest version ...
yt-dlp -U >nul 2>&1

rem ============================================================
rem  2. Input
rem ============================================================
:ask_url
echo.
set "URL="
set /p "URL=YouTube URL: "
if not defined URL goto ask_url

echo.
echo Time range - press Enter to download the whole video.
set "START="
set "END="
set /p "START=  Start time, e.g. 0:10 : "
if not defined START goto ask_mode
set /p "END=  End time,   e.g. 0:15 : "
if not defined END set "END=inf"

:ask_mode
echo.
echo Output type
echo   1 = Original MP4
echo   2 = Wallpaper MP4 - fill screen, crop edges  : for horizontal video
echo   3 = Wallpaper MP4 - blurred background fill : for vertical video / Shorts
echo   4 = GIF - 800px wide
set "MODE=1"
set /p "MODE=Select 1-4 [default 1]: "
if "%MODE%"=="1" goto mode_ok
if "%MODE%"=="2" goto ask_res
if "%MODE%"=="3" goto ask_res
if "%MODE%"=="4" goto mode_ok
goto ask_mode

:ask_res
set "RES=1920x1080"
set /p "RES=Monitor resolution [default 1920x1080]: "
for /f "tokens=1,2 delims=xX*" %%a in ("%RES%") do (
  set "W=%%a"
  set "H=%%b"
)
if not defined W goto ask_res
if not defined H goto ask_res

:mode_ok
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "STAMP=%%i"

rem ============================================================
rem  3. Download
rem ============================================================
echo.
echo [Download] Please wait ...
del /q "%OUT%\_src.*" >nul 2>&1
set "SECT="
if defined START set SECT=--download-sections "*%START%-%END%" --force-keyframes-at-cuts

yt-dlp --no-playlist -f "bv*+ba/b" -S "vcodec:h264,res:1080,acodec:m4a" --merge-output-format mp4 %SECT% -o "%OUT%\_src.%%(ext)s" "%URL%"
if not exist "%OUT%\_src.mp4" goto fail_dl

rem ============================================================
rem  4. Convert
rem ============================================================
echo.
echo [Convert] Please wait ...
if "%MODE%"=="1" goto do_1
if "%MODE%"=="2" goto do_2
if "%MODE%"=="3" goto do_3
if "%MODE%"=="4" goto do_4

:do_1
set "RESULT=%OUT%\video_%STAMP%.mp4"
move /y "%OUT%\_src.mp4" "%RESULT%" >nul
goto done

:do_2
set "RESULT=%OUT%\wallpaper_%STAMP%.mp4"
ffmpeg -hide_banner -loglevel error -stats -y -i "%OUT%\_src.mp4" -vf "scale=%W%:%H%:force_original_aspect_ratio=increase,crop=%W%:%H%,setsar=1" -an -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -movflags +faststart "%RESULT%"
if errorlevel 1 goto fail_conv
goto done

:do_3
set "RESULT=%OUT%\wallpaper_%STAMP%.mp4"
ffmpeg -hide_banner -loglevel error -stats -y -i "%OUT%\_src.mp4" -filter_complex "[0:v]scale=%W%:%H%:force_original_aspect_ratio=increase,crop=%W%:%H%,boxblur=30:3,eq=brightness=-0.08[bg];[0:v]scale=%W%:%H%:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]" -map "[v]" -an -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -movflags +faststart "%RESULT%"
if errorlevel 1 goto fail_conv
goto done

:do_4
set "RESULT=%OUT%\gif_%STAMP%.gif"
ffmpeg -hide_banner -loglevel error -stats -y -i "%OUT%\_src.mp4" -vf "fps=15,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5" -loop 0 "%RESULT%"
if errorlevel 1 goto fail_conv
goto done

rem ============================================================
:done
del /q "%OUT%\_src.*" >nul 2>&1
echo.
echo ============================================================
echo  Done:  %RESULT%
echo ============================================================
start "" explorer /select,"%RESULT%"
echo.
set "AGAIN="
set /p "AGAIN=Download another? (y/N): "
if /i "%AGAIN%"=="y" goto ask_url
exit /b 0

:fail_setup
echo.
echo [Error] Tool download failed. Check internet / company firewall, then run again.
echo         If it keeps failing, delete the "tools" folder and retry.
pause
exit /b 1

:fail_dl
echo.
echo [Error] Video download failed.
echo         - Check the URL, or the video may be private / age-restricted.
echo         - Try again later: yt-dlp is auto-updated on each run.
pause
exit /b 1

:fail_conv
echo.
echo [Error] Conversion failed. The original is kept at: %OUT%\_src.mp4
pause
exit /b 1
