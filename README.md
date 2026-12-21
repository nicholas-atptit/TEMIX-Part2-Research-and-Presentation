# TEMIX Part 2 — Research Presentation

Submission repository for **Part 2** of the TEMIX technical assessment: a
14-slide research presentation answering two questions about data engineering
at scale, delivered as a 25-minute talk plus 20 minutes of Q&A.

Part 1 (5G smart-port feasibility and predictive QoS) is a separate repository
and is not included here.

---

## 1. The two official questions

Source: `candidate_brief/README_CANDIDATE.md` (verbatim from the sealed
candidate package).

> **Question 1.** A table with **one billion records**. How do you insert,
> update, delete and query efficiently? What problems do you hit at that scale?

> **Question 2.** What are the challenges of **crawling / scraping data**, and
> how do you deal with them?

Format: about 25 minutes of presentation and 20 minutes of questions, at most
14 slides, assumptions and sources stated, demo or code optional.

---

## 2. What the deck answers

The talk is built on systems the candidate has actually built and measured,
and it separates them explicitly from what is only proposed for the
billion-record scale. Both halves of each answer appear on the slide; the
distinction is repeated in the speaker notes and in the Q&A preparation.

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

## 3. Repository contents

```
presentation/   TEMIX_Part2_Slides.pdf   14 slides, 16:9 (the delivered deck)
                TEMIX_Part2_Slides.pptx   same deck, editable, notes embedded
source/         TEMIX_Part2_Slides.tex   LaTeX Beamer source (self-contained:
                                         TikZ only, no external images)
evidence/       PART2_EVIDENCE_BASE_EN.md   research evidence summary (EN)
                PART2_REVIEW_SUMMARY_VI.md  same evidence in Vietnamese, with
                                            the implemented/not-implemented split
                part1_baseline_sha256.txt   hashes of the eight Part 1 files
                                            that must stay unchanged
supporting/     TEMIX_Part2_Speaker_Notes.md  per-slide notes, ~24:55 at 138 wpm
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

## 4. Rebuilding the deck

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

The deck was checked at build time for: 14 frames, 16:9 geometry, no overfull
boxes, and no clipped text on any frame (verified by rendering every page and
inspecting it).

---

## 5. Assumptions and limitations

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

## 6. AI use disclosure

AI assistants were used as development tools:

- **OpenAI Codex** drafted the analysis and reporting code in the legacy
  systems whose evidence is cited, and the Task 1–3 material in Part 1.
- **Hermes Agent (DeepSeek)** read the legacy repositories read-only, fetched
  the PostgreSQL / SQL Server / Spark / Iceberg / AWS / RFC documentation,
  cross-checked every headline number against its source artifact, and drafted
  the Beamer source, the PPTX rendition, the speaker notes, the Q&A preparation
  and this repository.

A claim-check pass re-read 58 headline numbers from their source artifacts
(58/58 matched) while the deck was being built; the remaining figures were
checked by reading the named source file. The disclosure is repeated on the
final slide. The candidate reviewed the deck and this repository but did not
independently recompute every number.

---

## 7. Verification status of this package

- Deck: 14 slides, 16:9, PDF 183,314 B; PPTX 99,128 B with notes on 14/14 slides.
- Talk length: 3,454 words of embedded speaker notes ≈ 24:55 at 138 words per
  minute (limit 25 minutes).
- References: 16 sources, all URLs resolved (HTTP 200) before submission.
- Cross-check: no Part 1 deliverable is included in this repository, and the
  Part 1 repository contains no Part 2 deliverable. The eight Part 1 files
  pinned in `evidence/part1_baseline_sha256.txt` matched at hand-off.

---

## 8. References

- [`references/REFERENCES.md`](references/REFERENCES.md) — the 16 external
  sources cited by the deck (PostgreSQL, SQL Server, Spark, Iceberg, AWS, RFC
  9309, RFC 6585 and the Sitemaps protocol).
- [`candidate_brief/README_CANDIDATE.md`](candidate_brief/README_CANDIDATE.md)
  — the official Part 2 brief; `candidate_brief/README.md` is the package
  overview.
- [`evidence/PART2_EVIDENCE_BASE_EN.md`](evidence/PART2_EVIDENCE_BASE_EN.md)
  and [`evidence/PART2_REVIEW_SUMMARY_VI.md`](evidence/PART2_REVIEW_SUMMARY_VI.md)
  — evidence record for the measured claims in the deck.
