# Inflation Shock Momentum for South Africa

A replication of the San Francisco Fed's Inflation Shock Momentum index (Lansing and Shapiro 2026, *Measuring Inflation Shock Momentum*, FRBSF Working Paper 2026-10) on Stats SA's CPI, written for the BER Junior Quant Economist assessment.

The index asks, for each category in the CPI basket, whether its last three price changes all came in above, or all below, what its own recent history predicted. It then adds up the basket weights of the categories in each state. ISM = share with positive momentum minus share with negative momentum, so it runs from −1 to +1.

## Deliverables

| File | What it is |
|---|---|
| `outputs/brief/sa_ism_brief.pdf` | The two-page client brief |
| `sa_ism_walkthrough.ipynb` | Walkthrough notebook: every step from the raw data to the brief's numbers, with its outputs |
| `outputs/web/sa_ism_webapp.html` | Interactive version: all eight series, six model variants, run lengths 2 to 4. A single file with the data built in; it needs an internet connection to load its charting library (Chart.js) |
| `outputs/sa_ism_data.csv` | The SA index in the same layout as FRBSF's `ism_data.csv` (positive share, negative share and ISM per series, variant and run length) |
| `outputs/sa_category_states.csv` | Each category's momentum state and basket share, by month |
| `outputs/sa_forecast_table.csv` | The in-sample forecast regressions |
| `outputs/us_replication_summary.csv` | How closely the same code reproduces FRBSF's published US index |
| `outputs/sign_rule_simulation.csv` | The no-momentum simulation behind the SA sign rule |
| `outputs/charts/` | The brief's charts, drawn in R with BER's `bertheme` package (PNG and SVG) |

## Rebuilding everything

From the project folder, with Python 3.12 (pandas, numpy, statsmodels, pyarrow and openpyxl; matplotlib and nbconvert for the notebook) and R 4.6 (ggplot2, dplyr, readr, tidyr, scales, svglite and bertheme):

```bash
python src/sa_flags.py          # momentum run lengths per category, per model variant
python src/sa_build.py          # weights them into the index -> outputs/sa_ism_data.csv
python src/sa_forecast.py       # forecast regressions
python src/us_replication.py    # US check against FRBSF's published file
python src/sim_sign_rules.py    # the no-momentum simulation behind the SA sign rule
Rscript src/charts.R            # charts
python src/build_webapp.py      # interactive page
python src/build_brief.py       # brief (HTML, then PDF through Microsoft Edge)
```

The US check (and section 2 of the notebook) reads BEA's monthly flat files `NipaDataM.txt` and `SeriesRegister.txt` (November 2026 release, 38 MB) from `data/raw/bea/`. They are not in the supporting files; download them from https://apps.bea.gov/national/Release/TXT/.

Every number in the brief that comes from the data is computed by `build_brief.py` from the output files. Its assertions fail loudly if new data breaks the brief's storyline, including the forecast paragraph's one clear result in four tests.

## Step 1: is the method reproduced exactly?

FRBSF publishes its index but not its code or category lists, so the engine (`src/ism.py`) was first checked against their US file before it touched South African data.

Three details are not spelled out in the paper. They were found by matching the published housing index, whose four categories are unambiguous:
- Monthly inflation is the log change of the price index.
- Each rolling regression uses 121 months plus the lags.
- The weights are nominal spending shares from the **previous** month.

With those three, the housing index matches FRBSF's to the third decimal in every comparable month (680 to 691, depending on the model), for AR(1), AR(3) and AR(12) and for runs of 2, 3 and 4 months.

| US series (AR(1), k = 3) | Months matching to 3 decimals | Correlation with FRBSF |
|---|---|---|
| Housing | 100% | 1.000 |
| Goods | 90% | 1.000 |
| Core goods | 80% | 1.000 |
| Headline | 33% | 0.9994 |
| Core | 31% | 0.9993 |
| Services | 28% | 0.9992 |

Goods misses are a single small category flipping in a given month. Services and headline differ by a few tenths of a percentage point. The likely cause is a handful of service categories FRBSF grouped differently: the paper reports 129 categories, the best-fitting set found here has 125 (`src/us_categories.py` documents the search). The momentum *signal* is the same: the correlation is 0.997 or higher for every series and model order, and 0.998 or higher for the headline (0.999 for AR(1) and AR(3)).

## Step 2: the South African build, and why each choice was made

1. **Categories.** The 51 finest Stats SA indices (all urban areas) that add up to their parents, such as cereals, meat, rentals of houses, flats and townhouses, new and used vehicles, and fuel. Fifty have enough history for a reading. Transport services of goods only starts in December 2024.

