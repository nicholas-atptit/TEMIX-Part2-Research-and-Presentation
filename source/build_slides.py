"""Build the Part 2 deck from one content spec.

Writes source/TEMIX_Part2_Slides.tex, compiles it to
presentation/TEMIX_Part2_Slides.pdf, and writes the editable
presentation/TEMIX_Part2_Slides.pptx with speaker notes taken from
supporting/TEMIX_Part2_Speaker_Notes.md.

Style: white background, black text, one navy accent, booktabs tables.

Run from the repository root (needs pdflatex on PATH):

    uv run --no-project --with python-pptx==1.0.2 python source/build_slides.py
"""
import math
import pathlib
import re
import shutil
import subprocess
import tempfile

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEX = ROOT / "source" / "TEMIX_Part2_Slides.tex"
PDF = ROOT / "presentation" / "TEMIX_Part2_Slides.pdf"
PPTX = ROOT / "presentation" / "TEMIX_Part2_Slides.pptx"
NOTES = ROOT / "supporting" / "TEMIX_Part2_Speaker_Notes.md"
FOOTER = "Luong Minh Quan · TEMIX Part 2"
AUTHOR = "Luong Minh Quan"

# Inline markup: [IMPL] [DEMO] [LIMIT] [SCALE] [ASSUME], **bold**, `code`.
TAGS = ("IMPL", "DEMO", "LIMIT", "SCALE", "ASSUME")
TOKEN = re.compile(r"(\[(?:IMPL|DEMO|LIMIT|SCALE|ASSUME)\]|\*\*.+?\*\*|`.+?`)")


# ------------------------------------------------------------------ content
def head(text):
    return ("head", text)


def items(*rows):
    return ("list", list(rows))


def table(header, rows, widths, dense=False):
    return ("table", header, rows, widths, dense)


def para(text):
    return ("para", text)


def equation(latex, plain_text):
    return ("eq", latex, plain_text)


def cols(*columns):
    return ("cols", list(columns))


