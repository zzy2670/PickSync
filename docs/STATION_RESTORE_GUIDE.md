# Restore the six-pipe cell

Use **RobotStudio 2026 on Windows** with a compatible OmniCore virtual controller. The station carries the IRB 1300 and the saved controller data. The add-in supplies the actor, supervisor, RAPID module and geometry.

## Fetch the matching pair

Download both files from [PickSync v1.0.0](https://github.com/zzy2670/PickSync/releases/tag/v1.0.0). The accompanying SHA256SUMS.txt lists the same digests.

| Release asset | SHA-256 |
| --- | --- |
| [PickSync-workcell-v1.0.0.rspag](https://github.com/zzy2670/PickSync/releases/download/v1.0.0/PickSync-workcell-v1.0.0.rspag) | `13cf1ebd5d0cd9e33830841e7a968231cdaccec2c52970c7cfbe153e747ce8a6` |
| [PickSync-runtime-v1.0.0.rspak](https://github.com/zzy2670/PickSync/releases/download/v1.0.0/PickSync-runtime-v1.0.0.rspak) | `08027fa9ed3c47483909eb11e73d6d73606a74b0155327d0317b6255579a66b2` |

To check local downloads, run this in PowerShell from the PickSync project directory. Adjust `$folder` if your browser saves elsewhere.

```powershell
$folder = Join-Path $HOME 'Downloads'
$manifest = Get-Content -Raw station/manifest.json | ConvertFrom-Json
foreach ($asset in $manifest.downloads) {
    $file = Get-Item -LiteralPath (Join-Path $folder $asset.name) -ErrorAction Stop
    if ($file.Length -ne $asset.bytes -or
        (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne $asset.sha256) {
        throw "Download mismatch for $($asset.name)"
    }
    Write-Output "Verified $($asset.name)"
}
```

To check the internal asset bindings as well, place both packages and SHA256SUMS.txt in the same folder. Run `py -3 scripts/verify_repo.py --assets "$folder"` with Git and ffprobe on PATH.

## Session launcher

With RobotStudio closed, run the following commands from the repository root. The launcher loads the add-in for one session. Disable any installed copy first.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/Start-RobotStudio.ps1 -CheckOnly
powershell -ExecutionPolicy Bypass -File scripts/Start-RobotStudio.ps1
```

Use `-RuntimePackage` for a package outside Downloads. To load the local DLLs after building, append `-FromBuild` to both commands. The launcher checks the Actor and RAPID hashes before starting RobotStudio.

## Restore and run

1. Close any virtual controller from a previous copy. In RobotStudio, use **Unpack & Work** on the station file and choose an empty directory. Keep the restored controller mapped to the station.
2. If launching RobotStudio directly without the session launcher, install the `.rspak` through the add-in package interface and restart if prompted.
3. Open the original unarmed scene. Check that the mapped **virtual** controller is in Auto, the simulation is stopped at time zero and virtual I/O is zero.
4. Select **Prepare and Run (6 parts)** once on the user toolbar. The command validates the station and controller, resolves asset paths and prepares the batch.
5. Look beside the station directory for `Runs`. A complete batch has six cycle rows, four contact or release events per pipe, six different slot indices from 0 through 5, zero RAPID errors and a normal stop. Expect individual timings to vary with infeed offsets.

If the toolbar displays **Run blocked**, retain the log and run directory. Check the initial state, controller mapping and package hashes. Restore a fresh initial scene before trying again. If the command is missing, check add-in registration and restart RobotStudio. The archived results predate repackaging and cover the source cell and a separate restored station using the runtime DLL directly. Station restore, add-in installation and execution of the renamed binaries remain untested for v1.0.0. The System001 folder and controller identity are unchanged. If the saved media paths do not resolve, locate RobotOS 13.2.0, RobotControl 7.15.4, FlexPendant 1.16.1 and Robots 1.15.1 in your local ABB installation.

## Inspect the model or rebuild

The [geometry manifest](../station/manifest.json) maps 31 named instances to 14 distinct STL files and lists the robot library separately. Paths start at `package_root` inside the runtime archive. The [RAPID module](../rapid/production.mod) matches the runtime copy byte for byte. The station backup uses controller line endings.

Follow the [.NET 10 build instructions](../src/README.md) to compile the actor, runtime and add-in. Keep the original package intact for replay. A rebuilt DLL can change its hash, which requires updating the associated bindings and validating the modified cell separately.
