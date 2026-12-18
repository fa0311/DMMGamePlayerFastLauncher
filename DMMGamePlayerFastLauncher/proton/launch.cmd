@echo off
rem Starts a program after the kernel drivers the games need. dgp-proton runs every program through this.
rem
rem A game protected by CrackProof writes its driver (usrdrv*.sys) into system32 and asks Windows to load it.
rem Wine does not load a driver that way, and the game exits without a window. It does start when the driver
rem is already running as a service, so the drivers the games left are kept in C:\dgpfl-drivers and started first.
if not exist C:\dgpfl-drivers mkdir C:\dgpfl-drivers
for %%f in (C:\dgpfl-drivers\*.sys) do call :start "%%f"
call :run %*
rem The first start of such a game ends here, with a driver that is new. The game is started again with it
set NEW=
for %%f in (C:\windows\system32\usrdrv*.sys) do if not exist "C:\dgpfl-drivers\%%~nxf" (
  copy /y "%%f" C:\dgpfl-drivers >nul
  call :start "%%f"
  set NEW=1
)
if defined NEW call :run %*
exit /b %CODE%

rem The program has ended only once no process of its name is left. Such a game can return before it has
rem written its driver, and the driver would be missed
:run
%*
set CODE=%errorlevel%
:wait
tasklist /fi "imagename eq %~nx1" 2>nul | find /i "%~nx1" >nul || exit /b %CODE%
ping -n 2 127.0.0.1 >nul
goto wait

:start
copy /y %1 C:\windows\system32 >nul 2>&1
sc.exe create %~n1 type= kernel start= demand binPath= C:\windows\system32\%~nx1 >nul 2>&1
sc.exe start %~n1 >nul 2>&1
exit /b
