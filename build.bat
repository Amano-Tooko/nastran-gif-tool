@echo off
REM Build Windows GUI exes with PyInstaller
pip install -r requirements.txt
pip install pyinstaller
pyinstaller --clean --noconfirm gif_gui_v2.spec
pyinstaller --clean --noconfirm gif_gui_win7.spec
echo.
echo Build finished. EXE files are in dist\
pause
