# Delivery backlog
Evidence paths are destinations until reviewed. Each milestone requires the preceding exit review. M12 also requires a fresh clone.
ID | title | owner role | status | depends on | acceptance test | evidence path | notes
---|---|---|---|---|---|---|---
M0-01 | Inventory toolchains | Principal Architect | review | - | Record WSL distro, both QEMU versions, cross compilers, Rust and launch a Playwright browser | evidence/M0-01/ | S3
M0-02 | Retest host suites | QA and Release | doing | M0-01 | Reconcile collected counts with failures and skips per runner | evidence/M0-02/ | S3
M0-03 | Rebuild laptop live media | Boot and Kernel | review | M0-01 | Reach login via OVMF and save serial output | evidence/M0-03/ | S3
M0-04 | Boot x86 tablet | Boot and Kernel | doing | M0-01 | Record shell time, services and image bytes | evidence/M0-04/ | S3
M0-05 | Boot ARM tablet | Boot and Kernel | review | M0-01 | Capture both panel variants and inspect serial errors | evidence/M0-05/ | S3
M0-06 | Boot ARM phone | Boot and Kernel | review | M0-01 | Check login and launcher in the guest | evidence/M0-06/ | S3
M0-07 | Capture shell matrix | Design Systems Lead | todo | M0-01 | Inspect twelve captures for collisions | evidence/M0-07/ | S3
M0-08 | Capture app matrix | Design Systems Lead | todo | M0-01 | List every missing screen or theme at six sizes | evidence/M0-08/ | S3
M0-09 | Trace visible data | Principal Architect | todo | M0-01 | Map labels and icons to providers or flag fabricated values | evidence/M0-09/ | S3
M0-10 | Search source for stubs | Principal Architect | todo | M0-01 | Classify every matching production path | evidence/M0-10/ | S3
M0-11 | Inventory image dependencies | Security | todo | M0-01 | Compare SBOM to staged payloads | evidence/M0-11/ | S3
M0-12 | Check advisories | Security | todo | M0-01 | List affected versions and scan failures | evidence/M0-12/ | S3
M0-13 | Exercise guest access controls | Security | todo | M0-01 | Record denials in isolated VM | evidence/M0-13/ | S3
M0-14 | Measure idle load | Performance and Efficiency | todo | M0-01 | Record RSS and CPU after quiescence | evidence/M0-14/ | S3
M0-15 | Measure first interaction | Performance and Efficiency | todo | M0-01 | Collect boot, launch and frame timestamps | evidence/M0-15/ | S3
M0-16 | Research platform choices | Principal Architect | todo | M0-01 | Check dated primary sources against decision table | evidence/M0-16/ | S15
M0-17 | Reconcile baseline | QA and Release | todo | M0-16 | Rank defects and document missing runs | evidence/M0-17/ | S3
M1-01 | Archive Tk runtime | Principal Architect | todo | M0-17 | Cold boot without importing legacy modules | evidence/M1-01/ | S1
M1-02 | Consolidate auth core | Principal Architect | todo | M1-01 | Trace all clients to one service | evidence/M1-02/ | S1
M1-03 | Audit product claims | Principal Architect | todo | M1-02 | Require evidence for public comparisons | evidence/M1-03/ | S1
M1-04 | Compare base distributions | Principal Architect | todo | M1-03 | Compare cold build size and boot timings | evidence/M1-04/ | S4
M1-05 | Compare UI stacks | Principal Architect | todo | M1-04 | Measure memory and first draw on identical scenes | evidence/M1-05/ | S4
M1-06 | Define user journeys | Design Systems Lead | todo | M1-05 | Walk phone, tablet and desktop personas | evidence/M1-06/ | S19
M1-07 | Map navigation | Design Systems Lead | todo | M1-06 | Trace return paths from each destination | evidence/M1-07/ | S19
M1-08 | Publish Obsidian Neon tokens | Design Systems Lead | todo | M1-07 | Compare generated colors and spacing with source | evidence/M1-08/ | S2
M1-09 | Draw icon grid | Design Systems Lead | todo | M1-08 | Inspect all glyphs at 16 and 32 px | evidence/M1-09/ | S2
M1-10 | Review copy deck | Design Systems Lead | todo | M1-09 | Exercise empty and recoverable error states | evidence/M1-10/ | S19
M1-11 | Prototype critical flows | Design Systems Lead | todo | M1-10 | Review three form factors before implementation | evidence/M1-11/ | S19
M1-12 | Calibrate design rubric | Design Systems Lead | todo | M1-11 | Score alignment and legibility independently | evidence/M1-12/ | S19
M1-13 | Script usability checks | Design Systems Lead | todo | M1-12 | Replay twenty journeys with pass criteria | evidence/M1-13/ | S19
M1-14 | Configure CI | QA and Release | todo | M1-13 | Reject a deliberately failing fixture | evidence/M1-14/ | S16
M2-01 | Trace firmware handoff | Boot and Kernel | todo | M1-14 | Log kernel entry on both architectures | evidence/M2-01/ | S6
M2-02 | Minimize kernel config | Boot and Kernel | todo | M2-01 | Diff enabled drivers against device inventory | evidence/M2-02/ | S6
M2-03 | Package early init | Boot and Kernel | todo | M2-02 | Boot with no network and read init timestamps | evidence/M2-03/ | S6
M2-04 | Implement kain-init supervision | Boot and Kernel | todo | M2-03 | Recover from service exit without restart storm | evidence/M2-04/ | S6
M2-05 | Validate A/B slots | Boot and Kernel | todo | M2-04 | Recover previous slot after interrupted VM update | evidence/M2-05/ | S6
M2-06 | Detect device profile | Boot and Kernel | todo | M2-05 | Replay touch, lid and display fixtures | evidence/M2-06/ | S5
M2-07 | Handle hotplug | Boot and Kernel | todo | M2-06 | Switch profile without losing session state | evidence/M2-07/ | S5
M2-08 | Restore heartbeat reference | Graphics and Shell | todo | M2-07 | Load supplied canvas offline without Tk | evidence/M2-08/ | S10
M2-09 | Export golden frames | QA and Release | todo | M2-08 | Repeat timed exports with matching hashes | evidence/M2-09/ | S10
M2-10 | Align boot waveform | Graphics and Shell | todo | M2-09 | Compare peak position at fixed timestamps | evidence/M2-10/ | S10
M2-11 | Align brand and HUD | Graphics and Shell | todo | M2-10 | Inspect text bounds on portrait and landscape | evidence/M2-11/ | S10
M2-12 | Measure boot fidelity | QA and Release | todo | M2-11 | Compare reference SSIM against spec threshold | evidence/M2-12/ | S10
M3-01 | Constrain window bounds | Graphics and Shell | todo | M2-12 | Resize and snap without clipping title bars | evidence/M3-01/ | S8
M3-02 | Restore focus stacking | Graphics and Shell | todo | M3-01 | Cycle windows and check keyboard recipient | evidence/M3-02/ | S8
M3-03 | Adapt phone home | Graphics and Shell | todo | M3-02 | Launch each grid icon using touch | evidence/M3-03/ | S5
M3-04 | Adapt tablet dock | Graphics and Shell | todo | M3-03 | Rotate with two apps open | evidence/M3-04/ | S5
M3-05 | Adapt desktop workspace | Graphics and Shell | todo | M3-04 | Switch spaces and restore active app | evidence/M3-05/ | S5
M3-06 | Handle edge gestures | Graphics and Shell | todo | M3-05 | Cancel partial back swipe without navigation | evidence/M3-06/ | S8
M3-07 | Route keyboard input | Graphics and Shell | todo | M3-06 | Type and delete text using guest layout | evidence/M3-07/ | S8
M3-08 | Route stylus input | Graphics and Shell | todo | M3-07 | Verify pressure and palm event handling | evidence/M3-08/ | S8
M3-09 | Build notification center | Graphics and Shell | todo | M3-08 | Dismiss and persist channel selection | evidence/M3-09/ | S8
M3-10 | Connect quick settings | Graphics and Shell | todo | M3-09 | Check each toggle against service state | evidence/M3-10/ | S8
M3-11 | Implement widgets | Graphics and Shell | todo | M3-10 | Refresh real data and test unavailable state | evidence/M3-11/ | S8
M3-12 | Wire share intents | Graphics and Shell | todo | M3-11 | Persist chooser defaults and undo selection | evidence/M3-12/ | S8
M3-13 | Schedule themes | Graphics and Shell | todo | M3-12 | Check contrast after automatic switch | evidence/M3-13/ | S8
M3-14 | Review shutdown motion | Graphics and Shell | todo | M3-13 | Verify reduced motion path and clean shutdown | evidence/M3-14/ | S8
M3-15 | Persist network profiles | Platform Services | todo | M3-14 | Reconnect after simulated outage | evidence/M3-15/ | S6
M3-16 | Route audio | Platform Services | todo | M3-15 | Switch virtual sink during playback | evidence/M3-16/ | S6
M3-17 | Manage power states | Platform Services | todo | M3-16 | Resume VM and verify monotonic clock | evidence/M3-17/ | S6
M3-18 | Validate IPC credentials | Platform Services | todo | M3-17 | Reject wrong user on private service | evidence/M3-18/ | S6
M3-19 | Mount removable storage | Platform Services | todo | M3-18 | Unmount a virtual volume after file close | evidence/M3-19/ | S6
M4-01 | Integrate authd | Security | todo | M3-19 | Unlock from guest using enrolled test account | evidence/M4-01/ | S7
M4-02 | Connect PAM | Security | todo | M4-01 | Reject invalid session on guest console | evidence/M4-02/ | S7
M4-03 | Connect polkit | Security | todo | M4-02 | Cancel privileged operation without side effects | evidence/M4-03/ | S7
M4-04 | Exercise virtual fingerprint | Security | todo | M4-03 | Enroll and remove a virtual finger | evidence/M4-04/ | S7
M4-05 | Connect passkeys | Security | todo | M4-04 | Complete local virtual authenticator sign-in | evidence/M4-05/ | S7
M4-06 | Broker resource access | Security | todo | M4-05 | Revoke camera permission during capture | evidence/M4-06/ | S7
M4-07 | Isolate private space | Security | todo | M4-06 | Check locked profile cannot expose files | evidence/M4-07/ | S7
M4-08 | Default network policy | Security | todo | M4-07 | Check denied app has no egress | evidence/M4-08/ | S7
M4-09 | Handle VPN outage | Security | todo | M4-08 | Check restricted profile stays disconnected | evidence/M4-09/ | S7
M4-10 | Inspect offline defaults | Security | todo | M4-09 | Capture first boot egress on private network | evidence/M4-10/ | S7
M4-11 | Review threats | Security | todo | M4-10 | Link each trust boundary to a regression | evidence/M4-11/ | S7
M4-12 | Exercise virtual TPM | Security | todo | M4-11 | Verify enrollment persists over VM reboot | evidence/M4-12/ | S6
M4-13 | Encrypt test volume | Security | todo | M4-12 | Recover disposable LUKS2 image with recovery key | evidence/M4-13/ | S6
M4-14 | Check verified boot | Security | todo | M4-13 | Confirm unsigned fixture is rejected | evidence/M4-14/ | S6
M4-15 | Guard lock screen | Security | todo | M4-14 | Reject unauthenticated app shortcuts | evidence/M4-15/ | S7
M4-16 | Bind privacy indicators | Security | todo | M4-15 | Compare mic and camera indicators to live sessions | evidence/M4-16/ | S7
M4-17 | Separate graphical user | Security | todo | M4-16 | Verify launcher and apps run without UID zero | evidence/M4-17/ | S7
M5-01 | Index SaveIt library | Files and Photos | todo | M4-17 | Measure listing of ten thousand files | evidence/M5-01/ | S9
M5-02 | Search filenames | Files and Photos | todo | M5-01 | Find long Tamil and Hindi fixture names | evidence/M5-02/ | S9
M5-03 | Move and rename files | Files and Photos | todo | M5-02 | Verify bytes after collision handling | evidence/M5-03/ | S9
M5-04 | Restore trash | Files and Photos | todo | M5-03 | Undo deletion after restart | evidence/M5-04/ | S9
M5-05 | Handle archives | Files and Photos | todo | M5-04 | Round trip nested fixture without escaping destination | evidence/M5-05/ | S9
M5-06 | Browse network storage | Files and Photos | todo | M5-05 | Reconnect local SFTP test share | evidence/M5-06/ | S9
M5-07 | Preview photos | Files and Photos | todo | M5-06 | Check orientation and corrupt image errors | evidence/M5-07/ | S9
M5-08 | Play media | Files and Photos | todo | M5-07 | Seek audio and video and verify duration | evidence/M5-08/ | S9
M5-09 | Read PDF | Files and Photos | todo | M5-08 | Check page navigation and persisted annotation | evidence/M5-09/ | S9
M5-10 | Read office formats | Files and Photos | todo | M5-09 | Compare two fixtures per supported format | evidence/M5-10/ | S9
M5-11 | Edit source files | Files and Photos | todo | M5-10 | Reopen UTF-8 code and check exact bytes | evidence/M5-11/ | S9
M5-12 | Edit documents | Files and Photos | todo | M5-11 | Round trip DOCX formatting and reopen | evidence/M5-12/ | S9
M5-13 | Edit tables | Files and Photos | todo | M5-12 | Round trip quoted CSV and spreadsheet cells | evidence/M5-13/ | S9
M5-14 | Organize albums | Files and Photos | todo | M5-13 | Persist favorites across restart | evidence/M5-14/ | S9
M5-15 | Crop pictures | Files and Photos | todo | M5-14 | Export crop while preserving original checksum | evidence/M5-15/ | S9
M5-16 | Validate standalone launch | Files and Photos | todo | M5-15 | Open a chosen path from a clean profile | evidence/M5-16/ | S9
M5-17 | Register file chooser | Files and Photos | todo | M5-16 | Check open, save and cancel from a second app | evidence/M5-17/ | S9
M5-18 | Exercise malformed files | QA and Release | todo | M5-17 | Verify bounded failures and original file integrity | evidence/M5-18/ | S16
M6-01 | Evaluate browser engines | Web | todo | M5-18 | Compare Firefox with alternatives on size and updates | evidence/M6-01/ | S9
M6-02 | Stage Firefox | Web | todo | M6-01 | Load local HTML under unprivileged guest account | evidence/M6-02/ | S9
M6-03 | Verify browser updates | Web | todo | M6-02 | Reject invalid package and retain installed version | evidence/M6-03/ | S9
M6-04 | Route omnibox searches | Web | todo | M6-03 | Load real HTTPS page and inspect URL | evidence/M6-04/ | S9
M6-05 | Manage tabs | Web | todo | M6-04 | Restore pinned tabs after restart | evidence/M6-05/ | S9
M6-06 | Manage history | Web | todo | M6-05 | Delete history and check private session isolation | evidence/M6-06/ | S9
M6-07 | Save bookmarks | Web | todo | M6-06 | Reopen saved target offline | evidence/M6-07/ | S9
M6-08 | Test reader tools | Web | todo | M6-07 | Find, zoom and print a fixture to PDF | evidence/M6-08/ | S9
M6-09 | Connect downloads | Web | todo | M6-08 | Pause and resume into SaveIt with matching hash | evidence/M6-09/ | S9
M6-10 | Install web apps | Web | todo | M6-09 | Launch offline manifest fixture from home | evidence/M6-10/ | S9
M6-11 | Review extensions | Web | todo | M6-10 | Check permission prompt and uninstall | evidence/M6-11/ | S9
M6-12 | Check tracking controls | Web | todo | M6-11 | Inspect blocked requests on local fixture | evidence/M6-12/ | S9
M6-13 | Test language tools | Web | todo | M6-12 | Check spelling and translation availability per locale | evidence/M6-13/ | S9
M6-14 | Check developer tools | Web | todo | M6-13 | Inspect source of local page | evidence/M6-14/ | S9
M6-15 | Verify YouTube | Web | todo | M6-14 | Record playback, seek, fullscreen and dropped frames | evidence/M6-15/ | S9
M7-01 | Index settings | System and Comms | todo | M6-15 | Find and change a setting after reboot | evidence/M7-01/ | S9
M7-02 | Connect terminal PTY | System and Comms | todo | M7-01 | Run a shell pipeline and resize | evidence/M7-02/ | S9
M7-03 | Connect dialer | System and Comms | todo | M7-02 | Exercise simulated call lifecycle without dialing a network | evidence/M7-03/ | S9
M7-04 | Persist messages | System and Comms | todo | M7-03 | Reopen offline test conversation | evidence/M7-04/ | S9
M7-05 | Import contacts | System and Comms | todo | M7-04 | Round trip vCard with Unicode | evidence/M7-05/ | S9
M7-06 | Connect camera | System and Comms | todo | M7-05 | Save virtual camera frame into library | evidence/M7-06/ | S9
M7-07 | Schedule alarms | System and Comms | todo | M7-06 | Check delivery after simulated suspend | evidence/M7-07/ | S9
M7-08 | Validate calculator | System and Comms | todo | M7-07 | Exercise precedence and division by zero | evidence/M7-08/ | S9
M7-09 | Bind task manager | System and Comms | todo | M7-08 | Compare process metrics with procfs | evidence/M7-09/ | S12
M7-10 | Render Pulse | System and Comms | todo | M7-09 | Compare health strip with measured load | evidence/M7-10/ | S11
M7-11 | Pair Continuum devices | Platform Services | todo | M7-10 | Reject unpaired peer in isolated network | evidence/M7-11/ | S11
M7-12 | Transfer clipboard and files | Platform Services | todo | M7-11 | Compare payload hashes between two VMs | evidence/M7-12/ | S11
M7-13 | Relay tabs and alerts | Platform Services | todo | M7-12 | Withdraw permission and verify relay stops | evidence/M7-13/ | S11
M7-14 | Stream webcam and display | Platform Services | todo | M7-13 | Verify teardown releases capture | evidence/M7-14/ | S11
M7-15 | Import Vitals traces | System and Comms | todo | M7-14 | Label external recording and verify no diagnosis | evidence/M7-15/ | S11
M7-16 | Bound trace recorder | Platform Services | todo | M7-15 | Check retention and redaction on export | evidence/M7-16/ | S11
M7-17 | Restore settings snapshot | Platform Services | todo | M7-16 | Undo update in disposable VM | evidence/M7-17/ | S11
M7-18 | Preview package permissions | Platform Services | todo | M7-17 | Verify trial data isolation | evidence/M7-18/ | S11
M7-19 | Switch focus layouts | System and Comms | todo | M7-18 | Restore prior workspace after focus | evidence/M7-19/ | S11
M7-20 | Show privacy receipts | System and Comms | todo | M7-19 | Compare history with broker decisions | evidence/M7-20/ | S11
M7-21 | Connect local assistant | System and Comms | todo | M7-20 | Check opt-in and offline file search | evidence/M7-21/ | S11
M7-22 | Review additional ideas | Principal Architect | todo | M7-21 | Document feasibility and sources for fifteen candidates | evidence/M7-22/ | S11
M8-01 | Connect mail | System and Comms | todo | M7-22 | Round trip draft through local test mailbox | evidence/M8-01/ | S9
M8-02 | Sync calendar | System and Comms | todo | M8-01 | Restore recurring event across timezone change | evidence/M8-02/ | S9
M8-03 | Cache maps | System and Comms | todo | M8-02 | Open downloaded area offline | evidence/M8-03/ | S9
M8-04 | Source weather | System and Comms | todo | M8-03 | Show timestamp and stale state on outage | evidence/M8-04/ | S9
M8-05 | Manage passwords | System and Comms | todo | M8-04 | Verify vault locks on suspend | evidence/M8-05/ | S9
M8-06 | Manage wallet | System and Comms | todo | M8-05 | Import and remove offline pass | evidence/M8-06/ | S9
M8-07 | Connect voice input | System and Comms | todo | M8-06 | Dictate offline and revoke microphone | evidence/M8-07/ | S9
M8-08 | Test captions and braille | Graphics and Shell | todo | M8-07 | Check transcript and virtual braille output | evidence/M8-08/ | S14
M8-09 | Browse store | System and Comms | todo | M8-08 | Install and remove signed test app | evidence/M8-09/ | S9
M8-10 | Manage packages | Platform Services | todo | M8-09 | Rollback interrupted install in VM | evidence/M8-10/ | S12
M8-11 | Provision containers | Platform Services | todo | M8-10 | Launch isolated development shell | evidence/M8-11/ | S12
M8-12 | Support automation | Platform Services | todo | M8-11 | Run and revoke scheduled shortcut | evidence/M8-12/ | S12
M8-13 | Connect remote desktop | Platform Services | todo | M8-12 | Close authorized loopback session | evidence/M8-13/ | S12
M8-14 | Connect disk and network tools | Platform Services | todo | M8-13 | Verify read-only diagnostics against VM | evidence/M8-14/ | S12
M8-15 | Exercise Waydroid | Platform Services | todo | M8-14 | Launch test APK or record missing prerequisites | evidence/M8-15/ | S12
M8-16 | Exercise Wine and Proton | Platform Services | todo | M8-15 | Run licensed sample and record limits | evidence/M8-16/ | S12
M8-17 | Enable screen reader | Graphics and Shell | todo | M8-16 | Navigate setup with no pointer | evidence/M8-17/ | S14
M8-18 | Enable scaling and magnification | Graphics and Shell | todo | M8-17 | Inspect controls at double size | evidence/M8-18/ | S14
M8-19 | Review Tamil text | Graphics and Shell | todo | M8-18 | Check shaping and input across dialogs | evidence/M8-19/ | S14
M8-20 | Review Hindi text | Graphics and Shell | todo | M8-19 | Check shaping and input across dialogs | evidence/M8-20/ | S14
M8-21 | Review English and fallback | Graphics and Shell | todo | M8-20 | Check missing translation behavior | evidence/M8-21/ | S14
M8-22 | Version SDK | Principal Architect | todo | M8-21 | Compile sample client against documented API | evidence/M8-22/ | S20
M8-23 | Package sample app | Principal Architect | todo | M8-22 | Verify manifest checks and emulator install | evidence/M8-23/ | S20
M8-24 | Review store submissions | Platform Services | todo | M8-23 | Reject unsigned local upload and inspect transparency log | evidence/M8-24/ | S20
M8-25 | Check crash reporting | Platform Services | todo | M8-24 | Verify disabled by default and redact fixture | evidence/M8-25/ | S20
M8-26 | Deploy Compose services | Platform Services | todo | M8-25 | Start clean stack and check health endpoints | evidence/M8-26/ | S21
M8-27 | Recover KAIN ID | Platform Services | todo | M8-26 | Revoke a test device after recovery | evidence/M8-27/ | S21
M8-28 | Synchronize private data | Platform Services | todo | M8-27 | Compare two clients and inspect server for plaintext | evidence/M8-28/ | S21
M8-29 | Restore encrypted backup | Platform Services | todo | M8-28 | Compare restored file hashes | evidence/M8-29/ | S21
M8-30 | Locate consenting device | Platform Services | todo | M8-29 | Reject revoked peer location request | evidence/M8-30/ | S21
M8-31 | Deliver push message | Platform Services | todo | M8-30 | Check bridge delivery and opt-out | evidence/M8-31/ | S21
M8-32 | Stage OTA rollout | Platform Services | todo | M8-31 | Check channel isolation and rollback | evidence/M8-32/ | S21
M8-33 | Exercise relay | Platform Services | todo | M8-32 | Transfer between clients behind simulated NAT | evidence/M8-33/ | S21
M8-34 | Load test backend | Platform Services | todo | M8-33 | Record latency, errors and recovery | evidence/M8-34/ | S21
M8-35 | Separate guest and work data | Security | todo | M8-34 | Verify switch hides notifications and storage | evidence/M8-35/ | S22
M8-36 | Enforce family limits | Security | todo | M8-35 | Test clock boundary and private report | evidence/M8-36/ | S22
M8-37 | Apply kiosk policies | Security | todo | M8-36 | Reject forbidden launch after restart | evidence/M8-37/ | S22
M8-38 | Switch game mode | Platform Services | todo | M8-37 | Restore scheduling and alerts after exit | evidence/M8-38/ | S23
M8-39 | Test Vulkan and gamepads | Platform Services | todo | M8-38 | Render sample and trace controller input | evidence/M8-39/ | S23
M8-40 | Probe codec support | Platform Services | todo | M8-39 | Decode fixture set and record acceleration | evidence/M8-40/ | S23
M8-41 | Test casting and audio | Platform Services | todo | M8-40 | Check sync and disconnect behavior | evidence/M8-41/ | S23
M8-42 | Print and scan | Platform Services | todo | M8-41 | Round trip virtual IPP and SANE fixtures | evidence/M8-42/ | S23
M8-43 | Authorize peripherals | Platform Services | todo | M8-42 | Check denial and disconnect for virtual dock | evidence/M8-43/ | S23
M9-01 | Measure laptop boot | Performance and Efficiency | todo | M8-43 | Compare cold median with eight seconds | evidence/M9-01/ | S4
M9-02 | Measure phone boot | Performance and Efficiency | todo | M9-01 | Compare cold median with fifteen seconds | evidence/M9-02/ | S4
M9-03 | Measure launch delays | Performance and Efficiency | todo | M9-02 | Compare cached launches with budget per app | evidence/M9-03/ | S4
M9-04 | Profile frame pacing | Performance and Efficiency | todo | M9-03 | Count missed deadlines during scroll | evidence/M9-04/ | S4
M9-05 | Profile input lag | Performance and Efficiency | todo | M9-04 | Measure event to presented frame | evidence/M9-05/ | S4
M9-06 | Measure resume | Performance and Efficiency | todo | M9-05 | Repeat suspend and record usable shell delay | evidence/M9-06/ | S4
M9-07 | Measure idle footprint | Performance and Efficiency | todo | M9-06 | Compare memory and CPU across profiles | evidence/M9-07/ | S4
M9-08 | Model battery workload | Performance and Efficiency | todo | M9-07 | Publish timed workload and hardware gaps | evidence/M9-08/ | S4
M9-09 | Check image size | Performance and Efficiency | todo | M9-08 | Compare shipped bytes per architecture | evidence/M9-09/ | S4
M9-10 | Benchmark alternatives | Performance and Efficiency | todo | M9-09 | Record matched VM configuration and raw results | evidence/M9-10/ | S4
M10-01 | Inventory Lenovo 83KF | Hardware Enablement | todo | M9-10 | Compare read-only hardware report to driver manifest | evidence/M10-01/ | S13
M10-02 | Verify live USB package | Hardware Enablement | todo | M10-01 | Boot file in OVMF and verify partitions | evidence/M10-02/ | S13
M10-03 | Check PinePhone image | Hardware Enablement | todo | M10-02 | Verify boot layout and target kernel config | evidence/M10-03/ | S13
M10-04 | Check PineTab variants | Hardware Enablement | todo | M10-03 | Verify panel-specific boot assets | evidence/M10-04/ | S13
M10-05 | Probe graphics HAL | Hardware Enablement | todo | M10-04 | Check Mesa renderer and fallback | evidence/M10-05/ | S13
M10-06 | Probe radios | Hardware Enablement | todo | M10-05 | Verify Wi-Fi and BlueZ unavailable states | evidence/M10-06/ | S13
M10-07 | Probe sensors | Hardware Enablement | todo | M10-06 | Replay rotation, proximity and power fixtures | evidence/M10-07/ | S13
M10-08 | Probe cellular stack | Hardware Enablement | todo | M10-07 | Check virtual modem and document certification gaps | evidence/M10-08/ | S13
M10-09 | Review boot guides | Hardware Enablement | todo | M10-08 | Follow instructions up to physical handoff | evidence/M10-09/ | S13
M10-10 | Preview installer layout | Hardware Enablement | todo | M10-09 | Cancel without changing virtual disk hash | evidence/M10-10/ | S24
M10-11 | Import existing profile | Hardware Enablement | todo | M10-10 | Confirm read-only fixture unchanged | evidence/M10-11/ | S24
M10-12 | Walk first run | Hardware Enablement | todo | M10-11 | Persist locale, user and privacy settings | evidence/M10-12/ | S24
M10-13 | Test recovery boot | Hardware Enablement | todo | M10-12 | Restore disposable guest without losing documents | evidence/M10-13/ | S24
M11-01 | Run full test-all | QA and Release | todo | M10-13 | Reconcile failures and missing runners | evidence/M11-01/ | S16
M11-02 | Audit screen captures | QA and Release | todo | M11-01 | Review all apps and both themes | evidence/M11-02/ | S16
M11-03 | Repeat random sample | QA and Release | todo | M11-02 | Independently rerun ten percent of milestone tasks | evidence/M11-03/ | S16
M11-04 | Compare reproducibility | QA and Release | todo | M11-03 | Diff artifacts from two clean builds | evidence/M11-04/ | S25
M11-05 | Generate SBOM | QA and Release | todo | M11-04 | Reconcile licenses and advisory findings | evidence/M11-05/ | S25
M11-06 | Check signing pipeline | QA and Release | todo | M11-05 | Reject modified test artifact | evidence/M11-06/ | S25
M11-07 | Audit licensing | Principal Architect | todo | M11-06 | Verify source offers and redistribution terms | evidence/M11-07/ | S26
M11-08 | Review compliance | Principal Architect | todo | M11-07 | Document privacy, carrier and certification gaps | evidence/M11-08/ | S26
M11-09 | Verify user manual | Documentation | todo | M11-08 | Replay each documented workflow | evidence/M11-09/ | S27
M11-10 | Verify contributor docs | Documentation | todo | M11-09 | Follow SDK and build steps from scratch | evidence/M11-10/ | S27
M11-11 | Audit traceability | QA and Release | todo | M11-10 | Check requirement IDs against tests and evidence | evidence/M11-11/ | S28
M11-12 | Publish candidate report | QA and Release | todo | M11-11 | Reconcile all exceptions before final gates | evidence/M11-12/ | S18
M12-01 | G1 Clean-room build | QA and Release | todo | M11-12 | Follow only the written docs on a clean machine. Build every image (laptop x86_64, tablet x86_64 and aarch64, phone aarch64), the live USB image and ISO, and the SDK. It must succeed without manual patching. Record time, size, and hashes. Build twice and diff to check reproducibility; list any differences. | evidence/M12-01/ | S18
M12-02 | G2 Full automated suite | QA and Release | todo | M12-01 | `make test-all` is green: unit, integration, UI, Playwright, screenshot golden comparisons, boot, security, fuzz smoke, performance, accessibility, and localization tests. The legacy Windows suites are excluded and labeled as legacy. No skipped tests without a written reason. | evidence/M12-02/ | S18
M12-03 | G3 Spec coverage | QA and Release | todo | M12-02 | `SPEC_COVERAGE.md` accounts for every requirement ID. Report the percent `verified`. Everything not verified has a reason and appears in `INCOMPLETE.md`. No requirement is silently missing. | evidence/M12-03/ | S18
M12-04 | G4 Visual and design audit | QA and Release | todo | M12-03 | Contact sheets for every screen of every app and the shell at all six sizes, both themes, English/Tamil/Hindi. The design rubric average is at least 4.5 with no score below 4 and zero critical defects (clipping, overlap, misalignment, unreadable text, inconsistent spacing). The reviewer opens the screenshots and writes the findings; a script alone does not pass this gate. | evidence/M12-04/ | S18
M12-05 | G5 App acceptance | QA and Release | todo | M12-04 | Every inbuilt app has an acceptance sheet: feature list with `REAL`, `STORED`, or `MOCK`; zero `MOCK` in shipped code; a scripted walkthrough with screenshots of each state (empty, loading, error, filled); persistence across restart; keyboard and touch operation. KAIN Files passes its fixture corpus. KAIN Web plays YouTube, downloads files, installs a PWA, and its engine version is current with the update pipeline demonstrated. | evidence/M12-05/ | S18
M12-06 | G6 Security audit | QA and Release | todo | M12-05 | Threat models for each security feature; attack tests all run inside the VM and pass; sandbox escape attempts denied; brute-force and replay tests; TPM2 + LUKS2 tested with swtpm; secrets scan of the repo and images; SBOM and CVE scan with no known-exploited vulnerabilities and every high-severity item fixed or justified; dependency pinning check; permission review of every app; a fuzzing summary (parsers: zip, image, PDF, docx, settings, notifications, IPC). The Security lead signs separately from the author. List what an external penetration test must still cover; that test is a human-blocker item. | evidence/M12-06/ | S18
M12-07 | G7 Performance and efficiency | QA and Release | todo | M12-06 | Every budget in the spec measured and published with methodology and raw data. Competitor comparison filled in `SCORECARD.md` with `ahead`, `parity`, `behind`, or `not measured`. Any miss has a root cause and a fix or a documented limit. | evidence/M12-07/ | S18
M12-08 | G8 Reliability and resilience | QA and Release | todo | M12-07 | 100 consecutive clean boots per image; 24-hour soak with scripted use; memory-leak and log-growth checks; power loss during an update simulated at least 20 times (kill the VM at random points) with safe rollback every time; disk-full, low-memory, corrupt-file, and flaky-network scenarios; crash recovery of the shell, compositor, browser tab, and each service. | evidence/M12-08/ | S18
M12-09 | G9 Accessibility audit | QA and Release | todo | M12-08 | WCAG 2.2 AA checklist completed with evidence; screen reader walkthroughs of setup, unlock, Settings, Files, Web, Phone; keyboard-only operation of every app; 300% text; high-contrast; color-blind simulation; reduced motion. | evidence/M12-09/ | S18
M12-10 | G10 Localization audit | QA and Release | todo | M12-09 | Tamil, Hindi, and English complete in every app and system dialog with correct shaping; pseudo-locale and RTL layout test; date, number, and currency formats; keyboard layouts and input methods. | evidence/M12-10/ | S18
M12-11 | G11 Hardware package | QA and Release | todo | M12-10 | Live USB image hash and structure verified; boots under OVMF with Secure Boot off and on (record result); `kain-hwreport` runs and prints raw enumeration; `FIRST_HARDWARE_BOOT.md` dry-run end to end by QA following it verbatim; tablet and phone images and guides prepared with truthful labels. Nothing is flashed or written to a real disk by the agents. After my real hardware results arrive, update statuses honestly and reopen failures. | evidence/M12-11/ | S18
M12-12 | G12 Documentation audit | QA and Release | todo | M12-11 | Every document listed in section 27 exists; every command in every guide was executed by QA exactly as written; screenshots in manuals match the current build. | evidence/M12-12/ | S18
M12-13 | G13 Legal and licensing audit | QA and Release | todo | M12-12 | SBOM generated; license compatibility checked; GPL source offer and attributions present; no trademarked logos or names used; privacy and security documents present. | evidence/M12-13/ | S18
M12-14 | G14 Honesty audit | QA and Release | todo | M12-13 | Search the repo and docs for banned claims ("fastest", "unbreakable", "100% secure", "military grade"); confirm every `VERIFIED` label points to an existing, recent evidence file; confirm no `FAKE` or `MOCK` data on any screen; confirm scorecard rows match raw data; confirm `INCOMPLETE.md` is complete and consistent with `SPEC_COVERAGE.md`. | evidence/M12-14/ | S18
M12-15 | G15 Independent re-check | QA and Release | todo | M12-14 | QA re-runs a random 20% of all completed tasks from scratch. A single failed re-check reopens the task and triggers another 10% sample. | evidence/M12-15/ | S18
M12-16 | G16 Sign-off | QA and Release | todo | M12-15 | When G1 to G15 pass: tag `rc1`, produce release artifacts with checksums and signatures, write `docs/FINAL_REPORT.md` (what is built, measured results, scorecard, known issues, what is `UNVERIFIED-ON-HARDWARE`, and the list of external steps still needed: real-hardware validation, external penetration test, carrier and regulatory certification for telephony and emergency calling, store and legal review), and `docs/RELEASE_SIGNOFF.md` with each gate marked pass or fail and linked to evidence. The agents' sign-off is an internal engineering sign-off. It does not replace independent security review or hardware certification, and the report must say so. | evidence/M12-16/ | S18