2. **Weights.** Stats SA's 2025 basket at product level (391 products, *CPI Weights 8D Product Level (2023)*), summed to the 51 indices.
   - The mapping was checked by rebuilding every published parent index from its children over January 2025 to September 2026. All of them match: the largest gap is 0.09 index points, inside the 0.1 that rounding the parent and its children to one decimal can produce.
   - That check settled three placements that the names leave open:
     - car lubricants belong under "other goods and services", not fuel;
     - personal effects belong under personal care;
     - social protection belongs under other services.
   - Weights are valued at each month's prices (a fixed basket's spending shares move with relative prices) and lagged one month, as in the US match. Years before 2025 use the same basket valued at their own prices. Stats SA's note on the 2022 basket (January 2022) gives its weights only for the 12 divisions, too coarse to split across the 51 categories without inventing weights. Category-level weights for the earlier baskets would slot into `data/weights/sa_cpi_weights.csv` with no code change.
   - Weights inferred from the index tree alone were tested and rejected. They rebuild the parents just as well but misplace weight between siblings (clothing 0.2% against 2.9% official).

3. **Seasonality.** US PCE data is seasonally adjusted; Stats SA's category indices are not. Every monthly category's model therefore includes month-of-year dummies, so July's municipal tariff increases are not read as surprises. Items priced on a schedule, such as school fees in March, are handled in point 5. Dropping them changes the index's month-to-month detail (correlation with the baseline 0.79), though its average barely moves.

