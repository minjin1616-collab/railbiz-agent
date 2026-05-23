---
name: Replit container lifecycle
description: Why scheduled jobs miss when browser is closed and how to mitigate it
---
**Rule:** Always run a background HTTP health server on $PORT. For truly reliable scheduled execution, deploy the app.

**Why:** Replit kills workflow containers when the browser session is idle or closed. A pure scheduler process (no HTTP server) is treated as idle and killed every 30-60 minutes. When killed before the scheduled time (22:00 UTC = KST 07:00), the job is missed. On next restart, the catch-up fires but at a random time.

**How to apply:**
- Add `HTTPServer(("0.0.0.0", port), HealthHandler)` in a daemon thread at startup — this keeps the container "alive" as a web process.
- Try ports [PORT, 5000, 5001, 3000] in sequence; fail gracefully if none available (don't crash main process).
- For guaranteed 7 AM delivery: use `suggest_deploy` — deployed apps are always-on regardless of browser state.
- The `sent_at` in email_logs must store KST time explicitly (not SQLite CURRENT_TIMESTAMP which is UTC), to avoid date mismatch in `_today_email_sent()` check.
