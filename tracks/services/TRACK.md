# Track: System Services & Reliability

**Track Owner:** Principal Reliability Engineer  
**Status:** Active  
**License:** Apache-2.0  

## Scope & Deliverables
- Minimal Rust init daemon (`kain-init`) with cgroup supervision and dependency resolution.
- Dual-slot A/B partition update daemon (`kain-update`) with 3-strike automatic rollback watchdog.
- Power & thermal daemon (`kain-power`) with governor switching and emergency throttling.
- Network broker (`kain-network`) with per-app network controls and built-in firewall.
- Notification daemon (`kain-notifications`) with priority routing to Pulse Pill and overlay.
- OS Time Machine: visual snapshots of system state, Forge mods, and user data.
