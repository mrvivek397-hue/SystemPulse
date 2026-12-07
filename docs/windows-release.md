# Build and test SystemPulse 1.2.0 for Windows

The installer and portable ZIP include the app, its Python runtime, Qt, and its visual assets. They target Windows x64. End users can launch SystemPulse without installing Python.

## Build on your Windows laptop

1. In GitHub Desktop, select the **SystemPulse** repository. Click **Fetch origin** and choose **Current branch → feature/windows-release**. If you already have a local copy of the branch, click **Pull origin** when offered.
2. Install [64-bit Python 3.12](https://www.python.org/downloads/windows/) with its Python launcher and [Inno Setup 6](https://jrsoftware.org/isdl.php). Use Inno Setup 6.3 or newer. The final packages do not depend on either tool.
3. In GitHub Desktop, choose **Repository → Show in Explorer**. Type `powershell` in File Explorer's address bar and press **Enter**. Run these commands from the repository folder:

   ```powershell
   py -3.12 --version
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Windows.ps1
   ```

   The execution policy setting applies to this single PowerShell process. The build creates a separate `.venv-build`, runs the tests, checks the extracted portable executable, and writes these files to `release\`:

   - `SystemPulse-Setup-v1.2.0.exe`
   - `SystemPulse-Portable-v1.2.0.zip`
   - `SHA256SUMS.txt`

4. The build automatically checks per-user Inno Setup installations under `%LOCALAPPDATA%\Programs\Inno Setup 6`, as well as system installations and your PATH. For a custom location, pass the full path to `ISCC.exe`:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Build-Windows.ps1 -InnoCompiler "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
   ```

## Verify and test before publishing

1. In PowerShell, enter the release folder and compare the two SHA-256 hashes (case-insensitive) with the matching lines in the checksum file:

   ```powershell
   cd .\release
   Get-Content .\SHA256SUMS.txt
   Get-FileHash .\SystemPulse-Setup-v1.2.0.exe, .\SystemPulse-Portable-v1.2.0.zip -Algorithm SHA256
   ```

2. Close any running SystemPulse windows. Open the setup EXE, select **Create a desktop shortcut**, and finish the wizard. Check that both the Start Menu shortcut and desktop shortcut launch the app. If you already use SystemPulse, sign in with your existing app passphrase. In a clean Windows profile, create a temporary passphrase and check that it is required after restarting.
3. Confirm that CPU, memory, network, storage, and battery behave as expected on your laptop. Switch the theme or the text size, close the app, and reopen it to check that settings persist. Try Windows display scaling at 100% and 150% if your screen supports it.
4. In Windows **Settings → Apps → Installed apps**, uninstall SystemPulse. Confirm the Start Menu shortcut, desktop shortcut, and entry disappear. Reinstall to check that preferences and sign-in were kept.
5. Extract the portable ZIP to a folder. Open `SystemPulse\SystemPulse.exe` inside that folder, with `_internal` beside it. Confirm that it launches and reads the same profile as the installed app. For the best standalone check, use a Windows x64 machine or VM without Python installed.
6. Publish only after the installer checklist passes. The CI job creates downloadable build artifacts without publishing a GitHub Release.

## Where data lives

The installer defaults to `%LOCALAPPDATA%\Programs\SystemPulse` and uses a per-user installation. Both forms keep `preferences.ini` and the local `credentials.sqlite3` database in the existing SystemPulse folder under `%LOCALAPPDATA%\SystemPulse` (typically `%LOCALAPPDATA%\SystemPulse\SystemPulse`). Preferences from older builds migrate on first use. Uninstalling removes the app and shortcuts and keeps those profile files. The portable ZIP contains only program files, so moving the folder to another PC does not transfer the profile.

## Troubleshooting

| Issue | What to check |
|---|---|
| `py -3.12` is unavailable | Install the 64-bit Python 3.12 package and its launcher, then reopen PowerShell. |
| Inno Setup is missing | Install Inno Setup 6.3 or newer, or pass the full path to `ISCC.exe` as shown above. |
| Windows reports an unknown publisher | These builds are unsigned. Test the copy you built yourself or one from the corresponding trusted GitHub Actions run and match its checksum. Leave Windows security settings enabled. |
| The portable EXE fails to open | Extract the entire ZIP first, and keep `_internal` alongside `SystemPulse.exe`. |
| The battery is unavailable | Check the native [battery troubleshooting steps](../README.md#battery-status-on-windows). |
| Local data cannot be opened | Confirm you can write to your own `%LOCALAPPDATA%` and that another tool is not blocking SystemPulse from opening its files. |
| A build or installer test fails | Read the first error in the PowerShell or GitHub Actions output. Old files in the release folder may be from a previous successful build. |
