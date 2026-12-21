# TEMIX Part 2 — Speaker notes (English)

Deck: `TEMIX_Part2_Slides.pdf` / `.pptx` — 14 slides, 16:9.
Total speaking time: **24 min 55 s** (≈138 words/min). Q&A: ~20 min.

Labels used on slides: **IMPL** = code exists and was read; **DEMO** = a run log,
hash or test proves it ran; **LIMIT** = code path that breaks at scale;
**SCALE** = proposed change at 1B rows; **ASSUME** = untested assumption.

---

## Slide 1 — Title: A billion rows, and a web that does not cooperate (1:25)

Two questions: one, how you insert, update, delete and query a table with a
billion records, and what breaks; two, what makes crawling hard and how to
resolve it.

Ground rule for the whole talk: everything is anchored in systems I built and
measured — a point-in-time market-data lakehouse, a live AWS collector, a SQL
Server schema, a news-ingestion pipeline, and two reproducibility harnesses.
I did not modify any of them for this talk.

Read the workload assumptions box aloud, because the whole of Q1 depends on it:
append-mostly fact table, one billion rows at 100–300 bytes per row, natural
key of tenant/market, entity, event time and source; point and short-range
reads by entity and time; daily batch inserts, rare bulk corrections,
occasional per-entity erasure, one primary store plus a columnar read copy,
exact-once ingestion. Say plainly: a pure-OLTP or pure-scan workload would
change the answer, and I will flag where.

Then the five labels (IMPL / DEMO / LIMIT / SCALE / ASSUME) and the boundary:
nothing here has processed a billion rows. Largest stored table 11.8 million;
largest single file 19.9 million rows, validated through a SQLite ledger, not a
1B-row database.

## Slide 2 — Evidence base: six systems, one pattern (1:55)

Walk the table in one pass, not row by row in detail. The pattern: immutable
measured evidence, plus a small mutable control plane.

- VSEF lakehouse: 11,802,020 rows, 403 partitions and 403 files, 5 markets, 253
  symbols, 177 MB on disk. Last rebuild read 18,122,374 rows, normalised
  12,100,363, 0 failed files, 121 s single machine. The 5-market slice is
  202,174 rows behind a hashed dataset lock.
- VSEF decay ledger: a SQLite exact-key ledger that cross-walked 19,913,544
  seed rows and 6,637,848 collapsed rows; validation report 91/91 PASS.
- VNFinLake: provider to S3 P95 5.75 s across 36,586 events; 48,620 daily
  observations; 703,868 intraday candles; a lock test of 10 rounds × 12
  processes with exactly one winner per round; 1,792 forecast records, which
  are model outputs, not storage rows.
- MarketLab VN30: SQL Server 2025, 13 tables, 10 guard triggers, 4 secondary
  indexes, 4 procedures, 16 queries. Backfill inserted 27,317 rows, skipped 780
  unchanged, zero conflicts, 207.7 s, 28,097 rows total; 44 SQL cases and 16
  queries pass; 13 table hashes identical before and after; 140 tests pass.
- News v1.1–v1.6: 8 provider adapters (5 disclosure, 3 GDELT discovery), 2,825 raw to 2,810 canonical, three
  providers usable and two returning HTTP 403, replay from the frozen snapshot
  with 0 network calls and the same core SHA-256, and 1,019 duplicate-headline
  flags audited.
- Repro gates: H5 ran 33 tests and both gates passed over 1,135,876 prediction
  rows; ICUE re-verified 1,850 files with 0 mismatches, scanned 21,106,094
  rows with 0 guard violations, and recomputed 2,160 values with a maximum
  difference of 1.11e-16.

Then the boundary box, deliberately: no system here has processed a billion
rows.

## Slide 3 — Q1 reference architecture (1:45)

One store, one control plane, one read model. Producers feed a staged batch —
Parquet sorted by key, batch id derived from content hash. The batch lands in
immutable partitions — time × tenant, columnar, one file per partition, append
and never edit. A read model sits beside it, pruned, with a covering index only
where point operations are needed. The only mutable part is a small
transactional control plane: lease plus monotonic fence, pointer plus expected
generation, idempotency key, per-source rate reservation. VNFinLake implements
that pattern with DynamoDB `transact_write_items` checking lease, fence, expiry
and pointer generation in one transaction. Manifests and replay give counts,
hashes and pipeline version so the same fixed input rebuilds to the same hash —
that is H5, ICUE and the dataset lock.

Why this shape and not "just a database": three operations decide the design —
mutation, which is expensive at 1B; partitioned plans, where metadata grows;
and the entity key, where one wrong column collides rows. And each of those is
already visible in code I wrote: a full-table upsert when unfiltered, 403
single-file partitions, and a ticker that exists on two exchanges.