4. **A fair sign test for prices that move only now and then.** Many SA prices are flat most months and then jump. Since mid-2018 the index has been unchanged in:
   - 76% of months for bank charges;
   - 77% for health services;
   - 81% for phone and internet services;
   - 57% for municipal services.

   The paper's rule (sign every month's residual against zero) is biased for such prices, and the obvious fix overshoots. A simulation with no momentum by construction (`src/sim_sign_rules.py`) shows how often each rule flags a run of three, negative / positive:

   | Simulated series | Paper's rule | Flat months skipped | Flat months skipped + median-centred (baseline) |
   |---|---|---|---|
   | Smooth | 13% / 13% | 13% / 13% | 12% / 13% |
   | Flat most months, random rises | 38% / 2% | 0% / 89% | 14% / 12% |
   | One rise a year (July) | 0% / 0% | 10% / 10% | 7% / 8% |

   - **Paper's rule.** Against a positive expected change, every flat month reads as a negative shock.
   - **Flat months skipped.** Nearly every recorded change is then a rise bigger than the average month, so the result tilts positive.
   - **Baseline.** It does both:
     - a month in which the index did not move carries no sign, and momentum is judged on the latest price changes;
     - each price change is measured against the window's median shock rather than zero.

   For a smoothly moving price the median shock is close to zero, so the baseline behaves like the paper's rule there. The US check uses the paper's rule throughout.

   Even with a fair rule, negative momentum dominates in South Africa since mid-2018: 19% of category-months against 9% positive (20% of the basket against 8%, weighted).
   - The cause is not mechanical. Inflation ran lower than in the decade before, so many price changes came in below their own ten-year history.
   - The baseline averages −12% of the basket over the period (the paper's rule gives −14%).
   - The five-year window, which forgets the high-inflation years sooner, averages −6% over the same months (−2% over its full span from 2013).

   The cost of judging momentum on price changes: for items that reprice only a few times a year, three changes can span close to a year. Their readings update slowly, and a state is held until the next change.

5. **Items priced on a schedule.** Stats SA prices rentals and owners' equivalent rent every quarter, school and university fees once a year, and "other services" quarterly. For these, the model runs on the change between pricing rounds, counts runs in rounds, and holds each reading until the next one.
   - The categories were identified from the data. All of the rents' and fees' price changes fall in those months; for other services, 53 of 57 do.
   - These categories use an AR(1) at their own frequency in every model variant, including AR(3) and AR(12), because ten years hold only 10 to 40 pricing rounds.
   - Unlike a flat month, a pricing round with no price change is still signed against the median. That matters only for other services, where 21 of 74 rounds are flat.

6. **Window.** The baseline uses the paper's ten years. With CPI from January 2008, the index therefore starts in 2018. A five-year-window variant starts in 2013 and is used for robustness and the forecast test.

7. **Sub-indices.** The same six as FRBSF, plus administered and market prices:
   - **Core:** Stats SA's definition, excluding food and non-alcoholic beverages, fuel and energy. It rebuilds Stats SA's core index with a largest gap of 0.11 points.
   - **Goods and services:** split at category level, with mixed categories going to their larger part; vehicle parts, servicing and licences is close to even and goes to goods, which fits Stats SA's indices better. This rebuilds Stats SA's goods and services indices within 0.3 points.
   - **Housing:** rentals and owners' equivalent rent.
   - **Administered:** water and municipal services, electricity and other energy, fuel, university fees and postal services. This is the set that best rebuilds Stats SA's administered-price index (largest gap 0.13 points). It is a category-level approximation of a product-level definition.

   A sub-index starts once 90% of its basket has a reading. Behind each one in September 2026:
   - headline 50 categories, core 37, goods 30, services excluding housing 14;
   - housing 6, core goods 17, administered 4, market 46.

   The thin ones (housing, administered) move in large steps, so a single category can swing them.

8. **Which CPI.** The CPI line and the forecast tests use the series Stats SA's workbook labels "CPI Headline", which covers all urban areas (code CPS00000). The total-country index ran 0.1 to 0.2 points lower in 2026: 4.4% against 4.5% in September.

## What the September 2026 data says

- Fuel lifted CPI inflation from 3.0% in February to 5.0% in June 2026, contributing 1.7 of the 2.0 points.
- From April to August 2026 the index was positive five months running. That is the longest spell since the 2022–23 surge (nine months, May 2022 to January 2023).
- Breadth peaked in April: 26% of the basket positive against 10% negative, the widest since October 2022. Net momentum peaked at +16% in May; the series high is +21%, in July 2022.
- In May, about 13 points of the 24% positive share was housing (owners' equivalent rent and rentals). Restaurants and cereals also showed positive momentum in April, and fuel in May.
- By September the index had turned negative (−5.5%: 9.2% of the basket positive, 14.7% negative). Goods momentum is firmly negative (−22%), led by new vehicles and beer. Five categories are still positive, led by municipal tariffs and house rentals. The thin administered and housing sub-indices each rest on one of them.

## Does it forecast?

These are in-sample regressions of CPI inflation h months ahead on current inflation, with Newey-West standard errors (`outputs/sa_forecast_table.csv`).

| Sample | Horizon | Adj. R², inflation only | Adj. R², + ISM | ISM t-stat |
|---|---|---|---|---|
| Baseline, 2018–2025 | 12 months | 0.045 | 0.049 | −0.6 |
| Baseline, 2018–2024 | 24 months | 0.354 | 0.346 | −0.5 |
| 5-year window, 2013–2025 | 12 months | 0.039 | 0.088 | 1.5 |
| 5-year window, 2013–2024 | 24 months | 0.133 | 0.265 | 3.3 |

- **Baseline:** the sample, with COVID in the middle, is too short to show anything for the index as a whole. Entered separately, both halves come out significant two years ahead (positive share t = 4.5, negative share t = 2.6), but with the same sign, which is not a clean momentum signal.
- **Five-year window:** a 10-point higher reading has been followed by inflation about 0.4 points higher two years later.
  - That t-statistic barely depends on the Newey-West lag choice: 2.9 to 3.3 for lags of 4 to 24 months.
  - The one-year result stays weak whatever the lag (1.4 to 1.9).
- These are in-sample fits on overlapping observations. Only one of the four cells shows a clear link.

## Limitations

- The SA sample is short: the baseline has 100 months, which limits any forecasting claim.
- Goods/services and administered prices are category-level approximations of Stats SA's product-level definitions.
- Housing is priced quarterly, so its sub-index moves in steps.
- Items that reprice rarely update slowly (see Step 2, point 4).
- Weights before 2025 use the 2025 basket: the earlier baskets' weights were not available at category level (Step 2, point 2).

## Sources

- Lansing, K. J. and Shapiro, A. H. (2026), *Measuring Inflation Shock Momentum*, FRBSF Working Paper 2026-10; FRBSF ISMI web app data (`ism_data.csv`).
- Stats SA, P0141 Consumer Price Index (COICOP) from January 2008, September 2026 release; *CPI Weights 8D Product Level (2023)*; *CPI Published Concordance*.
- BEA, NIPA underlying detail, tables 2.4.4U and 2.4.5U (monthly flat file, November 2026).
- National Treasury and SARB, announcement of the 3% inflation target, 12 November 2025.
- BER, `bertheme` R package (github.com/Bureau-for-Economic-Research/bertheme).
