# TEMIX Part 2 — Research Presentation

**Author:** Luong Minh Quan ([@nicholas-atptit](https://github.com/nicholas-atptit)), independent researcher, Hanoi, Vietnam.

Submission repository for **Part 2** of the TEMIX technical assessment: a
14-slide research presentation answering two questions about data engineering
at scale, delivered as a 25-minute talk plus 20 minutes of Q&A. Part 1 (5G
smart-port feasibility and predictive QoS) is a separate repository and is not
included here.

**Final submission artifacts:**
[Slides PDF](presentation/TEMIX_Part2_Slides.pdf) ·
[Slides PPTX (editable)](presentation/TEMIX_Part2_Slides.pptx) ·
[Beamer source](source/TEMIX_Part2_Slides.tex) ·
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

1. **A grounded reference architecture for a billion-record table.** The talk
   derives one store, one control plane and one read model from six implemented
   systems: a Spark/Parquet lakehouse, an AWS lake ingestion pipeline, a SQLite
   exact-key ledger, a SQL Server 2025 VN30 database, a news ingestion pipeline
   and a reproducibility-packaging system. It covers insert, update, delete,
   query, failure modes and the five numbers to measure before choosing an
   engine, while stating plainly that no system in evidence has processed one
   billion rows.
2. **A reliability and compliance model for data acquisition.** An eight-adapter
   provider pipeline with a closed failure taxonomy, timestamp-precision checks,
   deterministic replay, schema capability matrix, auditable deduplication and
   entity-resolution rules; global rate-limit coordination through conditional
   writes; and an explicit compliance position (stop on 403/401, no identity
   rotation, robots/paywall/ToS controls documented rather than automated).
3. **An honest evidence boundary.** Every quantitative claim is labelled
   IMPLEMENTED, DEMONSTRATED, LIMIT, SCALE or ASSUMPTION; measured figures come
   from named artifacts, proposed designs are not presented as benchmarks, and
   the failed recall gate (0.778 < 0.80; 0/40 freeze events recovered) and the
   missing robots.txt reader are stated openly.
4. **A presentation package built for scrutiny.** Fourteen 16:9 frames with
   consistent evidence labels, 3,467 words of embedded speaker notes
   (about 24:55 at 139 words/min), a technical Q&A preparation, a 16-source
   reference list and a detailed evidence summary.

---

## 4. Methodology and evidence standard

- **Claim classes.** Every slide marks its claims with one of five labels:
  `IMPL` (implemented), `DEMO` (demonstrated/measured), `LIMIT` (known limit),
  `SCALE` (design for billion-record scale) or `ASSUME` (assumption). The
  definitions and sources are in `evidence/PART2_EVIDENCE_BASE_EN.md`.
- **Read-only evidence.** All measurements are read-only queries against
  already-existing Parquet/JSON/CSV artifacts from six systems the author owns:
  VSEF lakehouse, PIT, H5, model-decay ledger, VNFinLake, MarketLab VN30, news
  ingestion v1–v1.6 and ICUE. No legacy system was modified and no experiment
  was re-run for this presentation.
- **Verification standard.** A claim-check pass re-read 58 headline numbers
  from their named source artifacts (58/58 matched). Remaining figures were
  verified by reading the named source file. The 16 external references were
  resolved before submission and are listed in `references/REFERENCES.md`.
- **Talk structure.** Slide 1 states the two questions, assumptions and
  evidence labels; slides 2–9 answer Question 1 (evidence base, architecture,
  insert, update, delete, query, bottlenecks); slides 10–13 answer Question 2
  (acquisition reality, reliability, schema/source diversity, deduplication,
  compliance); slide 14 closes with six rules, references and the AI-use
  declaration.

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
  rate-limit reservation, micro-batching and a durable journal (provider→S3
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

- **Six rules to ship:** keep raw bytes immutable and hashed before any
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
  Parquet/JSON/CSV artifacts. No legacy system was modified and no experiment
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
                TEMIX_Part2_Slides.pptx   same deck, editable, notes embedded
source/         TEMIX_Part2_Slides.tex   LaTeX Beamer source (self-contained:
                                         TikZ only, no external images)
evidence/       PART2_EVIDENCE_BASE_EN.md   research evidence summary (EN)
                PART2_REVIEW_SUMMARY_VI.md  same evidence in Vietnamese, with
                                            the implemented/not-implemented split
                part1_baseline_sha256.txt   hashes of the eight Part 1 files
                                            pinned for cross-repository checks
supporting/     TEMIX_Part2_Speaker_Notes.md  per-slide notes, ~24:55 at 139 wpm
                TEMIX_Part2_QA_Prep.md        technical Q&A preparation
references/     REFERENCES.md             16 cited sources, all resolved
candidate_brief/  the official Part 2 brief and the package overview
```

The speaker notes and Q&A preparation are kept in `supporting/`, separately
from the deck, so the delivered PDF/PPTX stays clean.

Slide-by-slide structure, all 14 frames:

1. Title: "A billion rows, and a web that does not cooperate" — the two
   questions, the evidence labels (code / demonstrated / limit / proposed /
   assumption) and the Q1 workload assumptions.
2. Evidence base: six systems, what exists and what was measured.
3. Q1 reference architecture: one store, one control plane, one read model.
4. Q1 insert: stage, sort, write once, make retries harmless.
5. Q1 update: append the correction, release it with a pointer.
6. Q1 delete: drop the partition, not a million rows.
7. Q1 query: three access paths, three mechanisms, the venue in the key.
8. Q1 bottlenecks: six operations, six bottlenecks, the five numbers to
   measure.
9. Q2 acquisition reality check: a failure taxonomy, not a status code.
10. Q2 reliability: pace locally, coordinate globally, state the loss window.
11. Q2 schema change and source diversity: one schema, an adapter per source,
    an honest capability matrix.
12. Q2 deduplication and entity resolution: duplicates are auditable,
    syndication is not corroboration, a ticker is not an identity.
13. Q2 access restrictions and compliance: stop on 403, keep only what you may
    keep, prove the bytes.
14. Close, sources and AI use: six rules to ship, and what not to build.

---

## 9. Rebuilding and verification

The PDF is compiled from the shipped Beamer source with `pdflatex` (run twice
for references). Requirements: a TeX distribution with `beamer`, `tcolorbox`,
`tikz`, `booktabs`, `lmodern`, `csquotes`, and the `newunicodechar` package
used for the Vietnamese and mathematical glyphs.

```
cd source
pdflatex -interaction=nonstopmode -halt-on-error TEMIX_Part2_Slides.tex
pdflatex -interaction=nonstopmode -halt-on-error TEMIX_Part2_Slides.tex
```

The source uses `aspectratio=169` and contains no external graphics, so the
compiled PDF is self-contained. The PPTX is an independent editable rendition
of the same 14 frames with the speaker notes embedded per slide.

The deck was checked for: 14 frames, 16:9 geometry, no overfull boxes, and no
clipped text on any frame (verified by rendering every page and inspecting it).

Verification status of this package:

- Deck: 14 slides, 16:9, PDF 183,449 B; PPTX 99,626 B with notes on 14/14
  slides.
- Talk length: 3,467 words of embedded speaker notes ≈ 24:55 at 139 words per
  minute (limit 25 minutes).
- References: 16 sources; all URLs resolved before submission and listed in
  `references/REFERENCES.md`.
- Cross-check: no Part 1 deliverable is included in this repository, and the
  Part 1 repository contains no Part 2 deliverable. The eight Part 1 files
  pinned in `evidence/part1_baseline_sha256.txt` match the current Part 1
  submission artifacts (refreshed after the final Part 1 document rebuild).

---

## 10. References and acknowledgements

- [`references/REFERENCES.md`](references/REFERENCES.md) — the 16 external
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

AI-powered development tools (OpenAI Codex and Hermes Agent, DeepSeek) were
used to assist with code implementation, debugging, refactoring, and technical
documentation, supporting development efficiency and code quality.

The research problem formulation, methodological framework, experimental
design, analytical decisions, model evaluation, interpretation of findings, and
research recommendations were directed by the authors.

All AI-assisted implementations were subject to technical review, testing, and
empirical validation. The authors retain full responsibility for the scientific
integrity, reproducibility, and accuracy of the submitted work.

Tools and verification: OpenAI Codex (analysis and reporting code in the
systems whose evidence is cited) and Hermes Agent / DeepSeek (read-only review
of the evidence repositories, documentation lookup, claim checking, and
preparation of the Beamer source, PPTX rendition, speaker notes, Q&A
preparation and this repository). A claim-check pass re-read 58 headline
numbers from their source artifacts (58/58 matched); the remaining figures
were checked by reading the named source file. Slide 14 and the speaker notes
carry the same declaration.
