# References — TEMIX Part 2

Authoritative external documentation cited by the 14-slide deck. All URLs were
resolved (HTTP 200) on 2026-12-18 and re-checked on 2026-12-21 before
submission.

## Databases and query engines

1. PostgreSQL — Table Partitioning (§5.13)
   https://www.postgresql.org/docs/current/ddl-partitioning.html
2. PostgreSQL — BRIN Indexes (§71.1)
   https://www.postgresql.org/docs/current/brin.html
3. PostgreSQL — COPY (§sql-copy)
   https://www.postgresql.org/docs/current/sql-copy.html
4. PostgreSQL — MERGE (§sql-merge)
   https://www.postgresql.org/docs/current/sql-merge.html
5. PostgreSQL — Multicolumn Indexes (§11.3)
   https://www.postgresql.org/docs/current/indexes-multicolumn.html
6. Microsoft Learn — Partitioned tables and indexes (SQL Server)
   https://learn.microsoft.com/en-us/sql/relational-databases/partitions/partitioned-tables-and-indexes
7. Microsoft Learn — Columnstore indexes: design guidance (SQL Server)
   https://learn.microsoft.com/en-us/sql/relational-databases/indexes/columnstore-indexes-design-guidance

## Lakehouse and storage formats

8. Apache Spark — Parquet Files (partition discovery)
   https://spark.apache.org/docs/latest/sql-data-sources-parquet.html
9. Apache Iceberg — Performance (scan planning)
   https://iceberg.apache.org/docs/latest/performance/
10. Apache Iceberg — Spark Writes (MERGE file rewrites)
    https://iceberg.apache.org/docs/latest/spark-writes/

## Cloud primitives

11. AWS DynamoDB — Working with Items (conditional writes)
    https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html
12. AWS DynamoDB — TransactWriteItems
    https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html
13. AWS S3 — Conditional writes (If-None-Match)
    https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html

## Crawling policy and protocols

14. RFC 9309 — Robots Exclusion Protocol
    https://www.rfc-editor.org/rfc/rfc9309.html
15. RFC 6585 — Additional HTTP Status Codes (429 Too Many Requests)
    https://www.rfc-editor.org/rfc/rfc6585.html
16. Sitemaps protocol
    https://www.sitemaps.org/protocol.html

## Own systems (read-only, not included here)

The evidence summary cites measurements from internal repositories built by the
candidate: a point-in-time market-data lakehouse, an AWS lake ingestion
pipeline, a SQL Server VN30 database, a news ingestion pipeline, a model-decay
validator and a reproducibility-packaging repository. Those repositories are
private and are not redistributed in this repository. The measurements taken
from them are recorded in `evidence/PART2_EVIDENCE_BASE_EN.md` and
`evidence/PART2_REVIEW_SUMMARY_VI.md`.

## Official brief

`candidate_brief/README_CANDIDATE.md` (Part 2 brief) and
`candidate_brief/README.md` (package overview).
