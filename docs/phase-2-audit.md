# Phase 2 audit of PR 1

Source: [Chen, D. (2015), Online Retail, CC BY 4.0](datasets.md). The same ZIP was processed at commit `5860cab` and with the numeric XLSX fix. Keep both local output directories. Never mix daily-v1 results with daily-v2.

```sh
id=f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b
python -m smartsupply process "$id"
python -m smartsupply report "$id"
```

| Measure | daily-v1 | daily-v2 |
| --- | ---: | ---: |
| Input lines | 541909 | 541909 |
| Accepted | 474121 | 523660 |
| Rejected | 67788 | 18249 |
| Invalid price | 49539 | 0 |
| Duplicates | 5268 | 5268 |
| Cancellation or negative | 10587 | 10587 |
| Unsupported stock code | 2391 | 2391 |
| Unsupported invoice | 3 | 3 |
| Accepted with whitespace trimmed | 99139 | 110640 |
| Product days | 253571 | 275982 |
| Products | 3829 | 3919 |
| Gross units | 5070546 | 5629298 |
| Maximum units | 80995 | 80995 |
| Observed zero days | 0 | 0 |
| Internal unobserved days | 781107 | 797582 |
| Unknown daily prices | 47006 | 54897 |

## Cross-check and bias

A separate local audit used ElementTree iterparse to read worksheet cells and shared strings directly from the ZIP, without calling the application reader. No third-party Excel engine was available. With the original quarantine as a reference, all previously rejected prices were within 1e-10 GBP of a three-decimal value. The old parser rejected 49,532 numeric literals with 15–17 fractional digits and seven scientific literals. For example, 12,547 rejected lines contained 2.5499999999999998. The numeric XLSX adapter now uses the shortest decimal that round-trips to the same binary64 number. It does not impose a two-decimal currency rule. CSV text remains subject to its original contract.

Rebuilding daily sums and unique prices separately from the original accepted lines plus the price rejects matched every v2 output key, unit count and price. The independent comparison used Decimal to three places only after checking that tolerance for each participating price. All other quarantine record numbers and reasons matched. SHA-256 of sales.csv is `dc9eb327208cf5d2d7711c75361e6bd76b55478723053d6920ce4386d7965899`.

All whitespace changes among accepted lines were in Description. All 5,268 duplicate rejections had an earlier identical eight-field source row even before trimming. Keep first occurrence as a documented assumption. There is no source line ID to prove which are accidental. Keeping every otherwise eligible repeat would add 5,226 lines and 15,722 units across 4,734 product days, increasing the total to 5,645,020. The other 42 would still fail other filters. Distinct invoices are preserved.

## Implications for future use

- The largest line for product 23843 on 2011-12-09 at 09:15 was matched by a cancellation for the same customer, product, quantity and unit price at 09:27. Gross units remain 80,995. The pair nets to zero. Intent and fulfillment are unknown. Decide the target and cancellation availability policy before training. Never use a later cancellation as an earlier feature.
- All mapped source prices were present. Every blank daily price here indicates multiple observed prices. Of the additional blanks, 7,369 affect previously single-price days and 522 affect new days. Future models must avoid using realized same-day prices as inputs.
- A separate calendar-span sum minus observed product days verified 797,582 gaps. New products account for 10,002 gaps. Existing products gained 28,010 calendar days of coverage across their histories. No gap was filled. The final day may be partial.
- The parser targets a trusted, single-sheet UCI export. DTDs, formulas and error cells are rejected. Size, depth, record and shared-string limits reduce resource use but do not make this a general-purpose upload sandbox. Keep untrusted uploads out of this CLI. Hashes detect changes relative to trusted metadata and do not authenticate publishers.
