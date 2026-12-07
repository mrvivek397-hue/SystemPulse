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

- **Dashboard** shows CPU usage, RAM usage and available memory, battery percentage and charging status, upload and download rates, and uptime. The CPU and RAM graphs keep the most recent 60 seconds of readings.
- **Processes** lists running process names, IDs, and resident memory. Search by name or PID and click the column headings to sort. Resident memory is the process memory currently held in RAM. Some protected processes may expose only a PID.
- **Storage** shows used space, capacity, and filesystem for local volumes.
- **System** shows the computer name, operating system, architecture, processor, and logical processor count.

Upload and download rates come from changes in the system's network byte counters, so they describe traffic rather than the connection's maximum speed. The first reading establishes a baseline. Missing data appears as **Unavailable**, and missing graph readings leave gaps.

## How it works

| File or folder | Purpose |
| --- | --- |
| `main.py` | Starts the Qt application, loads the theme, and opens the main window. |
| `core/metrics.py` | Reads actual values from psutil and the Windows power-status API. It also calculates network rates from consecutive readings. |
| `ui/worker.py` | Reads metrics in a background thread on roughly one-second intervals. Disk and process lists refresh on a slower schedule. This keeps the window responsive while the operating system returns its readings. |
| `ui/window.py` | Displays the dashboard, live graphs, storage and system views, and animated sidebar. |
| `ui/processes.py` | Displays the process table and handles search and sorting. |
| `ui/formatting.py`, `assets/graphite.qss` | Format readings and apply the dark graphite theme. |
| `requirements.txt`, `tests/` | List the dependencies and hold the automated checks. |

## Authentication and data flow

SystemPulse is a local desktop app. It has no authentication components, accounts, server requests, credentials, or tokens. The background worker calls the operating system through psutil and the Windows power-status API, then passes the readings to the window through Qt signals. The app keeps a short graph history in memory and sends no telemetry. Reading network statistics does not require making a network request.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The tests check network-rate calculations, missing metrics, protected process and disk details, Windows charging flag interpretation, process search and sorting, and the app's ability to receive live readings and shut down. The Qt tests run offscreen. Checking the native Windows appearance and readings from physical Windows hardware requires a Windows machine.
