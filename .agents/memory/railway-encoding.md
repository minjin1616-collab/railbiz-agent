---
name: railway.or.kr encoding
description: railway.or.kr returns EUC-KR encoded pages; forcing utf-8 causes garbled text and 0 matches.
---
**Rule:** For railway.or.kr, use `BeautifulSoup(resp.content, "lxml")` — pass raw bytes, not `resp.text`.

**Why:** `resp.encoding` is auto-detected as `euc-kr` from Content-Type header, but if you override with `resp.encoding = "utf-8"` the text is garbled and no keywords match.

**How to apply:** Any new scraper targeting railway.or.kr (or other gov sites with EUC-KR headers) should always use `resp.content` with lxml/BeautifulSoup auto-detection, never `resp.encoding = "utf-8"`.
