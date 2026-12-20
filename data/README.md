# Local data policy

This directory is ignored except for this guide. Keep original inputs immutable and separate from derived files. Record source, license, retrieval date, checksum, schema and regeneration steps before use. Prefer public, redistributable sources. Never commit private records. Use small reviewed synthetic test fixtures under tests when needed.

The [pipeline](../docs/data-pipeline.md) creates raw, processed and product sample directories on demand. Keep downloaded archives, manifests, extracts, quarantine indexes and reports local. The [data contract](../docs/data-contract.md) defines the observation grain and rejection policy.
