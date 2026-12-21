# TEMIX Part 2 — Technical Q&A preparation

Companion to `TEMIX_Part2_Slides.pdf` / `.pptx` (14 slides). Every number cited
here also appears on a slide and is checked by the claim-check script in the working repository (not shipped here)
(73/73 pass). Q&A is ~20 minutes; expect depth on Q1 mechanics, the boundary of
what was actually built, and honest limits on crawling.

Label vocabulary used on the slides: IMPL (code exists), TEST (tested, with
results), RUN (executed on real data or infrastructure), LIMIT (current
limitation), NEXT (not done).

---

## 1. The one question that will come first

**"Have you actually handled a billion rows?"**
No. Say it plainly and give the boundary: largest stored table 11,802,020 rows
(VSEF lakehouse); largest single file handled 19,913,544 rows / 166 MB through a
SQLite exact-key ledger, not a 1B-row database; no sharding, no multi-node
Spark, no cross-region replication, no engine-vs-engine benchmark. Everything
labelled NEXT on the slides is design work, not measurement.

**"Then why should I believe your 1B design?"**
Because each of the six decision points is anchored in a failure I actually
recorded at 10^4–10^7 scale: a full-table upsert fallback (O(table) per batch),
403 single-file partitions with path pruning, a ticker collision across two
exchanges, a non-atomic publish, a local rate limiter bypassed by a second
collector, and a transient provider failure that changed a live count by 239
rows. The extrapolation is in the cost, not in the correctness argument.

---

## 2. Question 1 — insert / update / delete / query at 1B

**Insert — how do you keep it fast and idempotent?**
Stage to Parquet, sort by the clustering key (tenant, time, entity), reject bad
rows before the write, then load one partition at a time. Idempotency comes from
a content-derived batch id, not from hoping retries do not happen. Evidence:
VNFinLake derives batch id from `sha256(body)` + layer, uploads with
`If-None-Match="*"`, re-reads and compares stored SHA-256, and a retry returns
`already_present`. MarketLab does the same in SQL: 27,317 inserted, 780
unchanged, 0 conflicts in 207.747 s under `UPDLOCK,HOLDLOCK`, conflicting value
→ error 51012/51015. VSEF rebuild: 18,122,374 rows read → 12,100,363 normalised
in 121 s, 0 failed files.

**What breaks first on insert?**
Index write amplification (every secondary index is a second write), WAL or
checkpoint and statistics maintenance, per-row partition routing, and staging
memory — my staging holds a Python frame up to 250k rows. Trade-off to name:
index now (fast reads, every insert pays) vs index later (fast load, reads
blocked). Defer or drop secondary indexes during a bulk load. Use COPY or bulk
insert; never row-at-a-time.

**Update — why not just UPDATE the row?**
At 1B a random single-row update means page splits, bloat, index churn and
vacuum debt, and it replicates. Corrections are rare in this workload, so append
a version: PIT membership is SCD-2, `effective_from` inclusive / `effective_to`
exclusive; a correction is a new interval. Progression: 2,010 membership rows
(v5) → 2,670 intervals (v7) from 2,096 extracted events. Then publish by pointer
whose generation is checked in the same transaction as the lease — VNFinLake's
test: 10 rounds × 12 processes → 1 winner per round, 110 rejections, old owners
accepted 0 times. If corrections become frequent and single-row, switch to
partition-local MERGE and budget the vacuum. Measure both before choosing.

**What is the concrete flaw in your own code here?**
VSEF's `upsert` falls back to a full `replace` whenever no symbol/timeframe
filter is given (`spark_ingest.py:369–371`) — O(table) per batch — and the
publish step is `rmtree` then `rename` (`spark_ingest.py:175–180`), which is not
atomic, so a crash between the two leaves no table. Those are the first two
things I would change.

