"""Build the Part 2 deck from one content spec.

Writes source/TEMIX_Part2_Slides.tex, compiles it to
presentation/TEMIX_Part2_Slides.pdf, and writes the editable
presentation/TEMIX_Part2_Slides.pptx with speaker notes taken from
supporting/TEMIX_Part2_Speaker_Notes.md.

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
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEX = ROOT / "source" / "TEMIX_Part2_Slides.tex"
PDF = ROOT / "presentation" / "TEMIX_Part2_Slides.pdf"
PPTX = ROOT / "presentation" / "TEMIX_Part2_Slides.pptx"
NOTES = ROOT / "supporting" / "TEMIX_Part2_Speaker_Notes.md"
FOOTER = "TEMIX · Part 2 · Billion-row tables and data acquisition"
AUTHOR = "Luong Minh Quan"

# Inline markup: [IMPL] [DEMO] [LIMIT] [SCALE] [ASSUME], **bold**, `code`.
TAGS = {"IMPL": "146B2E", "DEMO": "16324A", "LIMIT": "9D2B24", "SCALE": "16736B", "ASSUME": "7D5A0A"}
TOKEN = re.compile(r"(\[(?:IMPL|DEMO|LIMIT|SCALE|ASSUME)\]|\*\*.+?\*\*|`.+?`)")


# ------------------------------------------------------------------ content
def head(text):
    return ("head", text)


def items(*rows):
    return ("list", list(rows))


def table(header, rows, widths, dense=False):
    return ("table", header, rows, widths, dense)


def box(title, text):
    return ("box", title, text)


def cols(*columns):
    return ("cols", list(columns))


SLIDES = [
    {"kind": "title"},
    {
        "kicker": "EVIDENCE BASE",
        "title": "What I built, and what it measured",
        "rows": [table(
            ["System", "What I built", "What was measured"],
            [
                ["**VSEF lakehouse**", "Spark/Parquet market-data lake with point-in-time membership",
                 "11.8M rows in 403 files; 12.1M rows rebuilt in 121 s"],
                ["**VSEF decay ledger**", "SQLite exact-key ledger with composite-key upsert",
                 "19.9M rows cross-walked; 91/91 checks pass"],
                ["**VNFinLake**", "AWS S3 lake, DynamoDB leases and pointers, live collector",
                 "Provider→S3 P95 5.75 s (36,586 events); 12 writers → 1 winner in 10/10 rounds"],
                ["**MarketLab VN30**", "SQL Server 2025: 13 tables, guard triggers, procedures",
                 "27,317 inserted, 780 unchanged, 0 conflicts in 208 s"],
                ["**News pipeline**", "8 provider adapters, canonical schema, replay",
                 "2,825 raw → 2,810 canonical rows; 2 providers returned HTTP 403"],
                ["**H5 and ICUE gates**", "Locked reproducibility checks",
                 "33 tests pass; 21.1M rows scanned, 0 guard violations"],
            ],
            [0.18, 0.39, 0.43], dense=True,
        )],
        "takeaway": "No system here has processed a billion rows. Largest stored table: 11.8M rows; largest file: 19.9M rows.",
        "source": "Source artifacts for every figure: `evidence/PART2_EVIDENCE_BASE_EN.md`. All systems were read-only.",
    },
    {
        "kicker": "Q1 · ARCHITECTURE",
        "title": "Immutable partitions plus a small control plane",
        "rows": [
            ("flow", [
                ("Producers", "Exchanges, disclosures, archive pages, files"),
                ("Staged batch", "Parquet sorted by key; content hash = batch ID"),
                ("Immutable partitions", "Time × tenant, columnar; append, never edit"),
                ("Read copy", "Pruned scans; covering index for point lookups"),
            ], ("Control plane: the only mutable part",
                "lease and fence · version pointer · idempotency key · rate limits "
                "(VNFinLake: one DynamoDB transaction checks lease, fence, expiry and pointer)")),
            items(
                "[IMPL] Staged batches, conditional writes, fenced pointer swap, partitioned Parquet, covering indexes.",
                "[SCALE] Time-first partitioning at 1B, columnar read copy, partition drop, keyset pagination.",
                "[ASSUME] Index cost, planning time, compaction cadence and cost at 1B are not measured.",
            ),
        ],
        "takeaway": "Three things decide the design: mutation, partition metadata and the choice of key.",
        "source": "Spark Parquet partition discovery; Apache Iceberg; PostgreSQL §5.13; DynamoDB `TransactWriteItems`.",
    },
    {
        "kicker": "Q1 · INSERT",
        "title": "Insert: stage, sort, write once, make retries harmless",
        "rows": [cols(
            (0.49, [head("WHAT I BUILT"), items(
                "[DEMO] Lake rebuild: 18.1M rows read, 12.1M written in 121 s, 0 failed files.",
                "[IMPL] Stage to Parquet; reject bad rows before the table write.",
                "[DEMO] Batch ID = content hash, so a retried upload is a no-op.",
                "[DEMO] SQL backfill: 780 unchanged rows skipped, 0 conflicts.",
                "[LIMIT] An unfiltered upsert rewrites the whole table.",
            )]),
            (0.49, [head("AT 1 BILLION ROWS"), items(
                "[SCALE] Sort by tenant, time, entity; load one partition at a time.",
                "[SCALE] Use bulk paths (COPY, bulk insert), not single-row inserts.",
                "[SCALE] Build secondary indexes after the load.",
                "[ASSUME] Load rate at 1B is unknown: 121 s was a local rebuild, not a benchmark.",
            )]),
        )],
        "takeaway": "Trade-off: index during the load (every insert pays) or after it (reads wait).",
        "source": "`spark_ingest.py`; VNFinLake `live/archive.py`; MarketLab backfill report; lakehouse ingestion runs.",
    },
    {
        "kicker": "Q1 · UPDATE",
        "title": "Update: append the correction, then move a pointer",
        "rows": [cols(
            (0.49, [head("WHAT I BUILT"), items(
                "[IMPL] Versioned rows (SCD-2): a correction is a new validity interval.",
                "[DEMO] Atomic pointer swap: 10 rounds × 12 writers, one winner each; stale writers refused.",
                "[IMPL] Write-once records: a different value raises an error.",
                "[LIMIT] Lake publish deletes, then renames: not atomic, so a crash window exists.",
            )]),
            (0.49, [head("TWO PATHS AT 1 BILLION ROWS"), table(
                ["Path", "What it costs"],
                [
                    ["Append a delta file, compact, repoint", "Cheap writes; compaction must be scheduled and monitored"],
                    ["MERGE inside one partition", "Rewrites affected files; a row store adds vacuum debt"],
                ],
                [0.45, 0.55],
            )]),
        )],
        "takeaway": "Rare, auditable corrections: append and repoint. Frequent single-row updates: row store. Measure both.",
        "source": "PostgreSQL `MERGE` and §24.1; Apache Iceberg MERGE; VNFinLake `pipeline/state.py`, `pipeline/ledger.py`.",
    },
    {
        "kicker": "Q1 · DELETE",
        "title": "Delete: drop the partition, not the rows",
        "rows": [
            table(
                ["Mechanism", "Speed and cost", "Main risk"],
                [
                    ["**DROP / DETACH partition**", "Seconds per period; no vacuum", "Destructive if the boundary is wrong"],
                    ["**Bulk DELETE**", "A log record per row; dead tuples", "Vacuum debt; replicates to every copy"],
                    ["**Soft delete + TTL**", "Cheap write; space freed only at purge", "Every reader must filter"],
                ],
                [0.28, 0.36, 0.36],
            ),
            items(
                "[LIMIT] None of my systems drops partitions or bulk-deletes rows: this is a design, not a result.",
                "[SCALE] Start with 12–36 time partitions plus tenant; too many partitions slow planning.",
                "[SCALE] Erase-by-entity needs an entity index across raw, curated and backup copies.",
            ),
        ],
        "takeaway": "Retention is cheap when it follows the partition key. Erasure by entity is a separate design problem.",
        "source": "PostgreSQL §5.13 and §24.1; SQL Server partitioned tables and aligned indexes.",
    },
    {
        "kicker": "Q1 · QUERY",
        "title": "Query: read less data, and put the venue in the key",
        "rows": [cols(
            (0.49, [head("WHAT I BUILT"), items(
                "[IMPL] Partition pruning: one symbol-and-timeframe query reads 1 of 403 files.",
                "[IMPL] Covering indexes with `INCLUDE` columns in SQL Server.",
                "[DEMO] Columnar storage: 11.8M rows in 177 MiB, about 15.7 bytes per row.",
                "[DEMO] Venue in the key: 0 duplicates under (market, symbol, timeframe, time, source).",
            )]),
            (0.49, [head("AT 1 BILLION ROWS"), items(
                "[SCALE] Keyset pagination instead of a large `OFFSET`.",
                "[SCALE] BRIN index on time to skip block ranges.",
                "[SCALE] Columnar copy for scans; row store for point updates.",
                "[ASSUME] First to break: too many partitions, hot partitions, filters outside the partition path.",
            )]),
        )],
        "takeaway": "SCC is two different companies on two exchanges (1,023 shared dates, different prices).",
        "source": "PostgreSQL §11.3, §7.6, §71.1; Spark Parquet; lakehouse `ohlcv_current`.",
    },
    {
        "kicker": "Q1 · BOTTLENECKS AND TRADE-OFFS",
        "title": "What breaks first, and what I would measure",
        "rows": [
            table(
                ["Operation", "Breaks first", "Trade-off"],
                [
                    ["**Bulk insert**", "Index write amplification, WAL, statistics", "Index now or rebuild later"],
                    ["**Point read**", "Hot partition, random I/O, cache misses", "Row store or columnar"],
                    ["**Range scan**", "Full scans, planning time, memory", "Scan speed or cheap row updates"],
                    ["**Single-row update**", "Page splits, bloat, index churn", "Update in place or append and compact"],
                    ["**Bulk delete**", "WAL, vacuum, replicas, backup windows", "Partition drop, DELETE or TTL"],
                    ["**Erase by entity**", "No entity index across all copies", "Retention or compliance"],
                ],
                [0.20, 0.42, 0.38],
            ),
            box("Measure first (none measured at 1B)",
                "bulk-load rate · point-lookup P95 · range-scan time · one-partition rewrite · erase-by-entity time"),
        ],
        "takeaway": "A cluster buys scan throughput; it pays for point lookups and cross-entity updates.",
        "source": "Scenario: append-mostly, reads by entity and time, rare corrections, occasional erasure.",
    },
    {
        "kicker": "Q2 · WHAT ACTUALLY FAILS",
        "title": "Failures are data: classify every one",
        "rows": [
            table(
                ["Real acquisition", "Result"],
                [
                    ["**Price crawl:** 30 symbols, 90 attempts", "0 usable rows: 49 empty, 30 unmapped symbol, 11 HTTP 404"],
                    ["**News:** 8 provider adapters", "3 returned data → 2,810 canonical rows; SET and Bursa returned HTTP 403"],
                    ["**Three live news runs**", "3,049 / 3,049 / 2,810: one temporary IDX failure removed 239 rows, and was flagged"],
                    ["**Replay from the raw snapshot**", "Same 2,810 rows and same hash, with 0 network calls"],
                ],
                [0.32, 0.68],
            ),
            items(
                "[IMPL] Nine status codes: empty, rate-limited, blocked, unmapped and unavailable are different problems.",
                "[IMPL] A network smoke test runs before a provider is blamed.",
            ),
        ],
        "takeaway": "A live count describes the source at that minute; the transform must give the same result every time.",
        "source": "EOD crawl report; news v1.1 provider report, manifest and capability matrix.",
    },
    {
        "kicker": "Q2 · RELIABILITY",
        "title": "Rate limits and recovery: pace centrally, state the loss window",
        "rows": [cols(
            (0.55, [head("WHAT I BUILT"), items(
                "[IMPL] 180 requests/min with jitter; exponential backoff on 429, 5xx and timeouts.",
                "[DEMO] A local limiter is bypassed by a second process, so the limit lives in DynamoDB (10.1 s per source).",
                "[DEMO] Disconnect test: recovered in 111 s with 0 duplicates; missed events were not measured.",
                "[LIMIT] Journal on temporary storage; 18 alarms with no confirmed subscriber; restore drill in one region.",
            )]),
            (0.43, [head("AT SCALE"), items(
                "[SCALE] One queue per host with bounded concurrency.",
                "[SCALE] Circuit breaker on repeated 429/5xx; slow down, do not add workers.",
                "[SCALE] Durable journal before any zero-loss claim.",
            )]),
        )],
        "takeaway": "Never rotate identities, keys or IP addresses to get around a quota.",
        "source": "RFC 6585 (429, `Retry-After`); `rate_limit.py`; VNFinLake acceptance report and hardening evidence.",
    },
    {
        "kicker": "Q2 · SCHEMA CHANGE",
        "title": "Changing sources: one schema, one adapter each",
        "rows": [cols(
            (0.49, [head("WHAT I BUILT"), items(
                "[IMPL] Capability matrix per provider: time precision, filters, paging, login, licence.",
                "[IMPL] Never invent data: a date-only record gets no clock time.",
                "[IMPL] Raw payload and pipeline version kept with every row.",
                "[DEMO] Schema, unit or adjustment drift stops the pipeline.",
            )]),
            (0.49, [head("AT SCALE"), items(
                "[SCALE] Contract test per adapter against a saved sample; fail the build, not the load.",
                "[SCALE] After a parser change, re-derive from raw and inspect the difference.",
                "[SCALE] Quarantine unparsed pages; a null never becomes zero.",
                "[SCALE] Schema registry: an unannounced column raises an alert.",
            )]),
        )],
        "takeaway": "PSE EDGE “volume” is traded value, not shares: 39,967 rows stayed NULL instead of being faked.",
        "source": "`spark_schema.py`; `final_data_verification.json`; `PROVIDER_CAPABILITY_MATRIX.csv`.",
    },
    {
        "kicker": "Q2 · DEDUPLICATION AND IDENTITY",
        "title": "Reprints are not proof, and a ticker is not an identity",
        "rows": [cols(
            (0.52, [head("DEDUPLICATION"), items(
                "[IMPL] Deterministic ID from security, source, URL, publication time and headline.",
                "[DEMO] 2,825 → 2,810: 15 duplicates removed; 1,019 repeated headlines flagged, not deleted.",
                "[IMPL] Same wire, author or headline similarity ≥ 0.92 counts as one origin.",
                "[DEMO] 0 of 40 events passed the two-independent-source rule, so none was promoted.",
            )]),
            (0.46, [head("ENTITY RESOLUTION"), items(
                "[DEMO] `SCC` is Semirara (PSEi) and Siam Cement (SET50).",
                "[IMPL] Ticker plus exchange alone stays `UNRESOLVED`.",
                "[SCALE] Alias table with validity dates and provenance.",
                "[SCALE] Anything not proven goes to a review queue.",
            )]),
        )],
        "takeaway": "If identity or independence cannot be proven, do not merge and do not count it.",
        "source": "News pipeline v1–v1.6 audits; point-in-time entity candidates; full ASEAN price lake.",
    },
    {
        "kicker": "Q2 · ACCESS, COMPLIANCE, RECOVERY",
        "title": "Permission first, then bytes you can prove",
        "rows": [cols(
            (0.49, [head("ACCESS"), items(
                "[DEMO] HTTP 403 is a stop: no login, CAPTCHA or paywall bypass.",
                "[IMPL] Keep metadata and hashes, not article bodies.",
                "[IMPL] Licence status is recorded per source.",
                "[LIMIT] `robots.txt` was checked by hand for one site; the check is not automated.",
            )]),
            (0.49, [head("RECOVERY"), items(
                "[IMPL] Raw files are named by content hash and verified on write and readback.",
                "[IMPL] A resumed crawl fetches only what is missing.",
                "[DEMO] Offline replay gives identical rows and hash.",
                "[IMPL] Failed runs are kept, never deleted.",
            )]),
        )],
        "takeaway": "Permission comes from the source’s terms; robots.txt is not access authorisation (RFC 9309).",
        "source": "News v1.6 audit; VNFinLake `live/archive.py`; `asean_eod_crawler.py`.",
    },
    {
        "kicker": "CLOSE · SOURCES · AI USE",
        "title": "Six rules, and what I would not build",
        "rows": [
            cols(
                (0.52, [head("SIX RULES"), items(
                    "**1.** Keep raw data immutable and hashed.",
                    "**2.** Key = market, entity, time, source.",
                    "**3.** Partition by time; prune by path.",
                    "**4.** Append corrections; publish by pointer.",
                    "**5.** Classify every failure.",
                    "**6.** Measure before choosing the engine.",
                )]),
                (0.46, [head("WHAT I WOULD NOT BUILD"), items(
                    "One mutable table for both point updates and billion-row scans.",
                    "A crawler that rotates identities to beat a quota.",
                    "A deduplicator that deletes its own evidence.",
                    "A “latest” flag that every reader must remember to filter.",
                )]),
            ),
            box("AI use",
                "OpenAI Codex and Hermes Agent (DeepSeek) assisted with code, documentation and drafting these slides; "
                "Anthropic Claude Code with the final audit, editing and layout. I directed the research, checked the "
                "work and take full responsibility."),
        ],
        "takeaway": "Thank you. Questions welcome.",
        "source": "PostgreSQL, SQL Server, Spark, Iceberg, AWS S3 and DynamoDB documentation; RFC 9309, RFC 6585. Links: `references/REFERENCES.md`.",
    },
]

TITLE = {
    "kicker": "TEMIX · PART 2 · RESEARCH AND PRESENT",
    "title": "A billion rows, and a web that does not cooperate",
    "subtitle": "Large tables and web data collection, answered with systems I built and measured",
    "author": f"**{AUTHOR}** · Independent researcher, Hanoi",
    "q": [
        ("Q1 · A table holds 1 billion records. How do you insert, update, delete and query it, and what breaks?",
         "Partition by time. Append instead of editing. Drop partitions instead of deleting rows. "
         "Measure before choosing the engine."),
        ("Q2 · What makes data crawling and scraping hard, and how would you resolve it?",
         "Classify every failure. Pace requests centrally. Keep the raw data. Stop when access is refused."),
    ],
    "assume": ("Workload assumed for Q1",
               "Append-mostly fact table, 1B rows × 100–300 B = 100–300 GB raw. Key: market, entity, event time, "
               "source. Reads by entity and time; daily batch inserts, exactly once; rare corrections and erasures; "
               "one primary store plus a columnar read copy."),
    "legend": "[IMPL] code exists   [DEMO] a run proves it   [LIMIT] breaks at scale   "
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
            parts.append("\\claim{%s}{%s}" % (piece[1:-1].lower() + "c", piece[1:-1]))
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
        return r"{\footnotesize\bfseries\color{teal}%s}\par\vspace{1mm}" % tex(block[1])
    if kind == "list":
        body = "\n".join(r"\item " + tex(row) for row in block[1])
        return "{\\footnotesize\\begin{tight}\n%s\n\\end{tight}}" % body
    if kind == "box":
        return ("\\vspace{1.5mm}\\begin{notebox}\n{\\footnotesize\\textbf{\\color{navy}%s:} %s\\par}\n\\end{notebox}"
                % (tex(block[1]), tex(block[2])))
    _, header, rows, widths, dense = block
    spec = "".join(r">{\raggedright\arraybackslash}p{\dimexpr %.3f\linewidth-2\tabcolsep\relax}" % w for w in widths)
    lines = [(r"{\scriptsize" if dense else r"{\footnotesize") + r"\setlength{\tabcolsep}{3pt}\renewcommand{\arraystretch}{1.35}",
             r"\begin{tabular}{@{}%s@{}}" % spec,
             r"\rowcolor{navy}" + " & ".join(r"\head{%s}" % tex(h) for h in header) + r" \\"]
    for i, row in enumerate(rows):
        shade = r"\rowcolor{rowalt}" if i % 2 else ""
        lines.append(shade + " & ".join(tex(c) for c in row) + r" \\")
    lines.append(r"\bottomrule\end{tabular}\par}\vspace{2mm}")
    return "\n".join(lines)


def tex_flow(boxes, control):
    out = [r"\begin{tikzpicture}[font=\scriptsize,>=Stealth]"]
    for i, (title, text) in enumerate(boxes):
        where = "" if i == 0 else ",right=4.2mm of b%d" % (i - 1)
        fill = "pale" if i == 2 else "white"
        out.append(r"\node[draw=navy!45,fill=%s,rounded corners=1.5pt,text width=31mm,align=left,"
                   r"minimum height=17mm%s] (b%d) {\textbf{\color{navy}%s}\\[1pt]%s};"
                   % (fill, where, i, tex(title), tex(text)))
        if i:
            out.append(r"\draw[->,color=teal,line width=0.8pt] (b%d) -- (b%d);" % (i - 1, i))
    out.append(r"\end{tikzpicture}\par\vspace{2mm}")
    out.append("\\begin{notebox}[colframe=teal]\n{\\scriptsize\\textbf{\\color{teal}%s.} %s\\par}\n\\end{notebox}"
               "\\vspace{1.5mm}" % (tex(control[0]), tex(control[1])))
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
\documentclass[aspectratio=169,10pt,table]{beamer}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage{newunicodechar}
\newunicodechar{≥}{\ensuremath{\geq}}
\newunicodechar{×}{\ensuremath{\times}}
\newunicodechar{·}{\textperiodcentered}
\newunicodechar{→}{\ensuremath{\rightarrow}}
\newunicodechar{§}{\S}
\usepackage{array}
\usepackage{booktabs}
\usepackage{tcolorbox}
\usepackage{tikz}
\usetikzlibrary{arrows.meta,positioning}

\definecolor{navy}{HTML}{16324A}
\definecolor{teal}{HTML}{16736B}
\definecolor{muted}{HTML}{526575}
\definecolor{ink}{HTML}{1C2B38}
\definecolor{rule}{HTML}{C3D0DA}
\definecolor{pale}{HTML}{EEF4F8}
\definecolor{rowalt}{HTML}{F6F9FB}
\definecolor{implc}{HTML}{146B2E}
\definecolor{democ}{HTML}{16324A}
\definecolor{limitc}{HTML}{9D2B24}
\definecolor{scalec}{HTML}{16736B}
\definecolor{assumec}{HTML}{7D5A0A}

\useoutertheme{default}
\setbeamertemplate{navigation symbols}{}
\setbeamercolor{background canvas}{bg=white}
\setbeamercolor{normal text}{fg=ink}
\setbeamersize{text margin left=6mm,text margin right=6mm}
\setbeamertemplate{frametitle}{%
  \vspace{2.2mm}%
  {\scriptsize\bfseries\color{teal}\insertframesubtitle}\par\vspace{0.6mm}%
  {\large\bfseries\color{navy}\insertframetitle}\par\vspace{0.8mm}%
  {\color{rule}\hrule height 0.4pt}%
}
\setbeamertemplate{footline}{%
  \hbox to\paperwidth{\hskip6mm{\tiny\color{muted}@FOOTER@}\hfill
  {\tiny\color{muted}\insertframenumber{} / \inserttotalframenumber}\hskip6mm}\vskip1.6mm%
}
\setbeamertemplate{itemize item}{\color{teal}\raisebox{0.15ex}{\tiny$\blacksquare$}}
\setlength{\parindent}{0pt}
\setlength{\aboverulesep}{0pt}
\setlength{\belowrulesep}{0pt}
\newenvironment{tight}{%
  \setlength{\leftmargini}{3.6mm}%
  \begin{itemize}\setlength{\itemsep}{3pt}\setlength{\parskip}{0pt}\raggedright}{\end{itemize}}
\newcommand{\head}[1]{\leavevmode\color{white}\textbf{#1}}
\newcommand{\claim}[2]{{\tiny\bfseries\color{#1}#2}}
\newtcolorbox{notebox}[1][]{colback=pale,colframe=navy,boxrule=0pt,arc=0pt,
  left=4pt,right=4pt,top=2.6pt,bottom=2.6pt,boxsep=0.5pt,
  leftrule=1.8pt,toprule=0pt,bottomrule=0pt,rightrule=0pt,#1}
\hypersetup{pdftitle={TEMIX Part 2 - Research Presentation},pdfauthor={@AUTHOR@}}
\begin{document}
"""


