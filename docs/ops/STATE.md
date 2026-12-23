# M0 baseline · 23 December 2026

M0-02 and M0-04 open. M0-03 ready for review. No ongoing jobs or green full-suite tag. Last targeted run passed 22 policy tests. Both desktop-7NCVo13h images passed the OVMF challenge and mapping checks. Review docs/LAPTOP_CONSOLE_CHECK.md. Older desktop images including desktop-rEQtdLfv remain unsafe.
Next run the full suite in a clean checkout with compiled prerequisites and generated fixtures. Keep Windows localhost failures separate from the 3 passing native Linux Files tests on 688d7b0. Continue authenticated service checks for the tablet without enabling passwordless login.
Preserve unrelated source edits and generated output. Local wip/20261222-1910 records the Files inputs. Newer pending security edits belong to separate work. See JOURNAL.md and evidence/M0-02/resume/font-test.log. Hardware verification 0%.
