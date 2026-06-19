@echo off
chcp 65001 >nul
echo ============================================
echo   Store Manager - 建立安裝程式
echo ============================================
echo.

set NSIS_PATH=C:\Program Files (x86)\NSIS\makensis.exe

if not exist "%NSIS_PATH%" (
    echo [錯誤] 找不到 NSIS：%NSIS_PATH%
    echo 請確認 NSIS 已正確安裝。
    pause
    exit /b 1
)

set DIST_DIR=%~dp0..\dist\StoreManagerLauncher
if not exist "%DIST_DIR%\StoreManagerLauncher.exe" (
    echo [錯誤] 找不到執行檔：%DIST_DIR%\StoreManagerLauncher.exe
    echo 請先執行 PyInstaller 打包再來建立安裝程式。
    pause
    exit /b 1
)

echo [1/2] 呼叫 NSIS 編譯安裝程式...
"%NSIS_PATH%" "%~dp0installer.nsi"
if %errorlevel% neq 0 (
    echo.
    echo [錯誤] NSIS 編譯失敗，請查看上方訊息。
    pause
    exit /b 1
)

echo.
echo [2/2] 完成！
echo 安裝程式已產生於：
echo   %~dp0..\dist\StoreManager_Setup.exe
echo.
pause
