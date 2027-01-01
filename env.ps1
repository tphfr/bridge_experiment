$root      = $PSScriptRoot
$wsInstall = Join-Path $root "install"
$pixiLib   = Join-Path $root ".pixi\envs\default\Library"

# Ensure Pixi environment variables are active even if not already in `pixi shell`
if (-not $env:CONDA_PREFIX -and (Test-Path (Join-Path $root ".pixi\envs\default"))) {
    pixi shell
}

# Add built packages to AMENT_PREFIX_PATH and PYTHONPATH
if (Test-Path $wsInstall) {
    $pkgDirs = Get-ChildItem -Path $wsInstall -Directory | ForEach-Object { $_.FullName }
    $env:AMENT_PREFIX_PATH = ($pkgDirs + @($pixiLib, $env:AMENT_PREFIX_PATH) | Where-Object { $_ }) -join ";"

    $pyDirs = Get-ChildItem -Path $wsInstall -Directory | ForEach-Object {
        Join-Path $_.FullName "Lib\site-packages"
    } | Where-Object { Test-Path $_ }
    $env:PYTHONPATH = ($pyDirs + @($env:PYTHONPATH) | Where-Object { $_ }) -join ";"
}