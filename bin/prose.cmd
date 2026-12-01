@echo off
rem Start prose on Windows (from the project folder, with Python from its conda environment,
rem "prose": environment.yml): PROSE_PYTHON if it's set, else the environment wherever conda keeps
rem it, else the Python on the PATH. pythonw opens no console window.
setlocal
cd /d "%~dp0.."
set "PY=%PROSE_PYTHON%"
if not defined PY if defined CONDA_EXE (
  for %%F in ("%CONDA_EXE%") do if exist "%%~dpF..\envs\prose\pythonw.exe" set "PY=%%~dpF..\envs\prose\pythonw.exe"
)
if not defined PY (
  for %%R in ("%USERPROFILE%\miniforge3" "%USERPROFILE%\miniconda3" "%USERPROFILE%\anaconda3" "%LOCALAPPDATA%\miniforge3" "%LOCALAPPDATA%\miniconda3" "%LOCALAPPDATA%\anaconda3" "%ProgramData%\miniforge3" "%ProgramData%\miniconda3" "%ProgramData%\anaconda3") do (
    if not defined PY if exist "%%~R\envs\prose\pythonw.exe" set "PY=%%~R\envs\prose\pythonw.exe"
  )
)
if not defined PY set "PY=pythonw"
start "" "%PY%" -m prose %*
