# Kain Browse

**App ID:** `org.kainos.browse`  
**Category:** `internet`  
**Status:** `Implemented (WebKit engine embedded)`  
**Hardware Support:** `All hardware supported`  

## Overview
Sandboxed web browser with built-in ad/tracker blocking, private tabs, and reader mode.

## Security & Sandbox
- Capabilities: `network, storage`
- Sandboxing: Linux namespaces, Landlock filesystem jail, Seccomp-BPF allowlist.
- Telemetry: Zero ads, zero tracking, zero telemetry.
