---
name: Committee crawler timing fix
description: Why committee.py had a 30-min hang and how to prevent it
---
**Rule:** Use `timeout=(connect_timeout, read_timeout)` tuple, and run all (term×site) combinations in a single ThreadPoolExecutor batch with a section-level `as_completed(timeout=180)`.

**Why:** `timeout=15` only sets the read timeout. SSL handshakes on blocked/slow sites (kr.or.kr, korail.com etc.) can hang indefinitely before the read phase begins. Separate `(3, 6)` tuple — 3s connect, 6s read — kills hung connections early. Sequential 7-site × 20-term loop = worst case 140 × 15s = 35 minutes. Parallel batch reduces this to max(6, 3) ≈ 3 minutes.

**How to apply:**
- `timeout=(3, REQUEST_TIMEOUT)` in all `requests.get()` calls in committee.py and startup.py
- `ThreadPoolExecutor(max_workers=20)` for all (term, site) pairs at once
- `as_completed(futs, timeout=180)` caps section at 3 minutes total
- `REQUEST_TIMEOUT = 6` in config.py