def tex_title():
    t = TITLE
    out = [r"\begin{frame}[t]", r"\vspace{3mm}",
           r"{\scriptsize\bfseries\color{teal}%s}\par\vspace{2mm}" % tex(t["kicker"]),
           r"{\LARGE\bfseries\color{navy}%s\par}\vspace{1mm}" % tex(t["title"]),
           r"{\footnotesize\color{muted}%s\par}\vspace{1mm}" % tex(t["subtitle"]),
           r"{\scriptsize\color{navy}%s\par}\vspace{3mm}" % tex(t["author"]),
           r"\begin{columns}[T,onlytextwidth]"]
    for question, answer in t["q"]:
        out += [r"\begin{column}{0.488\linewidth}",
                r"\begin{notebox}[colframe=teal,height=24mm]",
                r"{\scriptsize\color{muted}%s\par}\vspace{1.2mm}" % tex(question),
                r"{\footnotesize\bfseries\color{navy}%s\par}" % tex(answer),
                r"\end{notebox}", r"\end{column}"]
    out += [r"\end{columns}", r"\vfill",
            r"{\scriptsize\textbf{\color{navy}%s:} %s\par}" % (tex(t["assume"][0]), tex(t["assume"][1])),
            r"\vspace{2mm}{\tiny %s\par}" % tex(t["legend"]).replace("   ", r"\quad "),
            r"\vspace{1mm}", r"\end{frame}"]
    return "\n".join(out)