What is implemented versus proposed: staging, conditional object writes,
readback hash checks, fenced lease and pointer, partitioned Parquet, covering
indexes and guard triggers exist. Time-first partitioning at 1B, the columnar
read copy, partition-drop retention and keyset pagination are proposed. Every
1B-scale cost — index cost, plan time, compaction cadence — is assumed, not
measured.

## Slide 4 — Insert (1:45)

Stage, sort, write once, make retries harmless.

What exists: source files are spooled into Parquet batches before touching the
table, bad rows are rejected first, then one write pass; `spark_ingest.py`
flushes at 250,000 rows. Demonstrated: the rebuild numbers on the slide, and
the 5-market slice with its hashed lock record.

Idempotency is by content, not by hope. VNFinLake derives the batch id from
`sha256(body)` plus layer, uploads with `If-None-Match="*"`, re-reads the object
and compares the stored SHA-256, and a retry returns `already_present`.
MarketLab does the same in SQL: 27,317 inserted, 780 unchanged, zero conflicts
in 208 s under `UPDLOCK,HOLDLOCK`, and a conflicting value is an error 51012 or
51015.

The limitation I would fix first: the unfiltered upsert on VSEF falls back to a
full replace — that is O(table) per batch — and staging holds a Python frame up
to 250k rows. Index maintenance cost was never measured.

At 1B: sort by tenant, time, entity before the write, load one partition at a
time, defer or drop secondary indexes during load, use bulk paths (PostgreSQL
COPY, SQL Server bulk insert), not row inserts. The bottlenecks are index write
amplification, WAL or checkpoint and statistics maintenance, and per-row
partition routing. Say the trade-off out loud: index now means fast reads and
every insert pays; index later means fast load and reads are blocked. And the
load rate at 1B is unknown — 12.1M in 121 s is a local rebuild, not a benchmark.

## Slide 5 — Update (1:50)

Append the correction and release it with a pointer.

Implemented: version rows instead of editing them. PIT membership is SCD-2 —
`effective_from` inclusive, `effective_to` exclusive — so a correction is a new
interval. The progression was 2,010 membership rows at v5, rebuilt as 2,670
intervals at v7, from 2,096 extracted events.

Implemented and demonstrated: atomic activation. VNFinLake swaps a pointer whose
generation is checked in the same DynamoDB transaction as lease owner, fence and
expiry, so a stale writer is refused and a repeat is a no-op. Ten rounds of
twelve processes gave exactly one winner per round, 110 rejections, and old
owners accepted zero times.

Idempotent mutation: `record_once` keys are created once and never overwritten;
changing a stored forecast or run raises an error. MarketLab mirrors it — skip
if equal, reject if different, immutable triggers.

The limitation I would fix first, again: VSEF's upsert is a full-table rewrite
when no symbol/timeframe filter is given, and publishing is `rmtree` then
`rename`, which is not atomic — `spark_ingest.py` lines 175–180. That is
O(table) per batch plus a crash window.

At 1B there are two legal paths: append a version or delta file and compact on a
schedule, or set-based MERGE inside one partition, which rewrites the files that
hold matching rows — that is the documented Iceberg behaviour — and in a row
store leaves dead tuples and vacuum debt. Decision rule: rare and auditable
corrections go append plus pointer; frequent single-row corrections go to a row
store with partition-local MERGE and a vacuum budget. Measure both.

## Slide 6 — Delete (1:55)

Drop the partition, not a million rows.

Honest start: no legacy system does partition drop or bulk row delete. VSEF
replaces whole tables; VNFinLake keeps S3 versions and restores objects — 2,563
objects, 214 MB, 52.6 s, in an isolated namespace, same region; MarketLab blocks
deletes through foreign keys and guard triggers. So the partition lifecycle on
this slide is a proposal, and I label it SCALE rather than claiming it.

What I would build at 1B: time-partitioned retention. DROP TABLE or DETACH
PARTITION removes a period far faster than a bulk DELETE and avoids the vacuum
it creates — PostgreSQL §5.13, and SQL Server can switch an aligned partition
out if table and indexes are aligned. On an object store, delete or rewrite
partition prefixes; no vacuum, but orphan files and snapshot expiry have to be
managed. And erase-by-entity — a subject request — needs an entity index across
raw, curated and backup copies and a retention decision per copy. That is an
architecture choice, not a query.