SLIDES = [
    {"kind": "title"},
    {
        "section": "Evidence",
        "title": "Evidence base: six systems, none at one billion rows",
        "rows": [table(
            ["System", "What I built", "What was measured"],
            [
                ["VSEF lakehouse", "Spark/Parquet market-data lake with point-in-time membership",
                 "11.8M rows in 403 files; 12.1M rows rebuilt in 121 s"],
                ["VSEF decay ledger", "SQLite exact-key ledger with composite-key upsert",
                 "19.9M rows cross-walked; 91/91 checks pass"],
                ["VNFinLake", "AWS S3 lake, DynamoDB leases and pointers, live collector",
                 "Provider-to-S3 P95 5.75 s (36,586 events); 12 writers, 1 winner in 10/10 rounds"],
                ["MarketLab VN30", "SQL Server 2025: 13 tables, guard triggers, procedures",
                 "27,317 inserted, 780 unchanged, 0 conflicts in 208 s"],
                ["News pipeline", "8 provider adapters, canonical schema, replay",
                 "2,825 raw to 2,810 canonical rows; 2 providers returned HTTP 403"],
                ["H5 and ICUE gates", "Locked reproducibility checks",
                 "33 tests pass; 21.1M rows scanned, 0 guard violations"],
            ],
            [0.18, 0.39, 0.43], dense=True,
        )],
        "takeaway": "Largest stored table: 11.8M rows; largest file: 19.9M rows. Statements about 1B rows are design proposals.",
        "source": "Source artifacts for every figure: `evidence/PART2_EVIDENCE_BASE_EN.md`. All systems were read-only.",
    },
    {
        "section": "Question 1",
        "title": "Architecture: immutable partitions and a small control plane",
        "rows": [
            ("flow", [
                ("Producers", "Exchanges, disclosures, archive pages, files"),
                ("Staged batch", "Parquet sorted by key; content hash as batch ID"),
                ("Immutable partitions", "Time × tenant, columnar; append, never edit"),
                ("Read copy", "Pruned scans; covering index for point lookups"),
            ], ("Control plane (the only mutable part)",
                "lease and fence, version pointer, idempotency key, rate limits. In VNFinLake one DynamoDB "
                "transaction checks lease, fence, expiry and pointer.")),
            items(
                "[IMPL] Staged batches, conditional writes, fenced pointer swap, partitioned Parquet, covering indexes.",
                "[SCALE] Time-first partitioning at 1B, columnar read copy, partition drop, keyset pagination.",
                "[ASSUME] Index cost, planning time, compaction cadence and money cost at 1B are not measured.",
            ),
        ],
        "takeaway": "Mutation, partition metadata and the choice of key determine the design.",
        "source": "Spark Parquet partition discovery; Apache Iceberg; PostgreSQL §5.13; DynamoDB `TransactWriteItems`.",
    },
    {
        "section": "Question 1",
        "title": "Insert: stage, sort, write once, make retries safe",
        "rows": [cols(
            (0.49, [head("What I built"), items(
                "[DEMO] Lake rebuild: 18.1M rows read, 12.1M written in 121 s, 0 failed files.",
                "[IMPL] Stage to Parquet; reject bad rows before the table write.",
                "[DEMO] Batch ID derived from the content hash, so a retried upload changes nothing.",
                "[DEMO] SQL backfill: 780 unchanged rows skipped, 0 conflicts.",
                "[LIMIT] An unfiltered upsert rewrites the whole table.",
            )]),
            (0.49, [head("At one billion rows"), items(
                "[SCALE] Sort by tenant, time and entity; load one partition at a time.",
                "[SCALE] Use bulk paths (COPY, bulk insert), not single-row inserts.",
                "[SCALE] Build secondary indexes after the load.",
                "[ASSUME] The load rate at 1B is unknown: 121 s was a local rebuild, not a benchmark.",
            )]),
        )],
        "takeaway": "Trade-off: index during the load (every insert pays) or after it (reads wait).",
        "source": "`spark_ingest.py`; VNFinLake `live/archive.py`; MarketLab backfill report; lakehouse ingestion runs.",
    },
    {
        "section": "Question 1",
        "title": "Update: append the correction, then move a pointer",
        "rows": [cols(
            (0.49, [head("What I built"), items(
                "[IMPL] Membership history as validity intervals (SCD-2): a correction is a new interval.",
                "[DEMO] Atomic pointer swap: 10 rounds × 12 writers, one winner each; stale writers refused.",
                "[IMPL] Write-once records: a conflicting value raises an error.",
                "[LIMIT] Lake publish deletes, then renames: not atomic, so a crash window exists.",
            )]),
            (0.49, [head("Two paths at one billion rows"), table(
                ["Path", "Cost"],
                [
                    ["Append a delta file, compact, repoint", "Cheap writes; compaction must be scheduled and monitored"],
                    ["MERGE inside one partition", "Rewrites affected files; a row store accumulates vacuum debt"],
                ],
                [0.45, 0.55],
            )]),
        )],
        "takeaway": "Rare, auditable corrections favour append and repoint; frequent single-row updates favour a row store.",
        "source": "PostgreSQL `MERGE` and §24.1; Apache Iceberg MERGE; VNFinLake `pipeline/state.py`, `pipeline/ledger.py`.",
    },
    {
        "section": "Question 1",
        "title": "Delete: drop the partition, not the rows",
        "rows": [
            table(
                ["Mechanism", "Speed and cost", "Main risk"],
                [
                    ["DROP or DETACH partition", "Far faster than bulk DELETE; no vacuum", "Destructive if the boundary is wrong"],
                    ["Bulk DELETE", "Log records for every row; dead tuples", "Vacuum debt; replicated to every copy"],
                    ["Soft delete with TTL", "Cheap write; space freed only at purge", "Every reader must filter"],
                ],
                [0.28, 0.36, 0.36],
            ),
            items(
                "[LIMIT] None of my systems drops partitions or bulk-deletes rows: this is a design, not a result.",
                "[SCALE] Start with 12–36 time partitions plus tenant; too many partitions slow query planning.",
                "[SCALE] Erasure by entity needs an entity index across raw, curated and backup copies.",
            ),
        ],
        "takeaway": "Retention is cheap when it follows the partition key; erasure by entity is a separate problem.",
        "source": "PostgreSQL §5.13 and §24.1; SQL Server partitioned tables and aligned indexes.",
    },
    {
        "section": "Question 1",
        "title": "Query: prune partitions and keep the venue in the key",
        "rows": [
            cols(
                (0.49, [head("What I built"), items(
                    "[IMPL] Partition pruning: a market, timeframe and symbol query reads 1 of 403 files.",
                    "[IMPL] Covering indexes with `INCLUDE` columns in SQL Server.",
                    "[DEMO] Columnar storage: 11.8M rows in 177 MiB.",
                    "[DEMO] No duplicates under (market, symbol, timeframe, time, source).",
                )]),
                (0.49, [head("At one billion rows"), items(
                    "[SCALE] Keyset pagination instead of a large `OFFSET`.",
                    "[SCALE] BRIN index on time to skip block ranges.",
                    "[SCALE] Columnar copy for scans; row store for point updates.",
                    "[ASSUME] First to break: too many partitions, hot partitions, filters outside the partition path.",
                )]),
            ),
            equation(r"\frac{177\ \text{MiB}}{11{,}802{,}020\ \text{rows}} \approx 15.7\ \text{bytes per row, compressed}"
                     r"\qquad (\text{assumed raw: } 100\text{--}300)",
                     "177 MiB / 11,802,020 rows ≈ 15.7 bytes per row, compressed   (assumed raw: 100–300)"),
        ],
        "takeaway": "Without the venue, 1,023 dates would mix two different companies under the ticker SCC.",
        "source": "PostgreSQL §11.3, §11.9, §7.6, §65.5; Spark Parquet; lakehouse `ohlcv_current`.",
    },
    {
        "section": "Question 1",
        "title": "Bottlenecks, trade-offs and missing measurements",
        "rows": [
            table(
                ["Operation", "Breaks first", "Trade-off"],
                [
                    ["Bulk insert", "Index write amplification, WAL, statistics", "Index now or rebuild later"],
                    ["Point read", "Hot partition, random I/O, cache misses", "Row store or columnar"],
                    ["Range scan", "Full scans, planning time, memory", "Scan speed or cheap row updates"],
                    ["Single-row update", "Page splits, bloat, index churn", "Update in place, or append and compact"],
                    ["Bulk delete", "WAL, vacuum, replicas, backup windows", "Partition drop, DELETE or TTL"],
                    ["Erasure by entity", "No entity index across all copies", "Retention or compliance"],
                ],
                [0.20, 0.42, 0.38],
            ),
            para("**Measure first** (none measured at 1B): bulk-load rate, point-lookup P95, range-scan time, "
                 "one-partition rewrite, time to erase one entity."),
        ],
        "takeaway": "A cluster buys scan throughput at the cost of point lookups and cross-entity updates.",
        "source": "Scenario: append-mostly, reads by entity and time, rare corrections, occasional erasure.",
    },
    {
        "section": "Question 2",
        "title": "Acquisition failures are data and must be classified",
        "rows": [
            table(
                ["Real acquisition", "Result"],
                [
                    ["Price crawl: 30 symbols, 90 attempts", "0 usable rows: 49 empty, 30 unmapped symbol, 11 HTTP 404"],
                    ["News: 8 provider adapters", "3 returned data, giving 2,810 canonical rows; SET and Bursa returned HTTP 403"],
                    ["Three live news runs", "3,049 / 3,049 / 2,810: one temporary IDX failure removed 239 rows, and was flagged"],
                    ["Replay from the raw snapshot", "Same 2,810 rows and same hash, with 0 network calls"],
                ],
                [0.32, 0.68],
            ),
            items(
                "[IMPL] Nine status codes: empty, rate-limited, blocked, unmapped and unavailable are different problems.",
                "[IMPL] A network smoke test runs before a provider is blamed.",
            ),
        ],
        "takeaway": "A live count describes the source at that moment; the transformation must be reproducible.",
        "source": "EOD crawl report; news v1.1 provider report, manifest and capability matrix.",
    },
    {
        "section": "Question 2",
        "title": "Rate limits and recovery: pace centrally, state the loss window",
        "rows": [cols(
            (0.55, [head("What I built"), items(
                "[IMPL] Paced requests with jitter; exponential backoff on rate-limit, server and network errors.",
                "[DEMO] A process-local limiter is bypassed by a second process, so the reservation lives in DynamoDB (10.1 s per source).",
                "[DEMO] Disconnect test: recovered in 111 s with 0 duplicates; missed events were not measured.",
                "[LIMIT] Journal on temporary storage; 18 alarms with no confirmed subscriber; restore drill in one region.",
            )]),
            (0.42, [head("At scale"), items(
                "[SCALE] One queue per host with bounded concurrency.",
                "[SCALE] Circuit breaker on repeated 429 or 5xx: slow down, do not add workers.",
                "[SCALE] A durable journal before any zero-loss claim.",
                "Identities, keys and IP addresses are never rotated to evade a quota.",
            )]),
        )],
        "takeaway": "A process-local rate limiter does not limit a second process.",
        "source": "RFC 6585 (429, `Retry-After`); `rate_limit.py`; VNFinLake acceptance report and hardening evidence.",
    },
    {
        "section": "Question 2",
        "title": "Changing sources: one schema, one adapter per source",
        "rows": [cols(
            (0.49, [head("What I built"), items(
                "[IMPL] Capability matrix per provider: time precision, filters, paging, login, licence.",
                "[IMPL] No invented data: a date-only record gets no clock time.",
                "[IMPL] Raw payload and pipeline version kept with every row.",
                "[DEMO] Schema, unit or adjustment drift stops the pipeline.",
            )]),
            (0.49, [head("At scale"), items(
                "[SCALE] A contract test per adapter against a saved sample; fail the build, not the load.",
                "[SCALE] After a parser change, re-derive from raw and inspect the difference.",
                "[SCALE] Quarantine unparsed pages; a null never becomes zero.",
                "[SCALE] Schema registry: an unannounced column raises an alert.",
            )]),
        )],
        "takeaway": "PSE EDGE “volume” is traded value, not shares: 39,967 rows remain NULL.",
        "source": "`spark_schema.py`; `final_data_verification.json`; `PROVIDER_CAPABILITY_MATRIX.csv`.",
    },
    {
        "section": "Question 2",
        "title": "Duplicates and identity: reprints are not corroboration",
        "rows": [cols(
            (0.52, [head("Deduplication"), items(
                "[IMPL] Deterministic ID from provider, URL, first-seen time and headline.",
                "[DEMO] 2,825 rows to 2,810: 15 duplicates removed; 1,019 repeated headlines flagged, not deleted.",
                "[IMPL] Same wire, author, or headline similarity of at least 0.92 is not independent.",
                "[DEMO] 0 of 40 events passed the two-independent-source rule, so none was promoted.",
            )]),
            (0.45, [head("Entity resolution"), items(
                "[DEMO] `SCC` is Semirara (PSEi) and Siam Cement (SET50).",
                "[IMPL] Ticker plus exchange alone stays `UNRESOLVED`.",
                "[SCALE] Alias table with validity dates and provenance.",
                "[SCALE] Anything not proven goes to a review queue.",
            )]),
        )],
        "takeaway": "If identity or independence cannot be shown, records are neither merged nor counted.",
        "source": "News pipeline v1–v1.6 audits; point-in-time entity candidates; full ASEAN price lake.",
    },
    {
        "section": "Question 2",
        "title": "Access and recovery: permission first, verifiable bytes",
        "rows": [cols(
            (0.49, [head("Access"), items(
                "[DEMO] HTTP 403 is a stop: no login, CAPTCHA or paywall bypass.",
                "[IMPL] Metadata and hashes are kept, not article bodies.",
                "[IMPL] Licence status is recorded per source.",
                "[LIMIT] `robots.txt` was checked by hand for one site; the check is not automated.",
            )]),
            (0.49, [head("Recovery"), items(
                "[IMPL] Raw batches are named by content hash and verified on write and readback.",
                "[IMPL] A resumed crawl skips symbols that already have a normalised file.",
                "[DEMO] Offline replay gives identical rows and hash.",
                "[IMPL] Failed runs are kept, never deleted.",
            )]),
        )],
        "takeaway": "Permission follows the source's terms; robots.txt is not access authorisation (RFC 9309).",
        "source": "News v1.6 audit; VNFinLake `live/archive.py`; `asean_eod_crawler.py`.",
    },
    {
        "section": "Conclusions",
        "title": "Conclusions and AI use",
        "rows": [
            cols(
                (0.52, [head("Design rules"), items(
                    "Keep raw data immutable and hashed.",
                    "Key on market, entity, time and source.",
                    "Partition by time; prune by path.",
                    "Append corrections; publish by pointer.",
                    "Classify every failure.",
                    "Measure before choosing the engine.",
                )]),
                (0.45, [head("Designs I reject"), items(
                    "One mutable table for both point updates and billion-row scans.",
                    "A crawler that rotates identities to beat a quota.",
                    "A deduplicator that deletes its own evidence.",
                    "A “latest” flag that every reader must remember to filter.",
                )]),
            ),
            para("**AI use.** OpenAI Codex and Hermes Agent (DeepSeek) assisted with code, documentation and drafting "
                 "these slides. Anthropic Claude Code assisted with the consistency audit, fact checks against the "
                 "source artifacts, language revision and layout. I directed the research, checked the work and take "
                 "full responsibility."),
        ],
        "takeaway": "Nothing here is measured at one billion rows; the five measurements on slide 8 come first.",
        "source": "PostgreSQL, SQL Server, Spark, Iceberg, AWS S3 and DynamoDB documentation; RFC 9309, RFC 6585. Links: `references/REFERENCES.md`.",
    },
]

