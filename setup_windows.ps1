$ErrorActionPreference = "Stop"

$AppRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
& cmd.exe /c "`"$AppRoot\run_app.bat`" --setup-only"
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
