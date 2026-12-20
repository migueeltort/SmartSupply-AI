# Reproducing the sales pipeline

Start at the repository root with the [development environment](../README.md#getting-started) active. The commands require Python 3.12 and no database service. Run `python -m smartsupply --help` for the available operations.

## Acquire one snapshot

Choose one method. The first requires network access. The [source and license](datasets.md) are public. Download is explicit and uses a fixed HTTPS endpoint.

```sh
snapshot=$(python -m smartsupply import --download)
```

Alternatively use the Download button on [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail) or run the following in a POSIX shell. Keep the path private.

```sh
folder=$(mktemp -d)
curl --fail --location --retry 2 'https://archive.ics.uci.edu/static/public/352/online+retail.zip' -o "$folder/retail.zip"
unzip -t "$folder/retail.zip"
checksum=$(shasum -a 256 "$folder/retail.zip" | cut -d ' ' -f 1)
snapshot=$(python -m smartsupply import --file "$folder/retail.zip" --sha256 "$checksum")
```

A locally computed checksum verifies copying. To enforce a specific release, compare with a trusted previously recorded hash. No upstream checksum is asserted. Keep the original ZIP to reproduce its exact byte identity. An extracted workbook has a different hash. Local inputs can also be the original XLSX or a UTF-8 CSV following the [adapter rules](data-contract.md).

## Audit and process

```sh
python -m smartsupply validate "$snapshot"
python -m smartsupply process "$snapshot"
python -m smartsupply report "$snapshot"
python -m smartsupply process "$snapshot" --product 85123A
python -m smartsupply report "$snapshot" --product 85123A
```

The commands above were exercised with a [published invoice excerpt](datasets.md#scope-of-verification). To exercise all three input formats and the download adapter offline, use the synthetic tests. The download test replaces the network response in memory.

```sh
python -m pytest -q tests/test_data.py tests/test_cli.py
```

## Execution and storage

1. **Import** copies the bytes, checks any requested SHA-256, verifies the header and first row, and stages the snapshot before renaming it. It prints only the digest on success. A repeat import rechecks the bytes and keeps the first manifest. The manifest records the original basename or URL, adapter reference, method, size and first import time in UTC. For local derivatives keep their citation and editing history next to the original. The adapter reference alone cannot establish provenance.
2. **Validate** verifies the raw hash, reads all lines and computes the quality report in a temporary directory. This is a full pass. **Process** performs the same audit and publishes the result. Calling validate first is optional. Structural errors return a nonzero exit code. Inspect the quarantine before accepting a dataset.
3. **Report** verifies source and output CSV hashes against the manifest and report before displaying JSON. Checksums detect changes relative to trusted metadata. They are not signatures.
4. Use `--root PATH` before the command to isolate runs. The default root is `data/`. Each product scope has a separate directory keyed by hexadecimal ASCII to preserve case on macOS. A rerun compares all three regenerated outputs byte for byte and refuses to replace conflicting files. For an intentional policy change, increment the schema version or use a new root.

```text
data/
  raw/<sha256>/source.{zip,xlsx,csv}
  raw/<sha256>/manifest.json
  processed/daily-v2/<sha256>/{sales.csv,quarantine.csv,quality.json}
  samples/daily-v2/<sha256>/<hex-product>/{sales.csv,quarantine.csv,quality.json}
```

## Laptop constraints and trade-offs

The reader is specific to the UCI single-sheet workbook. It rejects XML document types, formulas, error cells, extra worksheets and the 1904 date system. Input is capped at 256 MiB, nested workbooks at 64 MiB and declared workbook expansion at 800 MiB. Keep inputs trusted. The nested compressed workbook and shared strings consume memory. Worksheet XML is streamed in 64 KiB chunks. CSV is read record by record. SQLite uses disk-backed temporary tables, a roughly 16 MiB page cache target and ordered queries for grouping, gaps and output. These are configuration values, not measured process memory limits. Reserve space for temporary files. Filtering a product reduces database work but still scans the source.

CSV keeps the artifact readable and testable using Python alone. It requires the explicit contract to preserve types. Parquet would offer typed columns, compression and projection for repeated analytical scans. Evaluate a partitioned writer when data volume justifies another dependency. This phase uses standard library streaming and SQLite instead of materializing a DataFrame. Future sources can replace the reader and normalization rules while preserving the daily contract.