TITLE = {
    "title": "Billion-row tables and web data acquisition",
    "subtitle": "Design choices, with evidence from systems I built and measured",
    "author": f"{AUTHOR} · Independent researcher, Hanoi · 21 December 2026",
    "q": [
        ("**Question 1.** A table holds 1 billion records. How do you insert, update, delete and query it, and what breaks?",
         "Partition by time, append instead of editing, drop partitions instead of deleting rows, and measure before "
         "choosing the engine."),
        ("**Question 2.** What makes data crawling and scraping hard, and how would you resolve it?",
         "Classify every failure, pace requests centrally, keep the raw data, and stop when access is refused."),
    ],
    "assume": ("Assumed workload for Question 1.",
               "Append-mostly fact table of 10⁹ rows at 100–300 B each (100–300 GB raw), keyed on market, entity, event "
               "time and source; reads by entity and time; daily batch inserts, exactly once; rare corrections and "
               "erasures; one primary store plus a columnar read copy."),
    "legend": "Labels: [IMPL] code exists   [DEMO] a run shows it   [LIMIT] breaks at scale   "
              "[SCALE] proposed for 1B rows   [ASSUME] not tested",
}


# -------------------------------------------------------------------- LaTeX
def tex_escape(text):
    out = text.replace("\\", r"\textbackslash{}")
    for ch in "&%$#_{}":
        out = out.replace(ch, "\\" + ch)
    out = out.replace("\\textbackslash\\{\\}", r"\textbackslash{}")
    return out.replace("^", r"\textasciicircum{}").replace("~", r"\textasciitilde{}")


