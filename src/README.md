# Build PickSync on Windows

Install RobotStudio 2026 and the .NET 10 SDK. From the repository root, run the following in PowerShell.

```powershell
dotnet --list-sdks
powershell -ExecutionPolicy Bypass -File src/build.ps1
```

If the default SDK is older, pass `-Dotnet` with the path to a .NET 10 `dotnet.exe`. Pass `-RobotStudioBin` with the path to the RobotStudio `Bin` folder for a custom installation. The projects reference ABB assemblies from that folder.

| Output | Purpose |
| --- | --- |
| `Actor/bin/actor/PickSync_Model014_ActorVisionSixM5.dll` | Simulates conveyor motion, vacuum feedback and vision. |
| `Runtime/bin/PickSync_Basic6PortableRuntime014r6.dll` | Supervises each cycle and runs the contact and collision checks in `Monitor/`. |
| `Addin/bin/PickSync_PortableCell014m.dll` | Adds the **Prepare and Run (6 parts)** toolbar command. |

The v1.0.0 build used SDK 10.0.403. The build omits debug symbols and commit IDs so identical source can produce the same Actor DLL in another checkout. Compiler or ABB assembly changes can still change the digest.

The add-in checks the Actor DLL and RAPID bytes against both the installed `PortableCell014.json` and constants in `Addin/AddInMain014.cs`. The RAPID digest also appears in `Addin/PortableProgramPrepare014.cs`. For a custom build, review changed inputs, update the corresponding SHA-256 values, rebuild the add-in, and check the six placements on a fresh virtual station using the [restore guide](../docs/STATION_RESTORE_GUIDE.md).
