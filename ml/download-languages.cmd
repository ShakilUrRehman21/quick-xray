@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "data\tessdata" mkdir "data\tessdata"
set "ocr=%ProgramFiles%\Tesseract-OCR\tesseract.exe"
if not exist "%ocr%" set "ocr=tesseract.exe"
"%ocr%" --version >nul 2>&1 || (echo Install Tesseract first. & goto failed)
set "stage=data\tessdata\check-%RANDOM%-%RANDOM%"
mkdir "%stage%" || goto failed
powershell.exe -NoProfile -Command "$p=Join-Path $env:stage 'test.pgm'; [IO.File]::WriteAllBytes($p,[byte[]]([Text.Encoding]::ASCII.GetBytes(('P5 100 100 255'+[char]10))+([byte[]](,255 * 10000))))" || goto failed
for %%L in (eng hin kan) do call :fetch %%L
"%ocr%" --tessdata-dir "data\tessdata" --list-langs
for %%L in (eng hin kan) do call :check "data\tessdata" %%L || goto failed
del "%stage%\test.pgm"
rd "%stage%"
echo All three models verified.
if /i not "%~1"=="--quiet" pause
exit /b 0

:fetch
if exist "data\tessdata\%1.traineddata" (
  call :check "data\tessdata" %1 && exit /b 0
)
echo Downloading %1 ...
for %%U in ("https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/main" "https://cdn.jsdelivr.net/gh/tesseract-ocr/tessdata_best@main") do (
  curl.exe -fL --connect-timeout 10 --max-time 120 -o "%stage%\%1.traineddata" "%%~U/%1.traineddata" && (
    call :check "%stage%" %1 && (
      move /y "%stage%\%1.traineddata" "data\tessdata\%1.traineddata" >nul
      exit /b 0
    )
  )
)
echo Could not download %1.
exit /b 1

:check
"%ocr%" "%stage%\test.pgm" stdout --tessdata-dir "%~1" -l %2 --oem 1 --psm 6 >nul
exit /b %errorlevel%

:failed
echo Setup incomplete. Check the errors above.
if /i not "%~1"=="--quiet" pause
exit /b 1
