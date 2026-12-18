@echo off
chcp 65001 >nul
setlocal
where py >nul 2>nul
if errorlevel 1 (
  echo 未检测到 Python。这个脚本仅供有 Python 的开发电脑本机编译使用。
  echo 如果你的电脑没有 Python，请按 README-先看我.txt 使用 GitHub 云端构建，无需在本机安装 Python。
  pause
  exit /b 1
)
py -m pip install --upgrade pip
py -m pip install -r requirements.txt pyinstaller
py -m PyInstaller --noconfirm --clean --onefile --windowed --name "PDZ自动截图转PDF" --collect-all reportlab --collect-all mss --collect-all pyautogui --collect-all keyboard "PDZ自动截图转PDF.py"
if errorlevel 1 (
  echo 构建失败，请检查上方错误。
) else (
  echo 构建完成：dist\PDZ自动截图转PDF.exe
)
pause
