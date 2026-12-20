# Daily sales contract · daily-v2

## Common output

UTF-8 CSV with a header, comma separator, LF line endings and empty optional values. A row is an observed calendar day for one product in one source scope. Current key and ascending sort order are `(date, product_id)`. A store-aware adapter must extend the key with store identity before combining locations. Never join unrelated catalogs by product code alone.

| Field | Type and requirement | Meaning |
| --- | --- | --- |
| date | Required ISO date | Local calendar day recorded by the seller. The source does not specify a time zone. No UTC conversion. |
| product_id | Required nonempty string | Case-sensitive product code. Preserve leading zeros. |
| store_id | Optional string | Store identifier when recorded. A customer's country cannot supply a store ID. |
| category | Optional string | Source product classification. A description alone does not establish one. |
| units_sold | Required nonnegative integer | Sum of retained gross units for the product day. No subtraction of returns. |
| price | Optional nonnegative decimal | Observed per-unit amount in the source currency, GBP for UCI. Present only when all retained lines have the same known price. Zero is distinct from unknown. |
| promotion | Optional boolean | Explicit promotion status, true or false. Do not infer this from price changes. |
| stock_available | Optional boolean | Explicit availability observation, true or false. Units on hand would require another field. |

UCI leaves store, category, promotion and stock availability empty. Explicit zero quantities remain zero. A missing day is unobserved, including days with only quarantined rows. Stockouts can hide demand. Sales are a censored proxy and cannot by themselves identify lost sales.

## UCI adapter rules

1. Read one line per record. Lowercase headers and remove spaces, underscores and hyphens. Reject missing required headers, ambiguous names, broken quoting, inconsistent field counts and malformed workbooks. A structural failure aborts processing without publishing a partial result.
2. Require InvoiceNo, InvoiceDate, StockCode and Quantity. UnitPrice may be absent. Trim outer whitespace and count changed accepted rows. Additional fields participate only in duplicate comparison. Record numbers start at one after the header.
3. Apply an optional exact stock-code filter across the entire history. Missing counts cover the selected lines, including rejected ones. Hash the entire trimmed source row with its normalized keys. Keep the first occurrence and quarantine subsequent exact matches. Real identical purchases may be indistinguishable without a line identifier. Distinct invoices or prices survive.
4. Parse ISO local dates or timestamps, US month/day/year plus 24-hour hours and minutes, or numeric Excel dates under the 1900 system for modern records. No interpolation. Quantity must be a signed or unsigned integer with at most nine digits, without a plus sign. Negative quantities and C-prefixed invoices are excluded as possible adjustments or cancellations. We do not guess the original sale.
5. Restrict invoice numbers to six digits and stock codes to five digits with an optional alphabetic suffix. Quarantine other formats as unsupported. This heuristic excludes fees such as POST and may exclude genuine products. A conforming code does not prove a retail purchase. Optional price uses decimal notation with up to ten whole and twelve fractional digits. Invalid supplied prices cause rejection. A missing price preserves the sale.
6. Aggregate accepted quantities, retaining a common known price only. Preserve the immutable source for reprocessing under a different policy. Never overwrite conflicting outputs.

## Quality report

- `original_rows = selected_rows + out_of_scope_rows`
- `selected_rows = accepted_rows + rejected_rows`
- `rejected_rows = duplicates + invalid_rows + excluded_rows`
- `processed_rows` counts distinct accepted product days. Merging lines into one day is aggregation, not a row rejection. The quarantine index records the first applicable reason per rejected line, in input order.
- `missing_input` covers the five mapped input columns. A missing price column counts as missing on each selected line and is flagged separately. Missing daily prices include ambiguous multiple-price days.
- Date range, product count and sales statistics describe observed output rows only. Store count is null. Internal gaps count calendar days strictly between consecutive observations of each product. They exclude days outside that product's observed range. All-rejected inputs produce a header-only CSV with null sales statistics. Review rejection counts even on a successful command.

## Temporal boundaries

The next phase must define the horizon and time boundaries before exploring training data. The invoice timestamp records an event. Actual ingestion or late-correction times are unknown. Treat a full day's aggregate as unavailable until that day closes and document any assumed reporting delay. Never use same-day realized prices or totals to forecast that day. Whole-file statistics and gap counts are audit outputs only. Do not select products by future activity, backfill from later dates or learn preprocessing on the holdout. Fit any future transformation independently inside each training window.

## Numeric XLSX cells

The reader interprets numeric Excel prices as binary64 and expands their shortest round-trip representation before validation and duplicate comparison. This handles scientific notation and serialization noise. Text cells and CSV literals retain the decimal rule above. The raw snapshot preserves original representations. See the [audit](phase-2-audit.md) for before and after counts.

`trimmed_accepted_rows` counts accepted records with any outer whitespace removed. `trimmed_accepted_fields` counts changes by recognized UCI field. A record can contribute to multiple field counts.
