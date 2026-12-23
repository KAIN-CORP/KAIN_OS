# Resume
1. Read STATE, CONTEXT, last 60 JOURNAL lines, BLOCKERS and TASKS here. Consult ../MASTER_SPEC.md and ../FINAL_VERIFICATION.md.
2. Check .agent.lock and take only if absent or stale. Stop for a fresh foreign writer. Inspect git status, git log -10, running jobs and their logs.
3. Build affected target, boot headless QEMU, run quick subset per CONTEXT. Prioritize failures.
4. Finish identified in-progress work. Preserve unknown edits on wip/<time> with journal note before resuming cleanly. Never discard another writer's work.
5. Resume exact next action, skip evidenced done work unless regressed. Commit STATE intent before each task, then evidence and result. Record command, PID, start and log of long jobs. Retry tool errors three times with backoff then checkpoint.
6. Follow dependencies through M12, audit 10% per milestone and every security and performance claim. Update digest, scorecard and coverage. Only QA marks done. Loop on open tasks until all gates pass or all remaining work requires the user. Never flash hardware. Keep hardware verification at zero until owner supplies results.
7. For status report verified fraction, blockers and next five. For report refresh digest and scorecard. For replan reconcile backlog to spec.
