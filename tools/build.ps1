$ErrorActionPreference = "Stop"

uv run --no-sync python .\tools\licenses.py LICENSE assets\license\LICENSE

Remove-Item -Path "build" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path "dist" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path "*.spec" -Force -ErrorAction SilentlyContinue

uv run --no-sync pyinstaller DMMGamePlayerFastLauncher\DMMGamePlayerFastLauncher.py --noconsole --onefile --collect-all customtkinter --collect-all selenium --icon assets\icons\DMMGamePlayerFastLauncher.ico

Copy-Item -Path "dist\DMMGamePlayerFastLauncher.exe" -Destination "windows" -Force
Copy-Item -Path "assets" -Destination "windows" -Force -Recurse

$version = (Select-String -Path "DMMGamePlayerFastLauncher\static\env.py" -Pattern 'VERSION = "v([^"]+)"').Matches[0].Groups[1].Value
$inno = @("$env:LOCALAPPDATA\Programs\Inno Setup 6", "${env:ProgramFiles(x86)}\Inno Setup 6") | Where-Object { Test-Path "$_\ISCC.exe" } | Select-Object -First 1

Invoke-WebRequest -Uri "https://raw.githubusercontent.com/kira-96/Inno-Setup-Chinese-Simplified-Translation/refs/heads/main/ChineseSimplified.isl" -OutFile "$inno\Languages\ChineseSimplified.isl"
$iscc = Start-Process "$inno\ISCC.exe" "/DMyAppVersion=$version setup.iss" -Wait -NoNewWindow -PassThru
if ($iscc.ExitCode -ne 0) { throw "ISCC failed" }

Compress-Archive -Path "windows\*" -DestinationPath "dist\DMMGamePlayerFastLauncher.zip" -Force
