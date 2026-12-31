# 在干净的 Windows x64 源码目录中构建。所有工具仅写入本地临时目录。
param([Parameter(Mandatory=$true)][string]$MySQLHome)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$build = Join-Path $root '.local\desk'
$mysql = (Resolve-Path $MySQLHome).Path
if (Test-Path $build) {throw '请使用新的源码工作目录，保留已有 .local\desk 构建结果。'}
function Assert-BuildStep {
    if ($LASTEXITCODE -ne 0) {throw "构建失败，退出码 $LASTEXITCODE"}
}
function Get-PinnedPackage([string]$Name,[string]$Url,[string]$Digest) {
    $file = Join-Path $build "$Name.zip"
    Invoke-WebRequest -Uri $Url -OutFile $file
    if((Get-FileHash $file).Hash -ne $Digest){throw "$Name 校验失败"}
    Expand-Archive -LiteralPath $file -DestinationPath (Join-Path $build $Name)
}
Push-Location $root
try {
    New-Item -ItemType Directory -Path "$build\backend","$build\frontend" | Out-Null
    Copy-Item backend/pom.xml,backend/src "$build\backend" -Recurse
    Copy-Item frontend/src,frontend/public,frontend/*.json,frontend/index.html,frontend/vite.config.ts "$build\frontend" -Recurse
    Set-Location "$build\frontend"
    npm ci --no-audit --no-fund
    Assert-BuildStep
    npm test
    Assert-BuildStep
    npm run build
    Assert-BuildStep
    Set-Location "$build\backend"
    mvn clean verify
    Assert-BuildStep
    Set-Location "$root\ai-service"
    uv sync --locked
    Assert-BuildStep
    uv run --locked pytest -q
    Assert-BuildStep
    Set-Location $root
    python -X utf8 deploy/scripts/fetch_embedding.py
    Assert-BuildStep
    Get-PinnedPackage 'wv' 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.2903.40/microsoft.web.webview2.1.0.2903.40.nupkg' 'EF128016DD1E51C59178C827ED5B8AA3322C57AFA8675D930F8109505542AD74'
    Get-PinnedPackage 'nsis' 'https://downloads.sourceforge.net/project/nsis/NSIS%203/3.13/nsis-3.13.zip' 'BA63DFFC4410EE89193E1CB5A41989991BD77C61068DA17E3156D136B7B0B3D8'
    jlink --add-modules 'java.se,jdk.unsupported,jdk.crypto.ec,jdk.zipfs,jdk.management,jdk.charsets,jdk.naming.dns,jdk.localedata' --include-locales 'en,zh' --strip-debug --no-header-files --no-man-pages --compress=2 --output "$build\jre"
    Assert-BuildStep
    python -X utf8 deploy/desktop/stage.py $mysql
    Assert-BuildStep
    ai-service\.venv\Scripts\python.exe -X utf8 deploy/desktop/prepare.py
    Assert-BuildStep
    $d = "$build\image"
    & "$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /win32icon:.local\desk\mark.ico /utf8output /target:winexe /platform:x64 /codepage:65001 /optimize+ "/out:$d\SmartResume.exe" /r:System.Security.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll "/r:$d\Microsoft.Web.WebView2.Core.dll" "/r:$d\Microsoft.Web.WebView2.WinForms.dll" deploy\desktop\SmartResume.cs
    Assert-BuildStep
    & "$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:exe /platform:x64 /codepage:65001 /optimize+ "/out:$d\boss.exe" /r:System.Drawing.dll /r:System.Windows.Forms.dll "/r:$d\Microsoft.Web.WebView2.Core.dll" "/r:$d\Microsoft.Web.WebView2.WinForms.dll" deploy\desktop\BossCli.cs
    Assert-BuildStep
    Copy-Item deploy\desktop\Boss-Login.cmd $d
    python -X utf8 deploy/desktop/smoke.py $d
    Assert-BuildStep
    & "$build\nsis\nsis-3.13\makensis.exe" /INPUTCHARSET UTF8 /V3 deploy\desktop\setup.nsi
    Assert-BuildStep
    $file = Get-Item "$build\SmartResume-1.2.2-Windows-x64-Setup.exe"
    $out = New-Item -ItemType Directory -Path output/releases -Force
    Copy-Item $file.FullName $out.FullName
    "$((Get-FileHash $file.FullName).Hash.ToLowerInvariant())  $($file.Name)" |
        Set-Content -Encoding ascii (Join-Path $out.FullName ($file.Name+'.sha256'))
} finally { Pop-Location }
