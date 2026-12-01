# Installs (or updates) prose on Windows with one line in PowerShell:
#
#   irm https://raw.githubusercontent.com/matthewwdavis/prose/main/install.ps1 | iex
#
# It downloads the newest release into a temporary folder and runs that release's
# install-windows.bat, the same installer the README's step-by-step install uses, then deletes
# the temporary folder. A file downloaded this way isn't marked as coming from the internet, so
# Windows doesn't show its "protected your PC" warning.
#
# For testing: PROSE_ZIP_URL (where to download the release from, instead of GitHub's newest);
# the installer's own settings (PROSE_ENV, PROSE_NO_OPEN...) pass through to it.
#
# Everything runs inside one script block, so an error stops this script without closing the
# PowerShell window it was pasted into.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'   # Invoke-WebRequest is many times slower while drawing its progress bar
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    $url = if ($env:PROSE_ZIP_URL) { $env:PROSE_ZIP_URL } else { 'https://github.com/matthewwdavis/prose/releases/latest/download/prose.zip' }
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('prose-install-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $tmp | Out-Null
    try {
        Write-Host ''
        Write-Host '==> Downloading the newest prose'
        $zip = Join-Path $tmp 'prose.zip'
        Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
        Expand-Archive -Path $zip -DestinationPath $tmp
        $dir = Get-ChildItem -Path $tmp -Directory -Filter 'prose-*' | Select-Object -First 1
        $bat = if ($dir) { Join-Path $dir.FullName 'install-windows.bat' } else { $null }
        if (-not $bat -or -not (Test-Path $bat)) {
            throw "The download didn't contain install-windows.bat; please report this (see the README's Feedback section)."
        }
        & $bat
    }
    finally {
        Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
    }
}
