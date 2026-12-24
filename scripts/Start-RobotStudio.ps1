param(
    [string]$RuntimePackage,
    [string]$RobotStudioExe = (Join-Path ${env:ProgramFiles(x86)} 'ABB\RobotStudio 2026\Bin\RobotStudio.exe'),
    [switch]$FromBuild,
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$station = Join-Path $root 'station'
$manifest = Get-Content -LiteralPath (Join-Path $station 'manifest.json') -Raw | ConvertFrom-Json
$package = $manifest.downloads | Where-Object { $_.name -like '*.rspak' }
if (!$RuntimePackage) { $RuntimePackage = Join-Path $HOME "Downloads\$($package.name)" }
$archive = Get-Item -LiteralPath $RuntimePackage
if ($archive.Length -ne $package.bytes -or (Get-FileHash -LiteralPath $archive.FullName).Hash -ne $package.sha256) {
    throw "Runtime package mismatch. Use $($package.name) from $($manifest.release)"
}
if (!$CheckOnly -and !(Test-Path -LiteralPath $RobotStudioExe -PathType Leaf)) {
    throw 'Supply -RobotStudioExe with the installed RobotStudio 2026 executable path.'
}

# The add-in resolves Runtime014 paths relative to its parent directory.
Add-Type -AssemblyName System.IO.Compression.FileSystem
$tempRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$stage = Join-Path $tempRoot ('PickSync-' + [guid]::NewGuid().ToString('N'))
$runtime = Join-Path $stage 'Runtime014'
$descriptor = Join-Path $runtime 'PickSync.PortableCell.rsaddin'
$launched = $false
try {
    [void][IO.Directory]::CreateDirectory((Join-Path $runtime 'geometry'))
    $zip = [IO.Compression.ZipFile]::OpenRead($archive.FullName)
    try {
        $prefix = $manifest.package_root + 'Runtime014/'
        foreach ($entry in $zip.Entries) {
            if (!$entry.FullName.StartsWith($prefix, [StringComparison]::Ordinal)) { continue }
            $name = $entry.FullName.Substring($prefix.Length)
            if ($name -match '^(geometry/([a-f0-9]{64}\.stl|IRB1300_7_140\.rslib)|prior_ids\.json|PickSync_\w+\.dll)$') {
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, (Join-Path $runtime $name))
            }
        }
    } finally { $zip.Dispose() }

    Copy-Item -LiteralPath (Join-Path $station 'PickSync.PortableCell.rsaddin') -Destination $descriptor
    Copy-Item -LiteralPath (Join-Path $station 'actor_config.json') -Destination $runtime
    Copy-Item -LiteralPath (Join-Path $root 'rapid/production.mod') -Destination $runtime
    $config = Join-Path $runtime 'PortableCell014.json'
    Copy-Item -LiteralPath (Join-Path $station 'portable_cell.json') -Destination $config
    $cell = Get-Content -LiteralPath $config -Raw | ConvertFrom-Json
    [xml]$addin = Get-Content -LiteralPath $descriptor -Raw
    $dlls = @{
        'Addin/bin' = $addin.RobotStudioAddIn.Assembly.FileName
        'Runtime/bin' = 'PickSync_Basic6PortableRuntime014r6.dll'
        'Actor/bin/actor' = Split-Path $cell.assets.ActorDll.path -Leaf
    }
    foreach ($folder in $dlls.Keys) {
        $name = $dlls[$folder]
        if ($FromBuild) {
            Copy-Item -LiteralPath (Join-Path $root "src/$folder/$name") -Destination $runtime -Force
        }
        $file = Join-Path $runtime $name
        if ([Reflection.AssemblyName]::GetAssemblyName($file).Name + '.dll' -ne $name) {
            throw "Unexpected assembly identity in $file"
        }
    }
    $assets = @($cell.assets.PSObject.Properties.Value) + @($cell.geometry.PSObject.Properties.Value) + @($cell.robotLibrary)
    foreach ($asset in $assets) {
        if ($asset.path -notmatch '^Runtime014/(geometry/)?[\w-]+\.(dll|json|mod|stl|rslib)$') {
            throw "Unexpected asset path: $($asset.path)"
        }
        if ((Get-FileHash -LiteralPath (Join-Path $stage $asset.path)).Hash -ne $asset.sha256) {
            throw "Asset mismatch: $($asset.path)"
        }
    }
    if ($CheckOnly) {
        Write-Output 'PickSync runtime verified. RobotStudio was not started.'
        return
    }
    Write-Output "Runtime files: $stage"
    Start-Process -FilePath $RobotStudioExe -ArgumentList ('/addin:"' + $descriptor + '"') -WorkingDirectory $runtime -WindowStyle Normal
    $launched = $true
} finally {
    if (!$launched -and (Test-Path -LiteralPath $stage)) {
        $resolved = (Resolve-Path -LiteralPath $stage).ProviderPath
        if ($resolved -eq $stage -and (Split-Path $resolved -Leaf) -match '^PickSync-[0-9a-f]{32}$') {
            Remove-Item -LiteralPath $resolved -Recurse -Force
        }
    }
}
