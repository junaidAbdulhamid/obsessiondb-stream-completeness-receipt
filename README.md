# Stream Completeness Receipt (ObsessionDB-inspired)

An independent offline tool for reconciling one declared observation window per partition against synthetic events before running downstream warehouse analytics. Counts alone can look complete: a repeated offset or a conflicting payload token may inflate the row count while a required sequence position is absent.

ObsessionDB already provides a real-time warehouse and multiple ingestion routes, including a ClickHouse Kafka connector and chkit checkpoints. This is a complementary caller-side verification pattern, not a product integration or a claim its ingestion is defective.

## Run

Python 3.9+, standard library only. All inputs are fictional metadata; no ClickHouse server, SDK, agent, accounts, network connection or actual data.

```sh
python main.py demo.json  # exit 1 intentionally: HOLD
python -m unittest -v    # 9 tests
```

Expected demo: HOLD, 1/3 READY.

| Partition | Required unique offsets | Observed | Result |
|---|---:|---:|---|
| room-a | 4 | 3 | HOLD: offset 22 missing, one identical retry, one row beyond watermark |
| room-b | 3 | 3 | HOLD: two different event tokens at offset 11 |
| room-c | 2 | 2 | READY: both offsets observed, earlier row excluded |

Adding room-a offset 22 and removing the conflicting room-b observation yields READY. If an actual source cannot determine which conflicting event is authoritative, it would need review, not automatic deletion.

## Contract and limitations

- The expected intervals are **externally declared dense logical sequence ranges** (inclusive start/end); these must be supplied by a trusted upstream manifest, not inferred from observed min/max. The fixture does not represent raw Kafka offsets (which can legitimately have gaps).
- Each partition is unique; each observation has partition, nonnegative integer offset (up to signed 64-bit max), and an opaque event token. A caller must ensure the token represents the correct canonical identity/content; this prototype does not hash or inspect actual events.
- Duplicate in-window (offset, token) observations count as identical retries; different tokens at the same in-window offset are a conflict. Before-window and after-window rows are separately counted, not used to certify current coverage.
- READY requires every partition's declared interval to be fully observed with no conflicting offsets. It does not prove content correctness, source completeness, delivery durability, committed storage, causal order, or broker semantics.
- Missing intervals are compact; cost depends on observed offsets rather than interval width. The tests include an empty interval of size 2^63 without enumerating it.
- Duplicate JSON keys, unknown partitions, reversed/empty definitions and invalid input are rejected; exit 2 malformed/IO error, exit 1 review needed, exit 0 all partitions READY.

## Product grounding (verified December 27, 2026)

- [YC company and founder launch](https://www.ycombinator.com/companies/obsessiondb), Fall 2026, active five-person team; agent transcript/log/trace ingestion and real-time analytics.
- [Official docs](https://obsessiondb.com/docs), [integrations](https://obsessiondb.com/integrations), and [chkit ingestion](https://chkit.obsessiondb.com/ingestion/) describe existing ingestion routes and checkpoint progress.
- [Engineering article, September 16, 2026](https://obsessiondb.com/blog/clickhouse-scaling-setup) describes ingest/serve architecture; [October 21, 2026 changelog](https://obsessiondb.com/changelog) describes BYOC deployment.
- [YC jobs](https://www.ycombinator.com/companies/obsessiondb/jobs): zero posted jobs; no verified internship.