def build_tex():
    frames = [PREAMBLE.replace("@FOOTER@", tex(FOOTER)).replace("@AUTHOR@", AUTHOR)]
    for number, slide in enumerate(SLIDES, 1):
        frames.append("\n%% ---- slide %d" % number)
        if slide.get("kind") == "title":
            frames.append(tex_title())
            continue
        out = [r"\begin{frame}[t]",
               r"\frametitle{%s}" % tex(slide["title"]),
               r"\framesubtitle{%s}" % tex(slide["kicker"]),
               r"\vspace{1mm}"]
        out += [tex_row(r) for r in slide["rows"]]
        out += [r"\vskip0pt plus 1filll",
                "\\begin{notebox}[colback=navy]\n{\\footnotesize\\bfseries\\color{white}%s\\par}\n\\end{notebox}"
                % tex(slide["takeaway"]),
                r"\vspace{0.8mm}{\tiny\color{muted}%s\par}\vspace{0.3mm}" % tex(slide["source"]),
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
def rgb(value):
    return RGBColor.from_string(value)


NAVY, TEAL, MUTED, INK = rgb("16324A"), rgb("16736B"), rgb("526575"), rgb("1C2B38")
RULE, PALE, ROWALT, WHITE = rgb("C3D0DA"), rgb("EEF4F8"), rgb("F6F9FB"), rgb("FFFFFF")


def plain(text):
    return TOKEN.sub(lambda m: m.group(0).strip("[]*`"), text)


def lines_needed(text, width_in, size):
    per_line = max(8, int(width_in * 72 / (size * 0.50)))
    return max(1, math.ceil(len(plain(text)) / per_line))


def add_runs(paragraph, text, size, color, bold=False):
    for piece in TOKEN.split(text):
        if not piece:
            continue
        run = paragraph.add_run()
        font = run.font
        font.name, font.size, font.bold = "Segoe UI", Pt(size), bold
        font.color.rgb = color
        if piece[0] == "[" and piece[1:-1] in TAGS:
            run.text = piece[1:-1]
            font.size, font.bold = Pt(max(10, size - 4)), True
            if color != WHITE:
                font.color.rgb = rgb(TAGS[piece[1:-1]])
        elif piece.startswith("**"):
            run.text, font.bold = piece[2:-2], True
        elif piece.startswith("`"):
            run.text, font.name = piece[1:-1], "Consolas"
        else:
            run.text = piece


def textbox(slide, x, y, w, h, paragraphs, size, color=INK, bold=False, after=0,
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
            run = p.add_run()
            run.text = "▪  "
            run.font.name, run.font.size = "Segoe UI", Pt(size - 3)
            run.font.color.rgb = TEAL
        add_runs(p, text, size, color, bold)
    return shape


def rect(slide, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE):
    item = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    item.fill.solid()
    item.fill.fore_color.rgb = fill
    if line is None:
        item.line.fill.background()
    else:
        item.line.color.rgb = line
    item.shadow.inherit = False
    return item


def pptx_table(slide, x, y, w, block, size):
    _, header, rows, widths, dense = block
    size = 15 if dense else size
    data = [header] + rows
    heights = []
    for r, row in enumerate(data):
        lines = max(lines_needed(cell, w * widths[c] - 0.16, size) for c, cell in enumerate(row))
        heights.append(lines * size * 1.2 / 72 + (0.16 if r else 0.14))
    frame = slide.shapes.add_table(len(data), len(header), Inches(x), Inches(y), Inches(w), Inches(sum(heights)))
    grid = frame.table
    grid.first_row = False
    grid.horz_banding = False
    for c, share in enumerate(widths):
        grid.columns[c].width = Inches(w * share)
    for r, row in enumerate(data):
        grid.rows[r].height = Inches(heights[r])
        for c, value in enumerate(row):
            cell = grid.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r == 0 else (ROWALT if r % 2 == 0 else WHITE)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.05)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            cell.text_frame.word_wrap = True
            add_runs(p, value, size, WHITE if r == 0 else INK, bold=r == 0)
    rect(slide, x, y + sum(heights), w, 0.015, NAVY)
    return sum(heights)


def pptx_block(slide, block, x, y, w):
    kind = block[0]
    if kind == "head":
        textbox(slide, x, y, w, 0.3, [block[1]], 15, TEAL, bold=True)
        return 0.42
    if kind == "list":
        size = 18
        total = sum(lines_needed(row, w - 0.25, size) * size * 1.2 / 72 + 10 / 72 for row in block[1])
        textbox(slide, x, y, w, total, block[1], size, after=10, bullet=True)
        return total + 0.12
    if kind == "box":
        text = f"**{block[1]}:** {block[2]}"
        height = lines_needed(text, w - 0.4, 15) * 15 * 1.2 / 72 + 0.28
        rect(slide, x, y + 0.08, w, height, PALE)
        textbox(slide, x + 0.2, y + 0.2, w - 0.4, height - 0.24, [text], 15)
        return height + 0.16
    return pptx_table(slide, x, y, w, block, 16 if w < 8 or len(block[2]) > 4 else 17) + 0.22


def pptx_flow(slide, boxes, control, x, y, w):
    gap = 0.32
    width = (w - gap * (len(boxes) - 1)) / len(boxes)
    for i, (title, text) in enumerate(boxes):
        left = x + i * (width + gap)
        rect(slide, left, y, width, 1.35, PALE if i == 2 else WHITE, line=RULE)
        textbox(slide, left + 0.12, y + 0.1, width - 0.24, 0.3, [title], 15, NAVY, bold=True)
        textbox(slide, left + 0.12, y + 0.47, width - 0.24, 0.8, [text], 14)
        if i < len(boxes) - 1:
            rect(slide, left + width + 0.05, y + 0.57, gap - 0.1, 0.2, TEAL, shape=MSO_SHAPE.RIGHT_ARROW)
    text = f"**{control[0]}.** {control[1]}"
    rect(slide, x, y + 1.52, w, 0.72, PALE)
    rect(slide, x, y + 1.52, 0.07, 0.72, TEAL)
    textbox(slide, x + 0.22, y + 1.6, w - 0.4, 0.58, [text], 14, anchor=MSO_ANCHOR.MIDDLE)
    return 2.45


def pptx_row(slide, row, y):
    x, w = 0.55, 12.23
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


def pptx_footer(slide, number):
    textbox(slide, 0.55, 7.12, 9.0, 0.22, [FOOTER], 9, MUTED)
    textbox(slide, 11.78, 7.12, 1.0, 0.22, [f"{number} / {len(SLIDES)}"], 9, MUTED, align=PP_ALIGN.RIGHT)


def pptx_title(slide):
    t = TITLE
    rect(slide, 0, 0, 13.333, 0.09, NAVY)
    textbox(slide, 0.75, 0.55, 11.8, 0.3, [t["kicker"]], 13, TEAL, bold=True)
    textbox(slide, 0.75, 1.0, 11.8, 0.7, [t["title"]], 36, NAVY, bold=True)
    textbox(slide, 0.75, 1.8, 11.8, 0.4, [t["subtitle"]], 18, MUTED)
    textbox(slide, 0.75, 2.3, 11.8, 0.3, [t["author"]], 14, NAVY)
    for i, (question, answer) in enumerate(t["q"]):
        left = 0.75 + i * 5.98
        rect(slide, left, 2.85, 5.82, 2.2, PALE)
        rect(slide, left, 2.85, 0.07, 2.2, TEAL)
        textbox(slide, left + 0.25, 3.0, 5.4, 0.7, [question], 14, MUTED)
        textbox(slide, left + 0.25, 3.82, 5.4, 1.15, [answer], 18, NAVY, bold=True)
    textbox(slide, 0.75, 5.35, 11.8, 0.8, [f"**{t['assume'][0]}:** {t['assume'][1]}"], 15)
    textbox(slide, 0.75, 6.4, 11.8, 0.3, [t["legend"]], 13, MUTED)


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
            rect(slide, 0, 0, 13.333, 0.09, NAVY)
            textbox(slide, 0.55, 0.3, 12.2, 0.28, [spec["kicker"]], 12, TEAL, bold=True)
            textbox(slide, 0.55, 0.62, 12.2, 0.55, [spec["title"]], 28, NAVY, bold=True)
            rect(slide, 0.55, 1.3, 12.23, 0.012, RULE)
            y = 1.55
            for row in spec["rows"]:
                y += pptx_row(slide, row, y)
            if y > 6.15:
                print(f"   warning: slide {number} content estimated to reach {y:.2f} in")
            rect(slide, 0.55, 6.18, 12.23, 0.56, NAVY)
            textbox(slide, 0.75, 6.2, 11.9, 0.52, [spec["takeaway"]], 17, WHITE, bold=True,
                    anchor=MSO_ANCHOR.MIDDLE)
            textbox(slide, 0.55, 6.82, 12.2, 0.22, [spec["source"]], 10, MUTED)
        pptx_footer(slide, number)
        slide.notes_slide.notes_text_frame.text = notes[number]
    deck.save(PPTX)


def main():
    build_tex()
    build_pdf()
    build_pptx()
    print(f"{len(SLIDES)} slides -> {PDF.name}, {PPTX.name}")


if __name__ == "__main__":
    main()