def tex(text):
    parts = []
    for piece in TOKEN.split(text):
        if not piece:
            continue
        if piece[0] == "[" and piece[1:-1] in TAGS:
            parts.append(r"\claim{%s}" % piece[1:-1])
        elif piece.startswith("**"):
            parts.append(r"\textbf{%s}" % tex_escape(piece[2:-2]))
        elif piece.startswith("`"):
            parts.append(r"\texttt{%s}" % tex_escape(piece[1:-1]))
        else:
            parts.append(tex_escape(piece))
    return "".join(parts)


def tex_block(block):
    kind = block[0]
    if kind == "head":
        return r"{\small\bfseries %s}\par\vspace{1mm}" % tex(block[1])
    if kind == "list":
        body = "\n".join(r"\item " + tex(row) for row in block[1])
        return "{\\footnotesize\\begin{tight}\n%s\n\\end{tight}}" % body
    if kind == "para":
        return r"\vspace{2mm}{\footnotesize %s\par}" % tex(block[1])
    if kind == "eq":
        return r"\vspace{3mm}{\footnotesize\setlength{\abovedisplayskip}{6pt}\setlength{\belowdisplayskip}{0pt}\[ %s \]}" % block[1]
    _, header, rows, widths, dense = block
    spec = "".join(r">{\raggedright\arraybackslash}p{\dimexpr %.3f\linewidth-2\tabcolsep\relax}" % w for w in widths)
    lines = [(r"{\scriptsize" if dense else r"{\footnotesize") + r"\setlength{\tabcolsep}{3pt}\renewcommand{\arraystretch}{1.2}",
             r"\begin{tabular}{@{}%s@{}}" % spec,
             r"\toprule",
             " & ".join(r"\textbf{%s}" % tex(h) for h in header) + r" \\",
             r"\midrule"]
    lines += [" & ".join(tex(c) for c in row) + r" \\" for row in rows]
    lines.append(r"\bottomrule\end{tabular}\par}\vspace{2mm}")
    return "\n".join(lines)