Three mechanisms, three failure modes: drop or detach is seconds per period and
no vacuum, but destructive if the bound is wrong; bulk DELETE writes WAL for
every row, leaves dead tuples and replicates to every copy; soft delete plus TTL
is cheap to write but every reader must filter, space is reclaimed only at
purge, and TTL is asynchronous.

Partition granularity is itself a trade-off: PostgreSQL warns that planning
time and memory grow with many partitions. Start with 12–36 time partitions
plus a tenant dimension — more is not automatically better.

## Slide 7 — Query (1:55)

Three access paths, three mechanisms, and the venue in the key.

Implemented: a covering index in MarketLab — `IX_DailyPrice_Date` and
`IX_IndexMembership_Stock` carry `INCLUDE` payload columns; PostgreSQL §11.3
says leading equality columns bound the scan and INCLUDE columns are checked in
the index. Partition pruning in the VSEF lakehouse: 403 partitions equal 403
files keyed market/timeframe/symbol; Spark discovers partition columns from the
paths and prunes on them, so a symbol + timeframe + date query reads 1 of 403
files, mean 29,285 rows per file. Columnar compression: 11,802,020 rows in
177 MB, about 15.7 bytes per row compressed, against 100–300 bytes per row in my
raw assumption; SQL Server documents roughly 10× for columnstore on this kind of
table.

The key has to include the venue. Ticker SCC is Semirara on PSEi at 23.90 and
Siam Cement on SET50 at 388.00 — 1,023 shared dates, different closes. With
market, symbol, timeframe, datetime and source in the key there are 0 duplicates,
and 5,505,989 keys hold two provider rows by design because source is part of
the key.

What I would add at 1B: keyset pagination because a large OFFSET still computes
the skipped rows (§7.6); BRIN on the time column — small, block-range summaries,
lossy so rows are rechecked (§71.1); a separate read copy, columnar for scans
and a row store only for point updates; and plan checks on the pruned query
only.

What would break first: too many partitions (plan time and memory), a hot
partition, a filter column that is not in the partition path, and OFFSET
pagination.

## Slide 8 — Bottlenecks and trade-offs (1:50)

Six operations, six bottlenecks, each anchored in something I ran — or in one
case, explicitly not run.

Bulk insert: index write amplification, WAL and statistics; index now against
rebuild later; 12.1M rows rebuilt in 121 s with no index cost measured. Point
read: hot partition, random I/O, cache misses; row store against columnar;
covering index in MarketLab, 1 of 403 files in VSEF. Range scan: full scans,
plan time, memory; columnar against cheap row updates; 15.7 bytes per row
compressed against 100–300 assumed raw. Single-row update: page splits, bloat,
index churn, vacuum debt; mutable state against append plus compaction; my own
upsert is a full rewrite and SCD-2 intervals are the alternative. Bulk delete:
WAL, vacuum, replicas, backup windows; partition drop against DELETE against
TTL; none of it at scale — PostgreSQL documents DROP and DETACH as the fast
path. Erase by entity: no entity index across raw, curated and backups;
retention against compliance; not implemented, and it needs an entity index by
construction.

Cross-cutting trade-offs: consistency — a conditional write is cheap for one
entity and needs a transaction across entities, and DynamoDB transactions are
bounded at 100 actions and 4 MB; one node against a cluster — distribution buys
scan throughput and pays shuffle for point lookups and coordination for
updates; storage — columnar buys scan and compression, row store buys point
mutation.

And the five numbers I would measure first: bulk-load rate, point-lookup P95,
range-scan elapsed, one-partition rewrite, erase-by-entity time. None of them is
measured at 1B — all ASSUME.

## Slide 9 — Q2 failure taxonomy (1:40)

What failed is data, not a status code.

Two real acquisitions. EOD crawl, 30 PSEi symbols, 90 attempts: 49 empty, 30
mapping_missing, 11 failed with HTTP 404 — zero usable rows, reported as
`partial_eod_with_public_provider_gaps` rather than as zero. News v1.1, 8
disclosure providers: 3 returned records — HOSE 920, IDX 1,116, PSE EDGE 774 —
giving 2,810 canonical rows from 2,825 raw; SET and Bursa returned HTTP 403;
GDELT BigQuery needs a billed project; GDELT bulk failed certificate
validation; GDELT HTTP discovery is disabled. The pipeline has a closed status
taxonomy — success, partial, rate_limited, failed, provider_unavailable,
runtime_network_blocked, empty, mapping_missing, not_attempted — plus a network
smoke check before blaming a provider.

