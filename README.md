# SystemPulse

SystemPulse is a Windows desktop app for monitoring your computer in real time. It reads local system counters without changing system settings or requiring administrator privileges.

## Install and launch on Windows

Install [Python 3.12](https://www.python.org/downloads/windows/) with the Python launcher. Open PowerShell in the SystemPulse repository directory and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

The first command makes a private Python environment for this project. The second installs the dependencies into that environment. The third opens the app. These commands work without activating the environment.

## What you can monitor

- **Dashboard** shows CPU usage, RAM usage and available memory, battery percentage and charging status, upload and download rates, and uptime. The dashboard also shows live sparklines. In **Performance history**, choose **CPU & memory** or **Network**, then select **60 sec** or **5 min**. Hover over the chart to see the nearest recorded sample. CPU and memory use a percentage scale with guides at 80% and 90%. Network has its own throughput scale.
- **Processes** lists running process names, IDs, and resident memory. Search by name or PID and click the column headings to sort. Resident memory is the process memory currently held in RAM. Some protected processes may expose only a PID.
- **Storage** shows used space, capacity, and filesystem for local volumes. The dashboard card totals the volumes the app can read.
- **System** shows the computer name, operating system, architecture, processor, and logical processor count.

Upload and download rates come from changes in the system's network byte counters, so they describe traffic rather than the connection's maximum speed. The first reading establishes a baseline. Missing data appears as **Unavailable**, and missing graph readings leave gaps.

## Appearance

The sidebar can be collapsed with the button next to the SystemPulse logo. At smaller window widths, the sidebar compacts automatically and the dashboard reflows into two columns. Scroll down to reach charts and system information.

Open **Appearance** in the sidebar to turn off **Glass effects** for solid panels and a flat background, or enable **Reduce motion** to skip startup, navigation, and sidebar transitions. The app remembers both preferences. The background texture is cached at the current window size and pixel density. Qt handles Windows display scaling.

Manrope is bundled in regular and semibold weights under the [SIL Open Font License](assets/fonts/OFL.txt). The navigation and status icons are from [Lucide](https://lucide.dev/) and their [license is included](assets/lucide/LICENSE). The SystemPulse waveform artwork is original and provided as both SVG and a multi-size Windows ICO.

## How it works

| File or folder | Purpose |
| --- | --- |
| `main.py` | Starts the Qt application, loads the bundled font, theme, and icon, and opens the main window. |
| `core/metrics.py` | Reads actual values from psutil and the Windows power-status API. It also calculates network rates from consecutive readings. |
| `ui/worker.py` | Reads metrics in a background thread on roughly one-second intervals. Disk and process lists refresh on a slower schedule. This keeps the window responsive while the operating system returns its readings. |
| `ui/window.py` | Connects the monitor to the pages and manages navigation and appearance preferences. |
| `ui/dashboard.py`, `ui/charts.py` | Build the responsive dashboard and render actual timestamped readings. |
| `ui/theme.py`, `assets/reeded.qss` | Paint the glass surfaces and define the application palette and typography. |
| `ui/processes.py` | Displays the process table and handles search and sorting. |
| `ui/formatting.py`, `assets/graphite.qss` | Format readings and apply the dark graphite theme. |
| `requirements.txt`, `tests/` | List the dependencies and hold the automated checks. |

## Authentication and data flow

On first launch, create and confirm a SystemPulse passphrase of 12–128 characters. Use it again each time you open the application. Choose a passphrase you use only for SystemPulse.

Sign-in works offline. SystemPulse stores a randomly salted scrypt verifier in a SQLite file named `credentials.sqlite3` in its per-user local application data folder. It does not store the original passphrase or use accounts, access tokens, or server requests. Repeated incorrect attempts cause a short wait in the current sign-in window.

The sign-in screen protects access through the app interface. Anyone who can modify files under the same Windows profile can reset it. If you forget the passphrase, close SystemPulse and rename its `credentials.sqlite3` file in the app's local data folder (typically `%LOCALAPPDATA%\SystemPulse\SystemPulse`). The next launch will let you create a new passphrase.

After sign-in, the background worker calls the operating system through psutil and the Windows power-status API, then passes the readings to the window through Qt signals. The app keeps a short graph history in memory and sends no telemetry.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The tests check network-rate calculations, missing metrics, protected process and disk details, Windows charging flag interpretation, process search and sorting, chart range and hover accuracy, compact navigation, appearance preferences, and the app's ability to receive live readings and shut down. The Qt tests run offscreen. Checking the native Windows appearance and readings from physical Windows hardware requires a Windows machine.