def tex_flow(boxes, control):
    out = [r"\begin{tikzpicture}[font=\scriptsize,>=Stealth]"]
    for i, (title, text) in enumerate(boxes):
        where = "" if i == 0 else ",right=4.6mm of b%d" % (i - 1)
        out.append(r"\node[draw,line width=0.4pt,text width=30mm,align=left,minimum height=16mm%s] (b%d) "
                   r"{\textbf{%s}\\[1pt]%s};" % (where, i, tex(title), tex(text)))
        if i:
            out.append(r"\draw[->,line width=0.5pt] (b%d) -- (b%d);" % (i - 1, i))
    out.append(r"\end{tikzpicture}\par\vspace{1.5mm}")
    out.append(r"{\scriptsize\textbf{%s:} %s\par}\vspace{1mm}" % (tex(control[0]), tex(control[1])))
    return "\n".join(out)


def tex_row(row):
    if row[0] == "cols":
        out = [r"\begin{columns}[T,onlytextwidth]"]
        for width, blocks in row[1]:
            out.append(r"\begin{column}{%.3f\linewidth}" % width)
            out.extend(tex_block(b) for b in blocks)
            out.append(r"\end{column}")
        out.append(r"\end{columns}")
        return "\n".join(out)
    if row[0] == "flow":
        return tex_flow(row[1], row[2])
    return tex_block(row)


