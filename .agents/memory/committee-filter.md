---
name: Committee post relevance filter
description: How to reliably filter Korean committee recruitment posts without false positives from org names.
---
**Rule:** Strip `[기관명]` prefix from title before keyword matching. Use `require_field=False` for domain-specific boards.

**Why:** "[대도시권광역교통위원회] 발표회 안내" contains "위원회" in the org prefix, triggering committee keyword match falsely. Removing `[...]` prefix prevents this.

**How to apply:**
- `_BRACKET_RE = re.compile(r"^\[.*?\]\s*")` → `body = _BRACKET_RE.sub("", title)`
- Check committee words against `body`, not `title`.
- For railway.or.kr BBS1/BBS2 (domain is already railway/civil): `require_field=False` (skip field check).
- For general gov sites: `require_field=True` (must have 철도/토목/etc.).
- EXCLUDE_WORDS list catches: 임원, 파트너십, 공모전, 발명왕, 오픈대회, 정책토론회 etc.
