---
name: KST timezone scheduling
description: Replit server is UTC; Korean users expect KST 07:00 delivery. Must convert explicitly.
---
**Rule:** Korean Standard Time = UTC+9. To schedule at KST 07:00: set schedule at UTC 22:00 (prev day).

**Why:** `datetime.now()` returns UTC on Replit. `schedule.every().day.at("07:00")` fires at 07:00 UTC = 16:00 KST — wrong by 9 hours.

**How to apply:**
- All time comparisons: use `datetime.now(ZoneInfo("Asia/Seoul"))`.
- Schedule time: `utc_hour = (KST_HOUR - 9) % 24`, pass to `schedule.every().day.at(f"{utc_hour:02d}:{minute:02d}")`.
- Log both UTC and KST on startup for easy verification.
