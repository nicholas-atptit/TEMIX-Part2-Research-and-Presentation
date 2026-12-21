# TEMIX Part 2 — Research Presentation

**Author:** Lương Minh Quân ([@nicholas-atptit](https://github.com/nicholas-atptit)).

The slides and speaker notes are in Vietnamese (standard English technical terms
kept); this README and the research documentation are in English.

Submission repository for **Part 2** of the TEMIX technical assessment: a
14-slide research presentation answering two questions about data engineering
at scale, delivered as a 25-minute talk plus 20 minutes of Q&A. Part 1 (5G
smart-port feasibility and predictive QoS) is a separate repository and is not
included here.

**Final submission artifacts:**
[Slides PDF](presentation/TEMIX_Part2_Slides.pdf) ·
[Slides PPTX (editable)](presentation/TEMIX_Part2_Slides.pptx) ·
[Deck source](source/build_slides.py) ·
[Beamer (generated)](source/TEMIX_Part2_Slides.tex) ·
[Speaker notes](supporting/TEMIX_Part2_Speaker_Notes.md) ·
[Q&A preparation](supporting/TEMIX_Part2_QA_Prep.md) ·
[References](references/REFERENCES.md) ·
[Evidence summary (EN)](evidence/PART2_EVIDENCE_BASE_EN.md) ·
[Vietnamese review summary](evidence/PART2_REVIEW_SUMMARY_VI.md)

---

## 1. Project overview

The assessment asks two questions: (1) how would you insert, update, delete
and query a table holding **one billion records**, and what problems arise at
that scale; and (2) what challenges arise when **crawling / scraping data**
and how would you resolve them.

This deck answers both from systems the author has actually built and
measured, and separates them explicitly from designs that are only proposed for
the billion-record scale. Both halves of each answer appear on the slide; the
distinction is repeated in the speaker notes and in the Q&A preparation.

---

## 2. Official questions and format

Source: `candidate_brief/README_CANDIDATE.md` (verbatim from the sealed
candidate package).

> **Question 1.** A table with **one billion records**. How do you insert,
> update, delete and query efficiently? What problems do you hit at that scale?

> **Question 2.** What are the challenges of **crawling / scraping data**, and
> how do you deal with them?

Format: about 25 minutes of presentation and 20 minutes of questions, at most
14 slides, assumptions and sources stated, demo or code optional.

---

## 3. Main research contributions

1. **Implemented data engineering, with evidence.** A Spark/Parquet lakehouse
   (11.8M rows, 253 symbols, 5 markets), an AWS lake with fenced pointer
   publication (course project, run on AWS and removed on 2026-12-07), a
   13-table SQL Server 2025 schema (course project), an exact-key ledger over
   19.9M rows and reproducibility gates. The billion-record answer extends this
   work; no system in evidence has processed one billion rows.
2. **A reliability and compliance model for data acquisition.** An eight-adapter
   provider pipeline with a closed failure taxonomy, timestamp-precision checks,
   deterministic replay, schema capability matrix, auditable deduplication and
   entity-resolution rules; global rate-limit coordination through conditional
   writes; and an explicit compliance position (stop on 403/401, no identity
   rotation, robots/paywall/ToS controls documented rather than automated).
3. **An honest evidence boundary.** Claims are labelled implemented, tested, run, limit or next; measured figures come from named artifacts, unbuilt work is marked as such, and
   the failed recall gate (0.778 < 0.80; 0/40 freeze events recovered) and the
   missing robots.txt reader are stated openly.
4. **A presentation package built for scrutiny.** Fourteen 16:9 frames with
   consistent evidence labels, a full Vietnamese speaking script embedded as speaker notes (about 25 minutes, estimated), a technical Q&A preparation, a 19-source
   reference list and a detailed evidence summary.

---

## 4. Methodology and evidence standard

- **Claim classes.** Slides mark claims with one of five labels:
  `IMPL` (code exists), `TEST` (tested, with results), `RUN` (executed on real data
  or infrastructure), `LIMIT` (current limitation) or `NEXT` (not done). The
  definitions and sources are in `evidence/PART2_EVIDENCE_BASE_EN.md`.
- **Read-only evidence.** All measurements are read-only queries against
  already-existing Parquet/JSON/CSV artifacts from six systems the author owns:
  VSEF lakehouse, PIT, H5, model-decay ledger, VNFinLake, MarketLab VN30, news
  ingestion v1–v1.6 and ICUE. No source system was modified and no experiment
  was re-run for this presentation.
- **Verification standard.** A claim-check pass re-read 73 headline claims from their named source
  artifacts (73/73 matched). Remaining figures were
  verified by reading the named source file. The 19 external references were
  checked against their pages and are listed in `references/REFERENCES.md`.
- **Talk structure.** Slide 1 states the two questions, scope and evidence
  labels; slide 2 the systems built; slides 3–8 answer Question 1 (schema
  design, lakehouse pipeline, insert, update and delete, query, bottlenecks and
  measurement plan); slides 9–12 answer Question 2 (failure classification, the
  AWS collector, rate limits and recovery, data governance); slides 13–14 cover
  research contributions, conclusions and AI use.

---

## 5. Principal empirical findings

**Question 1 — one billion records**

- *Implemented and measured:* a Spark/Parquet point-in-time market-data
  lakehouse (11,802,020 rows, 403 files, 177 MiB, 253 symbols, 5 markets,
  partitioned by `market/timeframe/symbol`) with append, replace and upsert
  publication modes; a SQLite exact-key ledger for model-decay reconciliation
  (19,913,544 seed rows and 6,637,848 collapsed rows, `WITHOUT ROWID`,
  65,536-row batches, 91/91 checks pass); an AWS lake ingestion pipeline with
  DynamoDB conditional writes (`IfNoneMatch="*"`), fenced leases, shared
  rate-limit reservation, micro-batching and a pending-batch
   journal (on ephemeral storage, not yet durable) (provider→S3
  P95 5.75 s over 36,586 events; 10 rounds × 12 processes → exactly one winner
  per round); a SQL Server 2025 VN30 database (13 tables, 10 triggers,
  4 secondary indexes, 4 views, 4 procedures, 16 business queries, 44 SQL
  cases) with `UPDLOCK,HOLDLOCK` idempotent upserts and all-or-nothing
  session application (27,317 inserted / 780 unchanged / 0 conflicts,
  28,097 rows in 208 s).
- *Proposed, not measured:* partitioning and BRIN/columnstore choices, MERGE
  or Iceberg rewrite strategy, sharding, compaction, vacuum and index
  maintenance at 10⁹ rows. These are presented as design decisions with
  trade-offs and citations, not as benchmark results.
- *Stated honestly:* **no system in evidence has processed one billion rows.**
  The largest stored table is 11,802,020 rows and the largest single file is
  19,913,544 rows. No engine benchmark, no multi-node Spark, no cross-region
  replication and no PITR drill outside an isolated test were run.

**Question 2 — crawling and scraping**

- *Implemented and measured:* an eight-adapter provider pipeline (5 disclosure
  adapters + 3 GDELT discovery) with a closed status enum, timestamp
  precision checks, provenance-carrying aliases and deterministic replay
  (2,825 raw rows → 2,810 canonical, 15 dropped, 1,019 duplicate-headline
  flags); three live acquisitions returned 3,049 / 3,049 / 2,810 canonical rows
  with the delta traced to one transient per-symbol IDX failure
  (1,355 → 1,116, −239), classified `PROVIDER_UNAVAILABLE` and reported as
  `FAIL_PROVIDER_ACQUISITION_VARIABLE` rather than silently absorbed; an EOD
  crawler that reports 90 attempts / 0 usable rows as
  `partial_eod_with_public_provider_gaps` instead of writing zeros.
- *Stated honestly:* no robots.txt reader is implemented — robots, paywall and
  ToS compliance is a documented process control, not enforced code; URL
  normalisation only collapses whitespace and case and does not strip tracking
  parameters; the recall gate fails (0.778 < 0.80) and 0/40 freeze events were
  recovered from the Tier-2 archive, which is why the full run was not
  executed.

---

## 6. Practical implications

- **Six design rules:** keep raw bytes immutable and hashed before any
  transform; one key = tenant/market + entity + time + source; partition by
  time, prune by path, one file per partition; corrections append and publish
  by pointer rather than overwrite; classify every failure because a live count
  is not a transform result; measure before choosing the engine.
- **What not to build:** one mutable row table serving both point updates and
  billion-row scans; a crawler that rotates identities, keys or IPs to beat a
  quota; a deduplicator that deletes the evidence of what it removed; a global
  "latest" flag every reader must remember to filter.
- **Engineering practice:** batch/sort before loading instead of row-at-a-time
  inserts; use idempotency keys and conditional writes so retries do not
  duplicate; keep a columnar read copy for scans and a row store only for point
  updates; coordinate rate limits in a shared store; treat HTTP 403/401 as
  stop signals and keep a documented per-source permission record; retain
  deduplication audits and remediation evidence rather than silently dropping
  rows.

---

## 7. Scientific limitations and assumptions

- **Limitations.** No system in evidence has processed one billion rows; there
  is no benchmark of engines, no multi-node Spark, no cross-region replication
  and no production PITR drill. Robots.txt, paywall and ToS compliance is a
  documented process control, not enforced code; URL normalisation only
  collapses whitespace and case; the recall gate failed (0.778 < 0.80) and
  0/40 freeze events were recovered, so the full crawl run was not executed.
- All evidence comes from repositories the candidate owns. Those repositories
  are private and are **not** redistributed here; only the measured figures and
  the mechanism descriptions are reported.
- Every measurement is a read-only query against already-existing
  Parquet/JSON/CSV artifacts. No source system was modified and no experiment
  was re-run for this presentation.
- Numbers are reported as measured on a single machine or a single deployment.
  They are not engine benchmarks and are not claimed to be reproducible on
  other hardware.
- "One billion records" is treated as a design target, not a demonstrated
  capability. Where a design recommendation goes beyond evidence, the slide
  says so.
- Time figures (P95 latency, backfill duration) come from the recorded runs
  cited in `evidence/PART2_EVIDENCE_BASE_EN.md`; no new timing was taken.
- The synthetic-data restriction of Part 1 does not apply here, but no
  provider-restricted row-level data is reproduced in this repository.

---

## 8. Repository structure

```
presentation/   TEMIX_Part2_Slides.pdf   14 slides, 16:9 (the delivered deck)
                TEMIX_Part2_Slides.pptx  same content, editable, notes embedded
source/         build_slides.py          slide content; generates both decks
                TEMIX_Part2_Slides.tex   generated LaTeX Beamer source
evidence/       PART2_EVIDENCE_BASE_EN.md   research evidence summary (EN)
                PART2_REVIEW_SUMMARY_VI.md  same evidence in Vietnamese, with
                                            the implemented/not-implemented split
                part1_baseline_sha256.txt   hashes of the eight Part 1 files
                                            pinned for cross-repository checks
supporting/     TEMIX_Part2_Speaker_Notes.md  full Vietnamese speaking script, ~25 min
                TEMIX_Part2_QA_Prep.md        technical Q&A preparation
references/     REFERENCES.md             19 cited sources
candidate_brief/  the official Part 2 brief and the package overview
```

The Q&A preparation is kept in `supporting/`, separately from the deck. The
speaker notes live there and are embedded in the PPTX notes pane.

Slide-by-slide structure (English summary of the Vietnamese titles):

1. Billion-row tables and web data acquisition
2. Systems built and verified
3. Database design: keys and constraints
4. Lakehouse pipeline
5. Insert: idempotent reruns
6. Update and delete: append, then move a pointer
7. Query: keys, indexes and partitions
8. Bottlenecks at one billion rows and what to measure
9. Real crawl results and failure classes
10. VNFinLake: live collection operated on AWS (removed 2026-12-07)
11. Rate limits and recovery
12. Data governance: schema, duplicates, identity, access
13. Research contributions: point-in-time data and reproducibility
14. Conclusions and AI use

---

## 9. Rebuilding and verification

Edit the slide content in `source/build_slides.py` (and the notes in
`supporting/TEMIX_Part2_Speaker_Notes.md`), then run from the repository root:

```
uv run --no-project --with python-pptx==1.0.2 python source/build_slides.py
```

It writes the Beamer source, compiles the PDF with `xelatex` (needs `beamer`,
`tikz`, `booktabs`, `fontspec`, `newunicodechar`) and writes the
PPTX with the speaker notes.

Verification status of this package:

- Deck: 14 slides, 16:9, PDF and editable PPTX with notes on 14/14
  slides; every page rendered and inspected.
- Talk length: a full script of about 4,700 written Vietnamese syllables, roughly
  5,000 spoken with English terms; about 25 minutes at 200–220 per minute. This
  is an estimate; it has not been timed aloud.
- References: 19 sources, listed in `references/REFERENCES.md`.
- Cross-check: no Part 1 deliverable is included in this repository. The eight
  Part 1 files pinned in `evidence/part1_baseline_sha256.txt` match the current
  Part 1 artifacts.

---

## 10. References and acknowledgements

- [`references/REFERENCES.md`](references/REFERENCES.md) — the 19 external
  sources cited by the deck (PostgreSQL, SQL Server, Spark, Iceberg, AWS, RFC
  9309, RFC 6585 and the Sitemaps protocol), plus the list of six own systems
  read read-only and not redistributed.
- [`candidate_brief/README_CANDIDATE.md`](candidate_brief/README_CANDIDATE.md)
  — the official Part 2 brief; `candidate_brief/README.md` is the package
  overview.
- [`evidence/PART2_EVIDENCE_BASE_EN.md`](evidence/PART2_EVIDENCE_BASE_EN.md)
  and [`evidence/PART2_REVIEW_SUMMARY_VI.md`](evidence/PART2_REVIEW_SUMMARY_VI.md)
  — evidence record for the measured claims in the deck.

The TEMIX assessment brief supplied by the organiser is used as received. The
six systems whose measurements are cited remain private and are not
redistributed in this repository.

---

## 11. AI Use Declaration

OpenAI Codex and Hermes Agent (DeepSeek) assisted with code implementation,
debugging, refactoring, documentation and drafting the slides. Anthropic Claude
Code assisted with the consistency audit, fact checks against the source
artifacts, rewriting and language revision, drafting and translation of the Vietnamese slides and speaking script, and layout.

The author directed the problem formulation, methods, analysis and conclusions,
reviewed and tested the AI-assisted work, and takes full responsibility for it.

Tools and verification: OpenAI Codex (analysis and reporting code in the
systems whose evidence is cited), Hermes Agent / DeepSeek (read-only review of
the evidence repositories, documentation lookup, claim checking and drafting of
this repository) and Claude Code (audit, fact checks, rewriting, Vietnamese translation of the slides and notes, and rebuild of the
deck and its companion documents). A
claim-check pass re-read 73 headline claims from their source artifacts (73/73
matched); the remaining figures were checked by reading the named source file.
Slide 14 and the speaker notes carry the same declaration.
