# Test results · 21 December 2026

- VERIFIED-ON-HOST · [Baseline](BASELINE_REPORT.md) and [suite](../evidence/baseline21/make-test.log). 1,225 passed, 4 failures, 13 errors. After installing fontconfig the [Files retest](../evidence/baseline21/files-retest.log) compiled but failed on HTTP header case, a 39.9 s startup against a 5 s threshold and a document selection mismatch.
- VERIFIED-ON-HOST · [Five guest frame tests passed](../evidence/baseline21/frames.log), including rejection of four actual blank captures.
- VERIFIED-ON-VM · [Visual review](review/index.html) covers 168 frames from the existing x86 image. Each of six sizes has 14 launch requests in each requested theme. The light request still looked dark. Web showed the dashboard. At 390 the timer is cut off, Store reports 447 pixels wide and the status text collides. At 768 and 820 there is too much empty space. At 1180, 1366 and 1920 the centered app windows have small text and mostly unused area. Process existence does not establish interaction or data correctness.
- VERIFIED-ON-VM · [Authentication fixture](../evidence/baseline21/auth.log) passed ten checks. The three [A64 guest boots](MOBILE_SD_BOOT.md) showed a phone dashboard or Slate launcher. The tablet status text overlaps despite geometry checks.
- UNVERIFIED · Board firmware, physical drivers and all real-device performance targets. Hardware verification is 0%.


## 22 December 2026 · M0 retest

**VERIFIED-ON-HOST** · The Windows make test run in an isolated archive of 17bb20a recorded 1,231 passed, 12 failed, 3 errors and 1 skipped. See [initial output](../evidence/M0-02/windows-suite.log). The WSL system interpreter lacked pytest. The Windows sandbox blocked WSL and browser launches. A [targeted retry](../evidence/M0-02/retry.log) outside the sandbox ran 14 cases with 8 passes and 6 failures. The runs overlap and must not be added together. The archive excludes uncommitted work, ignored media and compiled tools.

**VERIFIED-ON-VM** · Both existing x86 laptop images reached the old diagnostics UI under OVMF. Both accepted root on serial without a password and printed the completion marker. The [x86 tablet](../evidence/M0-04/kain_tablet_x86_64_1180x820_qemu.png) reached the old shell but challenged login. The test incorrectly sent shell commands at the password prompt, so service and layout assertions failed. [Run log](../evidence/M0-03/run.log). The [ARM checks](../evidence/M0-05/run.log) reached the newer SaveIt launcher on three guest root filesystems. They bypass the board firmware. Elapsed harness times include checks and shutdown.

**UNVERIFIED** · No clean rebuild, complete service audit, physical boot or release sign-off. Keep these images offline. Physical verification remains 0%.

VERIFIED-ON-VM · Serial harness retest in evidence/M0-04/guard stops at the tablet challenge. Both laptop probes still complete without a password (evidence/M0-03/guard). The harness fix does not change guest authentication.

QA and Release | 2026-12-22 10:54 IST | M0-02 | VERIFIED-ON-HOST Browser check previously built a hardcoded checkout. Now builds a temporary copy in the selected WSL distro. Isolated splash build and 13 tests passed in 39.02 s. See evidence/M0-02/isolated.log and web-check.json. WebKitWebDriver missing. Next retest Files.

## Laptop and Files retest · 23 December 2026

VERIFIED-ON-VM · Both desktop-7NCVo13h images mounted the live overlay, prompted for a serial password and displayed the diagnostic desktop. The serial bypass reproduced on the shadow-only build. See [console checks](LAPTOP_CONSOLE_CHECK.md). These are repacked development files. The graphical session still has root privileges. Physical verification remains 0%.

VERIFIED-ON-HOST · [22 focused policy and serial checks](../evidence/M0-03/locked/tests.log) passed. The [native Linux Files run](../evidence/M0-02/resume/font-test.log) passed all three cases on preserved snapshot 688d7b0. The [DOCX preview](../evidence/M0-02/resume/font-review/desktop_1366x768_docx_preview.png) rendered Tamil and Hindi with Lohit fonts. Some sidebar icons still show boxes. Windows localhost access to WSL timed out. This run does not establish a green full suite or guest Files integration.