**Delete — how do you remove a billion rows?**
Do not. Drop or detach the partition: PostgreSQL §5.13 documents it as far
faster than a bulk DELETE and it avoids the vacuum the DELETE creates; SQL
Server can switch an aligned partition out if table and indexes are aligned.
Bulk DELETE writes WAL for every row, leaves dead tuples, and replicates to
every copy. Soft delete + TTL is cheap to write but pushes a filter onto every
reader, reclaims space only at purge, and TTL is asynchronous.

**And a subject-erasure request?**
That is not a query — it needs an entity index across raw, curated and backup
copies, and a retention decision per copy. I have not implemented it; it is marked NEXT.

**Partition granularity — how many partitions?**
PostgreSQL warns that planning time and per-session memory grow when many
partitions must be considered, so more is not automatically better. Start with
12–36 time partitions plus a tenant dimension, not one per day per tenant.
Partition pruning only helps when the filter column is in the path; a filter on
a non-partition column falls back to scanning everything.

**Query — three access paths?**
(a) Partition pruning: 403 partitions = 403 files keyed market/timeframe/symbol;
Spark discovers partition columns from the paths and prunes on them; a
market+symbol+timeframe query reads 1 of 403 files, mean 29,285 rows/file.
(b) Composite B-tree with the equality column first and covering INCLUDE
columns: MarketLab `IX_DailyPrice_Date` and `IX_IndexMembership_Stock`. Leading
equality columns bound the scan (PostgreSQL §11.3); INCLUDE columns are payload
that lets the query be answered from the index, not search keys (§11.9). (c) Columnar for scans: 11,802,020 rows in 177 MiB ≈ 15.7 B/row
compressed against 100–300 B/row assumed raw; SQL Server documents ~10× for
columnstore on this table class. Plus keyset pagination instead of OFFSET
(§7.6: skipped rows are still computed), and BRIN on the time column for
naturally ordered data (§65.5: tiny index, lossy, rows rechecked).

**What breaks first on query?**
Too many partitions (plan time, memory), a hot partition (one tenant, one date),
a filter column outside the partition path, and OFFSET pagination on a billion
rows.

**Is the venue in your keys?**
In MarketLab yes: `Stock` is unique on (MarketId, Ticker). In the lakehouse,
**no**: `LOGICAL_KEY_COLUMNS = (symbol, timeframe, datetime, source)`; `market`
is only a partition column. The current table has 0 duplicate groups on that key,
and `SCC` (Semirara on PSE, Siam Cement on SET) survives in both markets only
because the two series come from different sources. A shared source would drop
one silently. That is a latent defect I found in review; the fix is to add
`market` to the logical key and add a collision test. It is not fixed yet. In the
five-market slice, omitting the venue collides 1,023 symbol-date pairs.

---

## 3. Question 2 — crawling and scraping

**What is the actual failure taxonomy?**
Nine closed statuses: success, partial, rate_limited, failed,
provider_unavailable, runtime_network_blocked, empty, mapping_missing,
not_attempted — plus a network smoke check before blaming a provider. Measured
example: EOD crawl, 30 PSEi symbols, 90 attempts → 49 empty, 30
mapping_missing, 11 failed (HTTP 404), 0 usable rows, reported as
`partial_eod_with_public_provider_gaps`.

**The live-count question (expect this one).**
Three live news acquisitions gave 3,049 / 3,049 / 2,810 canonical rows. The
delta is one transient IDX per-security failure: IDX 1,355 → 1,116 rows (−239),
classified `PROVIDER_UNAVAILABLE` and surfaced as
`FAIL_PROVIDER_ACQUISITION_VARIABLE`. Canonicalisation is deterministic — replay
from the frozen raw snapshot with 0 network calls reproduces 2,810 rows and the
same core SHA-256. So: live counts are a property of the source at that minute;
the transform must be deterministic; the run must say which one it is reporting.

