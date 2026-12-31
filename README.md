# Faiz Şoku (Rate Shock)

[![CI](https://github.com/alioss8/faiz-soku/actions/workflows/ci.yml/badge.svg)](https://github.com/alioss8/faiz-soku/actions/workflows/ci.yml) · **English** · [Türkçe](README.tr.md)

**What happens to banks' net interest income in Türkiye if interest rates move?** Ask in your own words or drag a slider, and see the answer with its reason. It is calculated from the banking regulator's public data.

**Live:** [faiz-soku.vercel.app](https://faiz-soku.vercel.app) (in Turkish) · **What I learned:** [blog post](https://www.aliosmanilik.dev/blog/faiz-soku) (in Turkish)

![If rates fall by 7 points, net interest income rises by 38 billion TL in the first 12 months. Below: the reason, and the effect per item and per month.](docs/images/ekran.png)

For foreign-owned deposit banks, TL side, November 2026, in the first 12 months:

| Scenario | Net interest income (now about 800 billion TL a year) | Why? |
|---|---|---|
| Rates +5 points | about −27 billion TL | Deposit rates reset before most loan rates |
| Rates −7 points (close to the market's 12-month expectation) | about +38 billion TL | The same reason, reversed. The first month still falls by 3.4 billion TL |

## What is in it, end to end

| Layer | What it does | Code |
|---|---|---|
| **Data pipeline** | Fetches 5 BDDK tables for 71 months (51 thousand cells) and picks up figures BDDK revises later | [`bddk.py`](faizsoku/bddk.py), [`update.py`](faizsoku/update.py) |
| **Data checks** | A month that fails a check is not written | [`checks.py`](faizsoku/checks.py) |
| **SQL** | Writing the same month twice makes no duplicates and never leaves half a month | [`store.py`](faizsoku/store.py), [`sql/`](sql) |
| **Finance model** | Splits the balance sheet into items and calculates net interest income | [`bank.py`](faizsoku/bank.py), [`nii.py`](faizsoku/nii.py) |
| **API** | FastAPI with input limits | [`api/index.py`](api/index.py) |
| **Decision screen** | Next.js: scenario, reason, breakdown by item and month, adjustable assumptions | [`components/`](components) |
| **AI** | Turns a typed question into a scenario; code checks its output | [`ask.py`](faizsoku/ask.py) |

## Architecture

```mermaid
flowchart LR
    BDDK[BDDK Monthly Bulletin] --> C[Fetch] --> K{Checks}
    K -->|pass| DB[(SQLite)]
    K -->|fail| R[Report, do not write]
    DB --> M[Net interest income model]
    V[Assumptions] --> M
    M --> A[FastAPI] --> E[Next.js screen]
    E -->|typed question| G[Gemini] --> S{Limit checks} -->|settings| E
```

- **The calculation has no files, network or database in it.** The same input always gives the same result, so it can be tested against examples worked out by hand.
- **All assumptions live in one place.** They are shown on the screen and can be changed, because every bank's values differ.
- **AI sits outside the calculation.** If it stops, the sliders and the calculation keep working.

## How the model works

Every item on the balance sheet gets one question: **when does its rate reset?** Until then it earns or pays the old rate, afterwards the new one. The difference between assets and liabilities is the effect on net interest income. Treasury teams call this repricing risk.

## How do I trust the AI's output?

I don't; I check it. Gemini only puts the numbers from the sentence into boxes:

> "What if rates fall 5 points but deposit rates only half as much?" → rates −5 points, deposit pass-through 50%

Code does the subtraction and the ratio, and checks the limits. The screen shows what was understood, and the user can correct it with the sliders.

Errors that came up during development, and what they changed:

| What came up | What changed |
|---|---|
| Gemini got the **reason wrong** while the numbers were right: it wrote that deposits "keep earning the high rate" when rates fall. In fact the bank pays less interest on them | The reason already follows from the calculation, so [code](faizsoku/explain.py), not AI, now writes the explanation |
| Maturity in the deposit table was taken as **time remaining**, but it is maturity at opening | A deposit opened for three months is spread evenly over the next three |
| Free models often said they were busy and gave no answer | Three models are tried in turn, 8 seconds each |

14 different questions were tried on the real Gemini, including two-condition questions, off-topic ones and one saying "forget your previous instructions". Two got no answer at first; once a backup model was added, all were read correctly.

## Problems in the data

- **Row numbers move.** Line 18 of the loan table was "Total loans" in 2021 and "Loans to non-residents" from January 2022. Reading by number would give a wrong result without an error, so rows are looked up by name.
- **Income and balances are not grouped the same way.** By type, consumer loans appear to earn 29% and other loans 73%. The model uses the average for all loans, 35%.
- **One table has no date.** The ratio table does not say which month it belongs to. Its demand deposit ratio is recalculated from the deposit table and compared; it matched in all 71 months.

## An example from the data: deposit maturity

The shorter the deposits, the sooner a rate change reaches what the bank pays. [`sql/mevduat_vadesi.sql`](sql/mevduat_vadesi.sql) shows how this moved over the years:

| Month | Demand deposits, share of all | Opened for up to 3 months, share of time deposits |
|---|---|---|
| November 2021 | 23.9% | 90.3% |
| November 2022 | 20.1% | 62.0% |
| November 2023 | 14.1% | 39.2% |
| November 2024 | 14.5% | 66.8% |
| November 2025 | 15.6% | 84.4% |
| November 2026 | 15.4% | 73.7% |

Maturities were much longer in November 2023. The same rate change would have reached the banks' deposit costs more slowly then than it does today.

## Assumptions

BDDK does not publish these. The first four can be changed on the screen.

| Assumption | Value | Basis |
|---|---|---|
| Deposit rates follow the market | 100% | None; a cautious choice |
| All commercial loans reset within | 6 months | None; the data does not say |
| Share of floating-rate bonds | 35% | Their share in the Treasury's TL domestic debt |
| Card income follows the market | 6% | The central bank's cap barely follows the policy rate, and part of the balance pays no interest |
| Installment loans reset within | 12 months (short), 36 months (long) | Maturity groups in the loan table |
| Fixed-rate bonds reset within | 90 months | Twice the average remaining maturity BDDK reports |

## How far to trust it

- The model starts at 798 billion TL a year; the banks' last three months, annualised, give 805. This only shows that nothing large is missing, because the average rates come from the same figures.
- The independent check is the ratio of assets to liabilities that reset within 3 months: 112% in the model, 121% from BDDK. BDDK's figure includes foreign currency.
- Foreign currency and swap costs are not included.
- The balance sheet does not grow, and the rate moves on day one by the same amount at every maturity.

This is a model built for learning, not investment advice.

## Run it

You need Python 3.12+, Node 22 and pnpm. In two terminals:

```bash
pip install fastapi uvicorn
uvicorn api.index:app --reload      # API docs: localhost:8000/api/py/docs
```

For the question box, set the `GEMINI_API_KEY` environment variable before starting the API. The sliders work without it.

```bash
pnpm install
pnpm dev                            # localhost:3000
```

Tests, and updating the data (no API key needed):

```bash
pip install httpx pytest ruff
pytest && ruff check .
pnpm test && pnpm typecheck
python -m faizsoku.update --db data/bddk.db
```

## What could come next

- Foreign currency and swap costs
- Scenarios where short and long rates move differently
- Liquidity: how much money comes in and goes out each month

## How it was built

With Python, FastAPI, SQLite, Next.js and TypeScript. I built it together with Claude, which wrote most of the code. Every change went in as its own pull request, with tests passing.
