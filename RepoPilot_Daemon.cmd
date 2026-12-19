@echo off
rem RepoPilot Autonomous GitHub Daemon - Background Service
rem Monitors GitHub issues and auto-fixes them with LangGraph + Copilot GPT-4o
cd /d C:\Users\ASUS\Desktop\vision-to-video-agent
set "PYTHONIOENCODING=utf-8"
set "PYTHONPATH=C:\Users\ASUS\Desktop\vision-to-video-agent\src;%PYTHONPATH%"
C:\Users\ASUS\Desktop\vision-to-video-agent\.venv\Scripts\python.exe daemon.py 30
exit /b 0