**Heterogeneous sources and schema change?**
One canonical schema, one adapter per provider, and a capability matrix rather
than optimistic code: timestamp precision (announcement datetime, epoch seconds,
date-only), company filter, date filter, pagination style, rate limit observed,
auth needed, licence needed, blocking reason. Do not invent missing facts:
date-only never gets a clock time; PSE EDGE publishes trading *value*, not share
volume, so 39,967 PSEi rows carry NULL volume rather than a synthetic count.
Every row carries `pipeline_version`; raw payload is kept beside the normalised
copy; the served dataset is locked by file hashes; VNFinLake rejects
schema/unit/adjustment changes and pins config by SHA-256 and byte length. At
scale: contract tests per adapter against fixtures, a schema registry, a
quarantine bucket, and immutable raw payloads so a parser change can be diffed.

**Rate limits?**
Two clients. The Vietnam downloader is capped at 180 requests/min (0.45 s minimum
interval, jitter), retries rate-limit, timeout and connection errors with
exponential backoff and honours a wait value in the error text. The ASEAN crawler
retries 429, 5xx and network errors with exponential backoff from a 2 s base.
`rate_limited` is distinct from `failed`. The lesson: a process-local limiter is
not a limit — a second collector bypasses it. VNFinLake moved the reservation
into DynamoDB (`next_at` condition, 10.1 s per source) so a cold start cannot
reset it. RFC 6585: 429 means too many requests and Retry-After may be sent.
Never rotate identities, keys or IPs to evade a quota.

**Duplicates and entity resolution?**
Deterministic `news_id`, a hash of provider, URL, first-seen time and headline
(lower-cased, whitespace collapsed); removal is counted, not silent: 2,825 raw → 2,810 canonical, 15
duplicate IDs/URLs removed, 1,019 duplicate-headline flags audited. Different
source ≠ duplicate (the key contains source). Syndication is not corroboration:
same domain, same wire, same author or headline similarity ≥ 0.92 →
`SAME_ORIGIN` / `LIKELY_SYNDICATED`, never `INDEPENDENT`; result 0 of 40 frozen
events validated, 20 discovery-only candidates kept. Entity resolution refuses
when unproven: PIT candidates stay `UNRESOLVED` (0 promoted) with only ticker +
exchange, because the SCC collision shows a ticker is not an identity.

**Access restrictions and compliance?**
403 and 401 are a stop, not a puzzle: SET and Bursa recorded
`ACCESS_RESTRICTED_HTTP_403`; no login, CAPTCHA, paywall bypass, TLS bypass or
hidden endpoint in the code. Robots: one outlet's internal `/search` was
disallowed and was not requested — but be explicit that this was **procedural**;
there is no robots.txt parser in the code, and the check is recorded in the
report. Store the minimum: headline, publication time, URL, structured metadata
and hashes; article bodies are not retained. Rights record per source (licence
required / authentication required / unverified) travels with the provider.
RFC 9309: robots rules are not access authorization — permission comes from the
terms and a written rights record.

**Recovery and durability?**
Content-addressed raw (key from the content hash), SHA-256 of body and stored
gzip in object metadata, conditional PUT, readback HEAD comparing size and both
hashes before acknowledgement. Resume by evidence: skip a symbol whose normalised
file already has full or partial coverage (so a partial file is not re-fetched
without an overwrite); record failed attempts per provider.
Deterministic replay from a frozen snapshot. Known gap, stated: the pending-batch
journal lives on ephemeral task storage and the code reports
`durable_journal=False`; 18 alarms are wired but 0 subscriptions are confirmed;
the restore drill (2,563 objects, 214 MB, 52.6 s) was isolated and single-region
— not disaster recovery.

---

## 3b. Questions about your own role

**Were these team projects?**
MarketLab (database course) and VNFinLake (cloud course) are course projects. The
commit history of the two repositories is under my accounts; MarketLab's handoff
document describes a four-role team without naming individuals. Say exactly
which parts you did yourself before the interview, and keep to that.

**Is VNFinLake still running?**
No. It ran on AWS and its resources were deleted on 2026-12-07. The latency
figure comes from one live afternoon session (2026-12-02); there is no long-run
reliability record and no SLA.

**How much did AI write?**
Codex and Hermes assisted with code and documentation; Claude Code with review,
fact checking, rewriting, the script, translation and layout. Be ready to walk
through any file cited on a slide without assistance.

