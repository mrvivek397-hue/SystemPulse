# Changelog

## 1.2.0

- Redesigned the dashboard with a cream sidebar, warm glass panels, amber lighting, and Manrope and Inter typography.
- Added dedicated processor, memory, and network views, 60-second and 5-minute activity history, and a responsive overview with live sparklines.
- Added persistent appearance, font-size, decimal or binary units, refresh interval, animations, and glass settings.
- Standardized byte conversions across cards, tables, system information and charts.
- Added a Windows battery-status fallback and updated the waveform branding and taskbar icon.
- Preserved offline sign-in and read-only local monitoring.
- Fixed clipped text and chart controls at larger font sizes, improved contrast over the amber glow, and paused chart redraws while Overview is hidden.
- Prevented false network spikes when adapters change, and retained known Windows charging state when percentage is unavailable.
- Added a standalone Windows x64 portable ZIP, a per-user Inno Setup installer, executable version metadata, and a Windows CI job that builds, tests, and checksums both packages.
- Moved preferences into local application data beside the existing sign-in database and preserved settings from earlier builds.