Now the correction I made to my own reading, because it is the point of the
slide. Three live news acquisitions gave 3,049, 3,049 and 2,810 canonical rows.
The difference is one transient IDX per-security failure: IDX went from 1,355 to
1,116 rows, minus 239, classified `PROVIDER_UNAVAILABLE` and surfaced as
`FAIL_PROVIDER_ACQUISITION_VARIABLE`. The canonicaliser did not drift: replaying
from the frozen raw snapshot with zero network calls reproduced 2,810 rows and
the same core SHA-256.

Why it matters: a live count is a property of the source at that minute; the
transform must be deterministic; and the run has to say which of the two it is
reporting. A crawler that reports 2,810 without the failure record has hidden a
239-row gap.

## Slide 10 — Rate limits and recovery (1:55)

Pace locally, coordinate globally, state the loss window.

Implemented: client pacing at 180 requests per minute, 0.45 s minimum interval,
jitter; retries only on 429, 5xx and timeouts with exponential backoff from a
2 s base; the wait value in an error message is honoured; and `rate_limited` is
a distinct status from `failed`.

The lesson I learned the hard way: a local limiter is not a limit. A
process-local rate limiter is bypassed by a second collector, so VNFinLake moved
the reservation into DynamoDB with a `next_at` condition and 10.1 s per source,
so a cold start cannot reset it. Leases and fences: an expired owner can never
publish and pointer generation is checked in the same transaction. Restart: an
injected disconnect gave an archive gap of 61.6 s, end-to-end recovery 111.0 s,
zero duplicate events — and missed events were not measured, which is a gap I
state rather than hide.

Stated limits: the pending-batch journal sits on ephemeral task storage and the
code reports `durable_journal=False` with a real loss window; 18 alarms are
wired but there are 0 confirmed subscriptions; the recovery drill restored
2,563 objects, 214 MB, in 52.6 s in an isolated namespace in the same region —
that is not disaster recovery.

Proposed at scale: per-host queues with bounded concurrency and a circuit
breaker on repeated 429 or 5xx, with backpressure rather than more workers;
never rotate identities, keys or IPs to evade a quota — RFC 6585 says 429 means
too many requests and a Retry-After may be sent; and a durable journal outside
the task before any zero-loss claim.

## Slide 11 — Heterogeneous sources and schema (1:50)

One schema, an adapter per source, an honest capability matrix.

Implemented: a capability matrix per provider rather than optimistic code —
timestamp precision, which varies from announcement datetime to epoch seconds to
date-only, company filter, date filter, pagination style, observed rate limit,
authentication needed, licence needed, blocking reason. Do not invent missing
facts: date-only is never given a clock time; price and volume are separate, and
PSE EDGE publishes value, so 39,967 PSEi rows carry NULL volume instead of a
synthetic share count; timezone is mapped per market; six or more column-alias
spellings map to one canonical schema. Every row carries `pipeline_version`, the
raw provider payload is kept beside the normalised copy, and the served dataset
is locked by file hashes. Drift is a hard stop: VNFinLake rejects schema, unit
or adjustment changes and pins its configuration by SHA-256 and byte length.

How I would run it at scale: contract tests per adapter against a stored
fixture, failing the build rather than the load; immutable, addressable raw
payloads so a parser change re-derives canonical rows and the difference is
inspected; a quarantine bucket for pages that fail parsing, with a null never
turned into zero; and a schema registry so an unannounced column addition is an
alert.

The case that taught me this: the same column name, different meaning. PSE EDGE
"volume" is trading value. Writing it into a volume column would have
fabricated 39,967 rows of impossible share counts. Null plus a documented policy
was the correct output.

## Slide 12 — Deduplication and entity resolution (1:55)

Duplicates are auditable; syndication is not corroboration; a ticker is not an
identity.

Implemented: a deterministic identity — `news_id` from security, source, URL,
publication time and headline, with normalised URL and headline, and the rule
written into the audit row. Removal is counted: 2,825 raw to 2,810 canonical,
15 duplicate IDs/URLs removed, 1,019 duplicate-headline flags kept for review.
Different source is not a duplicate: the lakehouse key contains source, 5,505,989
symbol-time keys hold two provider rows, VN 1-minute accounts for 4,352,334
keys × 2, and there are 0 duplicates under the full key. The syndication test
marks same domain, same wire, same author or headline similarity at or above
0.92 as `SAME_ORIGIN` or `LIKELY_SYNDICATED`, never `INDEPENDENT`. Result: 0 of
40 frozen events recovered as validated from public archives, because no pair
passed the two-independent-source rule; 20 discovery-only candidates kept and
not promoted.

