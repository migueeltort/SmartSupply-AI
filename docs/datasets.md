# Choosing a retail source

## Decision

Use [Online Retail, UCI dataset 352](https://archive.ics.uci.edu/dataset/352/online+retail). The source is small enough to audit on an Intel laptop, has real transaction times, products and prices, and provides an explicit reuse license without requiring a Kaggle account. Its main limitations are a short history, wholesale orders, administrative entries and no stock ledger. It cannot establish true unconstrained demand.

## Comparison

Published source figures below describe different observation grains. They are separate from measurements of our pipeline.

| Source and scope | Size and dates | Available signals | Quality, cost and fit |
| --- | --- | --- | --- |
| [UCI Online Retail](https://doi.org/10.24432/C5BW33), UK online retailer | 541,909 invoice lines from 2010-12-01 to 2011-12-09. UCI lists a 22.6 MB XLSX. A [published profile](https://rstudio-pubs-static.s3.amazonaws.com/1016101_8070cc17dbce4a9d90421eefe8f4373a.html) reports 4,070 distinct stock codes, including possible non-merchandise codes. | Invoice time, product code, quantity, unit price, description, customer identifier and country. No store, promotion or availability flag. | Moderate. Parse a workbook, audit cancellations, ambiguous duplicates and missing product days. Useful for testing a transparent pipeline. Limited evidence for yearly seasonality. |
| [Walmart M5 Accuracy](https://www.kaggle.com/c/m5-forecasting-accuracy/data), [organizers](https://github.com/Mcompetitions/M5-methods) | Validation training file has 30,490 item-store rows across 1,913 days, or 58,327,370 potential daily values. [3,049 items, 10 stores, 2011-01-29 to 2016-04-24](https://huggingface.co/datasets/skforecast/m5_daily). The evaluation file extends to day 1,941. | Daily sales, department, category, geography, weekly selling prices, calendar events and SNAP indicators. | High. Wide tables require careful reshaping and dated joins. A zero before a product launch has different implications from a zero during availability. Strong later benchmark for hierarchical forecasting. |
| [Corporación Favorita Grocery Sales Forecasting](https://www.kaggle.com/c/favorita-grocery-sales-forecasting/data), Ecuador | [125,497,040 training rows from 2013-01-01 to 2017-08-15](https://asau.ru/files/pdf/2569982.pdf#page=169), daily item-store grain. [4,036 items and 54 stores](https://www.stat.berkeley.edu/~mmahoney/pubs/3148_clubsuit_CLOVER_clubsuit_.pdf#page=21) in published work. | Sales, promotions, perishability, store location, transaction counts and calendar context. | Very high. Fractional sales, returns, incomplete panels and temporal joins need distinct policies. Attractive for promotion analysis with partitioned storage. |

## Rights and provenance

- **UCI.** Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33). UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) allows sharing and adaptation with credit, license reference and disclosure of modifications. Retain the attribution when sharing derived data. Changes in this project include field selection, validation, exclusions, daily aggregation and removal of customer details from outputs. Raw files and generated data stay outside Git. The repository MIT license covers the code.
- **M5.** The [Kaggle rules](https://www.kaggle.com/c/m5-forecasting-accuracy/rules) specify non-commercial purposes including competition and academic use. No general public redistribution permission was established for those files. Do not copy them into the repository. Review any separately distributed version under its own terms.
- **Favorita.** The [competition rules](https://www.kaggle.com/competitions/favorita-grocery-sales-forecasting/rules) cover competition, educational, academic and other non-commercial purposes subject to acceptance, and restrict giving data to non-participants. Do not redistribute. Neither competition was joined and no terms were accepted.

## Scope of verification

A local run used seven published lines of invoice 536365 from the [Solent University table](https://www.solent.ac.uk/documents/degree-shows/roseline-ageitu-project-scaids.pdf#page=20). The transcription retained invoice, stock code, quantity, local timestamp in ISO format and unit price. It omitted names, descriptions, country and customer identifiers. The resulting CSV had SHA-256 `b13c6446ce6047e9134ba81bff07afc5f0c2cc6f4ef37384dc9347ed4f8718e0`. It yielded seven accepted product days, 40 units and no rejections on 2010-12-01. This secondary excerpt cannot validate the source archive or estimate dataset-wide quality. The [full-source audit](phase-2-audit.md) records the separate complete run.
