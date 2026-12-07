# SystemPulse 1.2

SystemPulse is a Windows desktop app for monitoring your computer in real time. It reads local system counters without changing system settings or requiring administrator privileges.

## Install or run on Windows

Use the SystemPulse setup EXE for a per-user installation, or extract the portable ZIP and open `SystemPulse.exe` with its `_internal` folder intact. Both forms include Python and Qt. For release candidates, download the artifact from the matching [Windows release packages workflow](https://github.com/mrvivek397-hue/SystemPulse/actions/workflows/windows-release.yml).

[Build, checksum, and test the Windows installer](docs/windows-release.md)

## Run from source

Install [Python 3.12](https://www.python.org/downloads/windows/) with the Python launcher. Open PowerShell in the SystemPulse repository directory and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

The first command makes a private Python environment for this project. The second installs the dependencies into that environment. The third opens the app. These commands work without activating the environment.

## What you can monitor

- **Overview** shows CPU usage, RAM usage and available memory, battery percentage and charging status, upload and download rates, and uptime. The dashboard also shows live sparklines. In **System Activity**, choose **CPU & memory** or **Network**, then select **60 seconds** or **5 minutes**. Hover over the chart to see the nearest recorded sample. CPU and memory use a percentage scale with guides at 80% and 90%. Network has its own throughput scale.
- **Processor**, **Memory**, and **Network** open focused live charts.
- **Processes** lists running process names, IDs, and resident memory. Search by name or PID and click the column headings to sort. Resident memory is the process memory currently held in RAM. Some protected processes may expose only a PID.
- **Storage** shows used space, capacity, and filesystem for local volumes. The dashboard card totals the volumes the app can read.
- **System** shows the computer name, operating system, architecture, processor, logical processor count, and memory capacity.

Upload and download rates come from changes in the system's network byte counters, so they describe traffic rather than the connection's maximum speed. The first reading establishes a baseline. If an adapter appears, disappears, or resets its counters, the chart leaves a gap until it has two comparable readings.

### Battery status on Windows

SystemPulse reads the percentage from Windows' [GetSystemPowerStatus](https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-getsystempowerstatus). When that API doesn't provide all the battery details, SystemPulse checks [SystemBatteryState](https://learn.microsoft.com/windows/win32/api/winnt/ns-winnt-system_battery_state) for battery presence, AC power, and charging. A known charging state can appear alongside an unavailable percentage. A desktop without a battery or a device with unsupported battery reporting can show **Unavailable**.

If Windows Settings shows a battery percentage but SystemPulse does not, this PowerShell command checks a separate Windows battery provider. It prints only battery percentage and status:

```powershell
Get-CimInstance -ClassName Win32_Battery | Select-Object EstimatedChargeRemaining, BatteryStatus
```

## Settings

Use **Settings** to change dark or light appearance, text size (13–18 px), byte units, refresh interval (0.5–5 seconds), glass effects, and animations. The sun or moon button switches appearance directly. Preferences are saved locally. The sidebar collapses automatically on narrow windows, and Overview scrolls when its cards and charts need more room.

Decimal units are the default. **1 KB = 1,000 bytes**, **1 MB = 1,000,000 bytes**, and **1 GB = 1,000,000,000 bytes**. Switch to binary units to use multiples of 1,024 and the corresponding KiB, MiB, and GiB labels. The setting applies to memory, disk, network rates, process memory, system information, chart axes and hover values.

Fonts and icons are bundled locally. [Manrope license](assets/fonts/OFL.txt) · [Inter license](assets/fonts/Inter-OFL.txt) · [Lucide license](assets/lucide/LICENSE)

## How it works

| File or folder | Purpose |
| --- | --- |
| `main.py` | Starts the Qt application, loads the bundled font, theme, and icon, and opens the main window. |
| `core/metrics.py` | Reads actual values from psutil and the Windows power-status API. It also calculates network rates from consecutive readings. |
| `ui/worker.py` | Reads metrics in a background thread at the chosen refresh interval. Disk and process lists refresh on a slower schedule. This keeps the window responsive while the operating system returns its readings. |
| `ui/window.py` | Connects the monitor to the pages and manages navigation and appearance preferences. |
| `ui/dashboard.py`, `ui/charts.py` | Build the responsive dashboard and render actual timestamped readings. |
| `ui/theme.py`, `assets/amber.qss` | Paint the glass surfaces and define the application palette and typography. |
| `ui/processes.py` | Displays the process table and handles search and sorting. |
| `ui/formatting.py` | Formats raw bytes, rates, and durations consistently. |
| `requirements.txt`, `tests/` | List the dependencies and hold the automated checks. |

## Authentication and data flow

On first launch, create and confirm a SystemPulse passphrase of 12–128 characters. Use it again each time you open the application. Choose a passphrase you use only for SystemPulse.

Sign-in works offline. SystemPulse stores a randomly salted scrypt verifier in a SQLite file named `credentials.sqlite3` in its per-user local application data folder. It does not store the original passphrase or use accounts, access tokens, or server requests. Repeated incorrect attempts cause a short wait in the current sign-in window.

The sign-in screen protects access through the app interface. Anyone who can modify files under the same Windows profile can reset it. If you forget the passphrase, close SystemPulse and rename its `credentials.sqlite3` file in the same local data folder as your preferences (typically `%LOCALAPPDATA%\SystemPulse\SystemPulse`). The next launch will let you create a new passphrase.

After sign-in, the background worker calls the operating system through psutil and the Windows power-status API, then passes the readings to the window through Qt signals. The app keeps a short graph history in memory and sends no telemetry.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The tests check decimal and binary unit boundaries, network-rate calculations, missing metrics, protected process and disk details, Windows battery fallback and missing-battery handling, process search and sorting, chart range and hover accuracy, compact navigation, appearance preferences, and the app's ability to receive live readings and shut down. The Qt tests run offscreen. Checking the native Windows appearance and readings from physical Windows hardware requires a Windows machine.
