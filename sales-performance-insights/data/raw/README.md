# Raw data (not committed)

The pipeline expects the Tableau **Sample - Superstore** workbook at
`data/raw/Superstore.xls` (sheet `Orders`). The file is excluded from Git
because no license or redistribution terms could be verified (see below).

## Source used for this project

| Item | Value |
|---|---|
| Mirror repository | https://github.com/vibhor98/Time-Series-Forecasting-of-Superstore-dataset |
| Direct URL | https://raw.githubusercontent.com/vibhor98/Time-Series-Forecasting-of-Superstore-dataset/master/Superstore.xls |
| Retrieved | 2026-11-27 |
| Filename | `Superstore.xls` (sheets: `Orders`, `Returns`, `People`) |
| Size | 3,364,352 bytes |
| SHA-256 | `db3868142f287dc0ed5fec1b045088c4aaf73971895a01f230e6fd16172729e5` |
| Mirror README says | the data was downloaded from Tableau's community site (DOC-1236) |
| File metadata | created 2014-11-07, last saved 2017-04-14 (Microsoft Excel) |

## How to get it

```bash
curl -L -o data/raw/Superstore.xls \
  https://raw.githubusercontent.com/vibhor98/Time-Series-Forecasting-of-Superstore-dataset/master/Superstore.xls
sha256sum data/raw/Superstore.xls    # should match the hash above
```

Alternatively download "Superstore" from Tableau's sample-data page
(https://public.tableau.com/app/learn/sample-data). If your copy differs
(Tableau refreshes this sample every year), results will differ too.

## Provenance and licensing caveats

* The mirror repository has **no LICENSE file**. Redistribution rights are
  therefore unverified, and this project does not republish the raw file.
* The mirror is a third-party copy, not Tableau's official download. It was
  cross-checked against a second GitHub mirror (`edusatyaki/Dataset`,
  `Sample - Superstore.csv`): both have 9,994 rows, the same date range
  (2014-01-03 to 2017-12-30), and identical totals for sales and profit.
  That agreement does not prove either equals Tableau's current download.
* Version note: this is the 2014-2017, 9,994-row, 21-column US edition.
  Tableau's newer sample editions have different dates and row counts.
* The dataset documentation does not state a currency, so this project
  reports amounts as plain numbers without a currency symbol.
