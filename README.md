# Faiz Şoku (Rate Shock)

**English** · [Türkçe](README.tr.md)

What happens to banks' net interest income in Türkiye if interest rates move? Ask in your own words or drag a slider and see the answer, calculated from the banking regulator's public data.

**Live:** [faiz-soku.vercel.app](https://faiz-soku.vercel.app) (in Turkish) · **What I learned:** [blog post](https://www.aliosmanilik.dev/blog/faiz-soku) (in Turkish)

![If rates fall by 7 points, net interest income rises by 38 billion TL in the first 12 months. Below: the effect per item and per month.](docs/images/ekran.png)

For foreign-owned deposit banks, TL side, November 2026, in the first 12 months:

| Rates | Net interest income (now about 800 billion TL a year) |
|---|---|
| +5 points | about −27 billion TL |
| −7 points (close to the market's 12-month expectation) | about +38 billion TL |

## How it works

```
BDDK Monthly Bulletin ──► fetch ──► checks ──► SQLite
                                                 │
                                   assumptions ──┤
                                                 ▼
                              items ("when does its rate reset?")
                                                 │
                                                 ▼
                 Next.js screen ◄── FastAPI ◄── net interest income
```

Every item on the balance sheet gets one question: **when does its rate reset?** Until then it earns or pays the old rate, afterwards the new one. The difference between assets and liabilities is the effect on net interest income.

| File | Job |
|---|---|
| [`faizsoku/bddk.py`](faizsoku/bddk.py) | Downloads the tables |
| [`faizsoku/checks.py`](faizsoku/checks.py) | Decides whether the data can be trusted |
| [`faizsoku/bank.py`](faizsoku/bank.py) | Turns the data into items; all assumptions live here |
| [`faizsoku/nii.py`](faizsoku/nii.py) | The calculation: no files, network or database |
| [`faizsoku/explain.py`](faizsoku/explain.py) | Explains the reason for the result in sentences |
| [`faizsoku/ask.py`](faizsoku/ask.py) | Turns a typed question into slider settings (Gemini) |
| [`api/index.py`](api/index.py) | FastAPI endpoints used by the screen |

## Where AI is used, and where it is not

**Used:** in the question box. Gemini turns "What if rates fall 5 points but deposit rates only half as much?" into two settings: rates −5, deposits 50%. Code checks the settings and does the calculation, and the screen shows what was understood.

**Not used:** in the explanation of the result. I first had Gemini write that too. Even with code filling in the numbers, one trial got the reason wrong: it said deposits raise income when rates fall because they "keep earning the high rate". In fact the bank pays less interest on them. The reason already follows from the calculation, so code now writes the explanation.

Free models often reply that they are busy, so three are tried in turn. If none answers, the sliders still work.

## Problems in the data

- **Row numbers move.** Line 18 of the loan table was "Total loans" in 2021 and "Loans to non-residents" from January 2022. Reading by number would give a wrong result without an error, so rows are looked up by name.
- **Maturity means maturity at opening.** The deposit table does not show how much time is left. A deposit opened for three months is spread evenly over the next three.
- **Income and balances are not grouped the same way.** By type, consumer loans appear to earn 29% and other loans 73%. The model uses the average for all loans, 35%.
- **One table has no date.** The ratio table does not say which month it belongs to. Its demand deposit ratio is recalculated from the deposit table and compared; it matched in all 71 months.

A month that fails a check is reported and not written.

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

Built with Python, FastAPI, SQLite, Next.js and TypeScript. I built it with Claude, which wrote most of the code.