Entity resolution refuses when unproven: PIT entity candidates stay
`UNRESOLVED`, 0 promoted, when only ticker and exchange exist, because an alias
needs provenance and a validity window. The collision is real — SCC is Semirara
on PSEi at 23.90 and Siam Cement on SET50 at 388.00, 1,023 dates apart by price.
At scale: blocking keys plus an alias table with valid_from, valid_to and a
provenance hash, auto-resolving only on an exact proven alias, everything else
to a review queue with a decision code.

Why it matters for a crawler: two reprints of one press release look like
corroboration to a naive counter. The independence test turns "two sources"
into "one disclosure, two copies", which is the truth.

## Slide 13 — Access, compliance, recovery (1:45)

Permission first: stop on 403, keep only what you may keep, prove the bytes.

Implemented and demonstrated: 403 and 401 are a stop, not a puzzle. SET and
Bursa are recorded `ACCESS_RESTRICTED_HTTP_403`; there is no login, CAPTCHA,
paywall bypass, TLS bypass or hidden endpoint in the code. Robots: one outlet's
internal `/search` was disallowed, so that path was not requested — and I say
clearly that compliance there was procedural, I wrote no robots.txt parser, and
the check is recorded in the report and must not be described as automatic.
Store the minimum: headline, publication time, URL, structured metadata and
hashes; article bodies are not retained
(`COPYRIGHT_SAFE_METADATA_ONLY_BODY_NOT_RETAINED`), 22 Tier-2 records in v1.6.
A rights record per source travels with the provider — licence required,
authentication required, licence unverified.

Recovery, by bytes you can prove: content-addressed raw, key from the content
hash; SHA-256 of the body and the stored gzip kept as object metadata;
conditional PUT; readback HEAD compares size and both hashes before
acknowledgement. Resume by evidence: a crawl skips a symbol only when the
normalised file already covers the window, and failed attempts are recorded per
provider. Deterministic replay: frozen snapshot, zero network calls, 2,810 rows,
identical core SHA-256. Failed runs are kept, never deleted to make a rerun look
clean.

Authority used: RFC 9309 says robots rules are not a form of access
authorization — permission still comes from the source's terms and a written
rights record.

## Slide 14 — Close (1:30)

Six rules I would ship, each backed by a system above: keep raw bytes immutable
and hashed before any transform; one key of tenant or market, entity, time and
source, with the SCC collision to prove why; partition by time, prune by path,
one file per partition, as in 403 of 403; corrections append and publish by
pointer, never overwrite; classify every failure, because a live count is not a
transform result — nine statuses, 3,049 against 2,810; and measure before
choosing the engine — the five numbers on slide 8.

What I would not build: one mutable row table serving both point updates and
billion-row scans; a crawler that rotates identities, keys or IPs to beat a
quota; a deduplicator that deletes the evidence of what it removed; or a global
"latest" flag every reader must remember to filter.

Sources and disclosure: the six own systems were read-only; PostgreSQL §5.13,
§7.6, §11.3, §24.1, §71.1, SQL Server partitioning and columnstore guidance,
Spark Parquet, Iceberg, S3, DynamoDB, RFC 9309 and RFC 6585 are the external
anchors; Hermes (DeepSeek) read the repositories, fetched the documentation and
drafted the slides, and a verification script re-read 58 headline numbers from
the named artifact — 58 checks, all passing. Other figures were checked by
reading their source file, not by the script.

Thank you — happy to take questions.

---

### Timing summary

| Slide | Topic | Time | Cumulative |
|---|---|---|---|
| 1 | Title, assumptions, labels | 1:25 | 1:25 |
| 2 | Evidence base | 1:55 | 3:20 |
| 3 | Q1 reference architecture | 1:45 | 5:05 |
| 4 | Insert | 1:45 | 6:50 |
| 5 | Update | 1:50 | 8:40 |
| 6 | Delete | 1:55 | 10:35 |
| 7 | Query | 1:55 | 12:30 |
| 8 | Bottlenecks and trade-offs | 1:50 | 14:20 |
| 9 | Q2 failure taxonomy | 1:40 | 16:00 |
| 10 | Rate limits and recovery | 1:55 | 17:55 |
| 11 | Heterogeneous sources | 1:50 | 19:45 |
| 12 | Deduplication and entities | 1:55 | 21:40 |
| 13 | Access, compliance, recovery | 1:45 | 23:25 |
| 14 | Close, sources, AI use | 1:30 | **24:55** |

**Running long?** Drop the VNFinLake row detail on slide 2 to one sentence (saves
~30 s) and skip the "three mechanisms, three failure modes" table on slide 6
(saves ~25 s).
**Running short?** Expand the five-number list on slide 8 with why each one
changes the design (adds ~40 s).