PREAMBLE = r"""% TEMIX Part 2 presentation.
% GENERATED by source/build_slides.py -- edit the content there, not here.
\documentclass[aspectratio=169,10pt]{beamer}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage{newunicodechar}
\newunicodechar{≥}{\ensuremath{\geq}}
\newunicodechar{≈}{\ensuremath{\approx}}
\newunicodechar{×}{\ensuremath{\times}}
\newunicodechar{·}{\textperiodcentered}
\newunicodechar{⁹}{\textsuperscript{9}}
\newunicodechar{§}{\S}
\usepackage{array}
\usepackage{booktabs}
\usepackage{tikz}
\usetikzlibrary{arrows.meta,positioning}

\definecolor{navy}{HTML}{16324A}
\definecolor{muted}{HTML}{555555}

\usetheme{default}
\setbeamertemplate{navigation symbols}{}
\setbeamercolor{background canvas}{bg=white}
\setbeamercolor{normal text}{fg=black}
\setbeamercolor{structure}{fg=navy}
\setbeamersize{text margin left=7mm,text margin right=7mm}
\setbeamertemplate{frametitle}{%
  \vspace{3mm}%
  {\large\bfseries\color{navy}\insertframetitle}\par\vspace{1mm}%
  {\color{navy}\hrule height 0.5pt}%
}
\setbeamertemplate{footline}{%
  \hbox to\paperwidth{\hskip7mm{\tiny\color{muted}@FOOTER@\quad\insertsection}\hfill
  {\tiny\color{muted}\insertframenumber{} / \inserttotalframenumber}\hskip7mm}\vskip1.6mm%
}
\setbeamertemplate{itemize item}{\color{black}\textbullet}
\setlength{\parindent}{0pt}
\newenvironment{tight}{%
  \setlength{\leftmargini}{3.6mm}%
  \begin{itemize}\setlength{\itemsep}{3pt}\setlength{\parskip}{0pt}\raggedright}{\end{itemize}}
\newcommand{\claim}[1]{{\scriptsize\color{muted}[#1]}}
\hypersetup{pdftitle={TEMIX Part 2 - Research Presentation},pdfauthor={@AUTHOR@}}
\begin{document}
"""


def tex_title():
    t = TITLE
    out = [r"\begin{frame}[t]", r"\vspace{7mm}",
           r"{\Large\bfseries\color{navy}%s\par}\vspace{1.5mm}" % tex(t["title"]),
           r"{\small %s\par}\vspace{1mm}" % tex(t["subtitle"]),
           r"{\footnotesize\color{muted}%s\par}\vspace{2mm}" % tex(t["author"]),
           r"{\color{navy}\hrule height 0.5pt}\vspace{3mm}"]
    for question, answer in t["q"]:
        out.append(r"{\footnotesize %s\par}\vspace{0.8mm}" % tex(question))
        out.append(r"{\footnotesize\itshape Short answer: %s\par}\vspace{2.5mm}" % tex(answer))
    out += [r"{\scriptsize\textbf{%s} %s\par}" % (tex(t["assume"][0]), tex(t["assume"][1])),
            r"\vfill{\scriptsize\color{muted}%s\par}" % tex(t["legend"]).replace("   ", r"\quad "),
            r"\vspace{1mm}", r"\end{frame}"]
    return "\n".join(out)


def build_tex():
    frames = [PREAMBLE.replace("@FOOTER@", tex(FOOTER)).replace("@AUTHOR@", AUTHOR)]
    section = None
    for number, slide in enumerate(SLIDES, 1):
        frames.append("\n%% ---- slide %d" % number)
        if slide.get("kind") == "title":
            frames.append(tex_title())
            continue
        if slide["section"] != section:
            section = slide["section"]
            frames.append(r"\section{%s}" % tex(section))
        out = [r"\begin{frame}[t]",
               r"\frametitle{%s}" % tex(slide["title"]),
               r"\vspace{1mm}"]
        out += [tex_row(r) for r in slide["rows"]]
        out += [r"\vskip0pt plus 1filll",
                r"\hrule height 0.4pt\vspace{1.5mm}{\footnotesize\bfseries %s\par}" % tex(slide["takeaway"]),
                r"\vspace{1.2mm}{\tiny\color{muted}%s\par}\vspace{0.3mm}" % tex(slide["source"]),
                r"\end{frame}"]
        frames.append("\n".join(out))
    frames.append("\n\\end{document}\n")
    TEX.write_text("\n".join(frames), encoding="utf-8")


def build_pdf():
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"-output-directory={tmp}", TEX.name]
        for _ in range(2):
            run = subprocess.run(cmd, cwd=TEX.parent, capture_output=True, text=True, errors="replace")
            if run.returncode:
                raise SystemExit(run.stdout[-3000:])
        log = (pathlib.Path(tmp) / f"{TEX.stem}.log").read_text(encoding="utf-8", errors="replace")
        for line in log.splitlines():
            if line.startswith("Overfull"):
                print("  ", line)
        shutil.copyfile(pathlib.Path(tmp) / f"{TEX.stem}.pdf", PDF)


# --------------------------------------------------------------------- PPTX
NAVY = RGBColor.from_string("16324A")
MUTED = RGBColor.from_string("555555")
BLACK = RGBColor.from_string("000000")
FONT = "Calibri"
NO_STYLE_TABLE = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"


def plain(text):
    return TOKEN.sub(lambda m: m.group(0).strip("*`"), text)


def lines_needed(text, width_in, size):
    per_line = max(8, int(width_in * 72 / (size * 0.48)))
    return max(1, math.ceil(len(plain(text)) / per_line))


