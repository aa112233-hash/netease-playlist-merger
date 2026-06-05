@echo off
chcp 65001 >nul
cd /d "E:\claude code\gcwenjian"
"E:\claude code\gcwenjian\cloud-music-mcp\.venv\Scripts\python.exe" "E:\claude code\gcwenjian\merge_runner.py" %1
