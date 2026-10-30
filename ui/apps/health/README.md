# Kain Health

**App ID:** `org.kainos.health`  
**Category:** `health`  
**Status:** `Simulated (Mock Sensors)`  
**Hardware Support:** `Needs real hardware testing (PPG/accelerometer mock in QEMU)`  

## Overview
Fitness and biometric health hub: daily steps, active heart rate, sleep duration, strictly on-device.

## Security & Sandbox
- Capabilities: `storage`
- Sandboxing: Linux namespaces, Landlock filesystem jail, Seccomp-BPF allowlist.
- Telemetry: Zero ads, zero tracking, zero telemetry.