---

## 4. Architecture and trade-off questions

**Why not one big relational table and be done?**
Because the workload has two shapes: point mutation and billion-row scans. One
row store pays for scans; one columnar store pays for single-row updates. Hence
one primary store plus a columnar read copy, with identical key and partition
order. That part is not built (NEXT); it is informed by what I have run — MarketLab's
covering indexes and VSEF's columnar partitions — not a benchmark.

**Row store vs columnar — in one sentence each.**
Row store: fast point writes and lookups, expensive scans, bloat and vacuum under
update. Columnar: fast scans and ~10× compression, poor row mutation, compaction
debt instead of vacuum debt.

**Mutable vs append + compaction?**
Append + compaction gives cheap writes and an auditable history (SCD-2
intervals, delta files) at the cost of readers merging and a compaction schedule
you must monitor. Mutable gives simple reads and pays with vacuum debt and lock
contention. Rare, auditable corrections → append. Frequent single-row
corrections → partition-local MERGE with a vacuum budget.

**Single node vs cluster?**
Distribution buys scan throughput and pays shuffle for point lookups and
coordination for updates. None of my systems is distributed: Spark runs in local
mode; every timing is single-machine wall-clock.

**Consistency?**
A conditional write is cheap for one entity (DynamoDB condition expression) and
needs a transaction across entities — DynamoDB bounds a transaction at 100
actions and 4 MB. I use "lease + monotonic fence + pointer generation in one
transaction" precisely because a stale writer must be refused even after a
timeout.

**What are the five numbers you would measure first?**
Bulk-load rate, point-lookup P95, range-scan elapsed, one-partition rewrite time,
erase-by-entity time. None is measured at 1B yet — all NEXT. They decide the
design more than any vendor claim.

---

## 5. Verification and integrity questions

**How do I know the numbers are real?**
A claim-check script in the working repository (not shipped here) re-reads the named artifact for every headline
number (lakehouse Parquet metadata, ingestion-run log, validation report,
latency report, SQL schema files, backfill job record, news manifest, crawl
report, H5 receipts, ICUE verification JSON). 73/73 pass; exit code 0.

**Did this work touch Part 1?**
The Part 1 documents were revised in a final editing pass (academic layout, language, AI declaration, and one misquoted calibration pair, now 0.86 predicted vs 0.74 observed); no validated result or model changed. Part 1 `submission/pqos_predictions.csv` is byte-identical to the locked SHA-256. The baseline in `evidence/part1_baseline_sha256.txt` pins the current eight Part 1 files; all eight verify `OK`. Source repositories were opened read-only.

**What did the AI do?**
OpenAI Codex and Hermes Agent (DeepSeek) assisted with code implementation, debugging, refactoring, documentation and drafting the slides. Anthropic Claude Code assisted with the consistency audit, fact checks against the source artifacts, rewriting and language revision, translation of the slides and speaker notes into Vietnamese, and layout. The author directed the problem formulation, methods, analysis and conclusions, reviewed and tested the AI-assisted work, and takes full responsibility for it. Hermes Agent read the cited evidence repositories read-only. A claim-check script in the working repository (not shipped here) re-read 73 headline claims from their artifacts (73/73 pass); the remaining figures were checked by reading the named source file. Disclosed on slide 14.

---

## 6. If pushed on gaps — say these, do not improvise

- No billion-row measurement of any kind. No engine-vs-engine benchmark.
- No sharding, no multi-node Spark, no cross-region replication; the PITR and
  restore drills were isolated, same-region tests.
- No index / vacuum / compaction cost measured at any scale.
- No robots.txt parser; compliance was procedural and recorded, not automated.
- Canonical URL cleaning is whitespace and case only — no tracking-parameter
  stripping.
- MarketLab session apply loops per stock with a cursor — fine at 30 symbols,
  not at 10^5.
- Recall 0.778 against a 0.80 gate is why the full news run was not executed;
  0 of 40 frozen events were validated from public archives.
- Forecast records (1,792) are model outputs, not database rows.