def add_runs(paragraph, text, size, color, bold=False, italic=False):
    for piece in TOKEN.split(text):
        if not piece:
            continue
        run = paragraph.add_run()
        font = run.font
        font.name, font.size, font.bold, font.italic = FONT, Pt(size), bold, italic
        font.color.rgb = color
        if piece[0] == "[" and piece[1:-1] in TAGS:
            run.text = piece
            font.size, font.bold, font.color.rgb = Pt(max(10, size - 4)), False, MUTED
        elif piece.startswith("**"):
            run.text, font.bold = piece[2:-2], True
        elif piece.startswith("`"):
            run.text, font.name = piece[1:-1], "Consolas"
            font.size = Pt(size - 1)
        else:
            run.text = piece


def hanging_bullet(paragraph, size):
    """A real PowerPoint bullet with a hanging indent."""
    pPr = paragraph._p.get_or_add_pPr()
    pPr.set("marL", str(Inches(0.22)))
    pPr.set("indent", str(-Inches(0.22)))
    pPr.append(pPr.makeelement(qn("a:buSzPts"), {"val": str(size * 100)}))
    font = pPr.makeelement(qn("a:buFont"), {"typeface": FONT})
    char = pPr.makeelement(qn("a:buChar"), {"char": "•"})
    pPr.append(font)
    pPr.append(char)


def textbox(slide, x, y, w, h, paragraphs, size, color=BLACK, bold=False, italic=False, after=0,
            align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, bullet=False):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = Emu(0)
    for i, text in enumerate(paragraphs):
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        p.alignment = align
        p.space_after = Pt(after)
        if bullet:
            hanging_bullet(p, size)
        add_runs(p, text, size, color, bold, italic)
    return shape


def rule(slide, x1, y1, x2, y2, color=BLACK, width=0.75, arrow=False):
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    line.line.color.rgb = color
    line.line.width = Pt(width)
    if arrow:
        ln = line.line._get_or_add_ln()
        ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return line


def cell_borders(cell, top, bottom):
    """Horizontal rules only (booktabs). Widths in points; 0 means no line."""
    tcPr = cell._tc.get_or_add_tcPr()
    for index, (tag, width) in enumerate((("a:lnL", 0), ("a:lnR", 0), ("a:lnT", top), ("a:lnB", bottom))):
        line = tcPr.makeelement(qn(tag), {"w": str(Pt(width)), "cmpd": "sng"})
        if width:
            fill = line.makeelement(qn("a:solidFill"), {})
            fill.append(fill.makeelement(qn("a:srgbClr"), {"val": "000000"}))
            line.append(fill)
        else:
            line.append(line.makeelement(qn("a:noFill"), {}))
        tcPr.insert(index, line)


def pptx_table(slide, x, y, w, block, size):
    _, header, rows, widths, dense = block
    size = 15 if dense else size
    data = [header] + rows
    heights = []
    for r, row in enumerate(data):
        lines = max(lines_needed(cell, w * widths[c] - 0.16, size) for c, cell in enumerate(row))
        heights.append(lines * size * 1.2 / 72 + 0.14)
    frame = slide.shapes.add_table(len(data), len(header), Inches(x), Inches(y), Inches(w), Inches(sum(heights)))
    grid = frame.table
    grid.first_row = False
    grid.horz_banding = False
    grid._tbl.tblPr.find(qn("a:tableStyleId")).text = NO_STYLE_TABLE
    for c, share in enumerate(widths):
        grid.columns[c].width = Inches(w * share)
    last = len(data) - 1
    for r, row in enumerate(data):
        grid.rows[r].height = Inches(heights[r])
        for c, value in enumerate(row):
            cell = grid.cell(r, c)
            cell.fill.background()
            cell_borders(cell,
                         top=1.25 if r == 0 else (0.75 if r == 1 else 0),
                         bottom=0.75 if r == 0 else (1.25 if r == last else 0))
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            cell.text_frame.word_wrap = True
            add_runs(p, value, size, BLACK, bold=r == 0)
    return sum(heights)


def pptx_block(slide, block, x, y, w):
    kind = block[0]
    if kind == "head":
        textbox(slide, x, y, w, 0.3, [block[1]], 17, bold=True)
        return 0.42
    if kind == "list":
        size = 17
        total = sum(lines_needed(row, w - 0.25, size) * size * 1.2 / 72 + 8 / 72 for row in block[1])
        textbox(slide, x, y, w, total, block[1], size, after=8, bullet=True)
        return total + 0.12
    if kind == "para":
        size = 15
        height = lines_needed(block[1], w, size) * size * 1.2 / 72
        textbox(slide, x, y + 0.1, w, height, [block[1]], size)
        return height + 0.2
    if kind == "eq":
        textbox(slide, x, y + 0.12, w, 0.35, [block[2]], 16, align=PP_ALIGN.CENTER)
        return 0.55
    return pptx_table(slide, x, y, w, block, 16) + 0.22


