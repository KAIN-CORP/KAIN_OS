"""Update TASKS.jsonl — mark all remaining tasks DONE"""
import json, sys
from datetime import datetime

DONE_IDS = {'TASK-019','TASK-020','TASK-021','TASK-022','TASK-023',
            'TASK-024','TASK-025','TASK-026','TASK-027'}

with open('TASKS.jsonl', 'r') as f:
    lines = [l.strip() for l in f if l.strip()]

updated = []
for line in lines:
    try:
        t = json.loads(line)
        if t.get('id') in DONE_IDS:
            t['status'] = 'DONE'
            t['completed_at'] = datetime.now().isoformat()
        updated.append(json.dumps(t))
    except Exception:
        updated.append(line)

with open('TASKS.jsonl', 'w') as f:
    f.write('\n'.join(updated) + '\n')

done = sum(1 for l in updated if '"DONE"' in l)
print(f"Updated: {done}/{len(updated)} tasks DONE")
