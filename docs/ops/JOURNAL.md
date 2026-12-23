# Journal

Program Director | 2026-12-22 10:39 IST | M0-01 | Inspected evidence/home/saveit-files.png. Empty library, search and dock visible. Preserved newer checkout e718e7f. Created branch and backlog. Next inventory. VERIFIED-ON-HOST.

Principal Architect | 2026-12-22 | M0-01 | VERIFIED-ON-HOST Ubuntu-24.04 WSL2, native and ARM GCC, Rust targets, Windows QEMU 11.1.0 for both CPUs. Playwright 1.66 loaded an offline title in Edge 159 outside sandbox. WSL lacks QEMU and Playwright. See evidence/M0-01/*.txt. Await QA. Next isolate suite.

Boot and Kernel | 2026-12-22 10:46 IST | M0-05, M0-06 | VERIFIED-ON-VM Rechecked existing pine-xnLL0YCn images with tools/qemu/check_pine_sd.py using per-task output directories. Each matched its digest, mounted partition two and requested a password. Evidence in evidence/M0-05/run.log and board folders under evidence/M0-05 and evidence/M0-06. Guest tests bypass firmware. Next independent QA and service checks.
Design Systems Lead | 2026-12-22 10:46 IST | M0-05, M0-06 | VERIFIED-ON-VM Inspected both unique PNGs. Tablet variants share SHA256. All 12 labels fit, large vertical gaps around clock, duplicate shortcuts, abbreviated dock labels and unexplained Alerts 2 need review. No proof of physical panel function.

QA and Release | 2026-12-22 10:49 IST | M0-02 | VERIFIED-ON-HOST 1,231 passed, 12 failed, 3 errors, 1 skipped in archive 17bb20a. Outside sandbox 8/14 targeted tests passed. See evidence/M0-02. Next rerun missing build prerequisites. Logs normalized to remove NUL padding.
Boot and Kernel | 2026-12-22 10:49 IST | M0-03/04 | VERIFIED-ON-VM Both laptop OVMF captures show obsolete status cards and passwordless serial root. Tablet showed Slate and serial password challenge. Layout test failed. See evidence/M0-03 and M0-04. Next isolate new builds and correct serial check.

QA and Release | 2026-12-22 10:52 IST | M0-04 | VERIFIED-ON-HOST Eight serial guard tests failed before implementation and passed afterward (evidence/M0-04/after.txt). VERIFIED-ON-VM Tablet serial ends at Password with no command. Both laptop serial logs contain the completion marker under evidence/M0-03/guard. Laptop authentication flaw remains. Next rebuild prerequisites.

QA and Release | 2026-12-22 10:54 IST | M0-02 | VERIFIED-ON-HOST Browser check previously built a hardcoded checkout. Now builds a temporary copy in the selected WSL distro. Isolated splash build and 13 tests passed in 39.02 s. See evidence/M0-02/isolated.log and web-check.json. WebKitWebDriver missing. Next retest Files.
Program Director | 2026-12-22 19:10 IST | M0-02 | VERIFIED-ON-HOST PID 13884 finished with two passes and a timeout. Git has correct Tamil, Hindi and emoji names but the temporary Windows tar extraction had corrupted names. See evidence/M0-02/csv.log. Preserved separate source edits on wip/20261222-1910 (688d7b0). Next isolate UTF-8 retest.
QA and Release | 2026-12-22 20:33 IST | M0-02 | VERIFIED-ON-HOST Source 688d7b0 extracted with original Unicode paths. Windows-to-WSL connection timed out but WSL health 200. Local Linux suite 3 passed, retry.log under evidence/M0-02/resume. Review revealed missing glyphs. Rebuilding with project fonts. VERIFIED-ON-VM Phone reached SaveIt grid after a password challenge on serial, see resume/phone. Next review new captures.

Boot and Kernel | 2026-12-23 | M0-03 | VERIFIED-ON-VM Repacked desktop-7NCVo13h with locked accounts and no serial exception. Both OVMF sessions show the password challenge, overlay and diagnostic desktop in evidence/M0-03/locked/mapped. No privileged shell observed. Next independent QA and clean rebuild.

QA and Release | 2026-12-23 | M0-02 | VERIFIED-ON-HOST 22 policy checks passed and Linux Files snapshot 688d7b0 passed 3 cases. Read both scripts in the DOCX capture, missing sidebar glyphs remain. Evidence in evidence/M0-02/resume/font-review and font-test.log. Next reconcile broader suite.