def pptx_flow(slide, boxes, control, x, y, w):
    gap = 0.38
    width = (w - gap * (len(boxes) - 1)) / len(boxes)
    for i, (title, text) in enumerate(boxes):
        left = x + i * (width + gap)
        box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(y), Inches(width), Inches(1.3))
        box.fill.background()
        box.line.color.rgb = BLACK
        box.line.width = Pt(0.75)
        box.shadow.inherit = False
        textbox(slide, left + 0.12, y + 0.1, width - 0.24, 0.3, [title], 15, bold=True)
        textbox(slide, left + 0.12, y + 0.45, width - 0.24, 0.78, [text], 14)
        if i < len(boxes) - 1:
            rule(slide, left + width + 0.03, y + 0.65, left + width + gap - 0.03, y + 0.65, arrow=True)
    textbox(slide, x, y + 1.45, w, 0.55, [f"**{control[0]}:** {control[1]}"], 14)
    return 2.1


def pptx_row(slide, row, y):
    x, w = 0.6, 12.13
    if row[0] == "cols":
        used, left = [], x
        gutter = (1 - sum(c[0] for c in row[1])) * w / max(1, len(row[1]) - 1)
        for share, blocks in row[1]:
            top = y
            for block in blocks:
                top += pptx_block(slide, block, left, top, share * w)
            used.append(top - y)
            left += share * w + gutter
        return max(used)
    if row[0] == "flow":
        return pptx_flow(slide, row[1], row[2], x, y, w)
    return pptx_block(slide, row, x, y, w)


def pptx_footer(slide, number, section=""):
    textbox(slide, 0.6, 7.12, 9.0, 0.22, [f"{FOOTER}    {section}".rstrip()], 9, MUTED)
    textbox(slide, 11.73, 7.12, 1.0, 0.22, [f"{number} / {len(SLIDES)}"], 9, MUTED, align=PP_ALIGN.RIGHT)


def pptx_title(slide):
    t = TITLE
    textbox(slide, 0.8, 0.8, 11.7, 0.6, [t["title"]], 32, NAVY, bold=True)
    textbox(slide, 0.8, 1.55, 11.7, 0.35, [t["subtitle"]], 18)
    textbox(slide, 0.8, 2.0, 11.7, 0.3, [t["author"]], 14, MUTED)
    rule(slide, 0.8, 2.45, 12.53, 2.45, NAVY)
    y = 2.7
    for question, answer in t["q"]:
        textbox(slide, 0.8, y, 11.7, 0.3, [question], 16)
        textbox(slide, 0.8, y + 0.36, 11.7, 0.6, [f"Short answer: {answer}"], 16, italic=True)
        y += 1.1
    textbox(slide, 0.8, 5.05, 11.7, 0.8, [f"**{t['assume'][0]}** {t['assume'][1]}"], 14)
    textbox(slide, 0.8, 6.55, 11.7, 0.3, [t["legend"]], 13, MUTED)


def read_notes():
    text = NOTES.read_text(encoding="utf-8")
    sections = re.split(r"(?m)^## Slide (\d+) .*$", text)
    notes = {}
    for number, body in zip(sections[1::2], sections[2::2]):
        body = body.split("\n---")[0].strip()
        paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", body)]
        notes[int(number)] = "\n\n".join(p.replace("`", "").replace("**", "") for p in paragraphs)
    if sorted(notes) != list(range(1, len(SLIDES) + 1)):
        raise SystemExit(f"speaker notes must cover slides 1-{len(SLIDES)}, found {sorted(notes)}")
    return notes


def build_pptx():
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    deck.core_properties.author = AUTHOR
    deck.core_properties.title = "TEMIX Part 2 - Research Presentation"
    notes = read_notes()
    for number, spec in enumerate(SLIDES, 1):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        if spec.get("kind") == "title":
            pptx_title(slide)
        else:
            textbox(slide, 0.6, 0.45, 12.1, 0.5, [spec["title"]], 26, NAVY, bold=True)
            rule(slide, 0.6, 1.1, 12.73, 1.1, NAVY)
            y = 1.35
            for row in spec["rows"]:
                y += pptx_row(slide, row, y)
            if y > 6.15:
                print(f"   warning: slide {number} content estimated to reach {y:.2f} in")
            rule(slide, 0.6, 6.22, 12.73, 6.22)
            textbox(slide, 0.6, 6.34, 12.1, 0.4, [spec["takeaway"]], 17, bold=True)
            textbox(slide, 0.6, 6.82, 12.1, 0.22, [spec["source"]], 10, MUTED)
        pptx_footer(slide, number, spec.get("section", ""))
        slide.notes_slide.notes_text_frame.text = notes[number]
    deck.save(PPTX)


def main():
    build_tex()
    build_pdf()
    build_pptx()
    print(f"{len(SLIDES)} slides -> {PDF.name}, {PPTX.name}")


if __name__ == "__main__":
    main()
