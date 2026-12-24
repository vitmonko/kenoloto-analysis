# Kenoloto ticket factsheet

A one-page analysis of Olifėja's Kenoloto lottery (Lithuania): what one ticket costs and returns, what repeated play usually costs (exact, not simulated), a Pattern Lab that tests 14 number-pattern methods against simulated fair draws, and a draw integrity explorer for all 15,536 draws from 1995 to 12 December 2026.

Live page (Lithuanian): https://vitmonko.github.io/kenoloto-analysis/
English: https://vitmonko.github.io/kenoloto-analysis/en/

## Repository

| Path | Contents |
|---|---|
| `data/draws_mechanical.csv` | Draws 1–13466 (ball machine, 6 Nov 1995 – 20 Jan 2025). Draw 1000 is missing from the source archive. |
| `data/draws_generator.csv` | Draws 13467–15537 (random number generator, from 21 Jan 2025). |
| `analysis/backtest.py` | The 14 pattern methods, the walk-forward back-test and the fair-history simulations. |
| `analysis/integrity.py` | Archive coverage and dependence tests by era and session. |
| `analysis/cost.py` | Exact cost-of-play distribution (the page runs the same calculation in JavaScript). |
| `results/` | Back-test summary, every method's pick and outcome for every draw, fair-history results, integrity results, page statistics. |
| `src/` | Page template, Lithuanian translation (`i18n_lt.py`) and build script. `index.html` (Lithuanian) and `en/index.html` (English) are generated. |

## Reproduce

```
pip install numpy scipy numba
python analysis/backtest.py          # real draws + 2,000 fair histories (about 4 minutes)
python analysis/integrity.py
python analysis/cost.py              # prints check figures
python src/build.py                  # rebuilds index.html
```

Fair histories use seeds 1000–2999 for the draws and 7–2006 for the random-pick baseline, so results are identical on every run.

## Holdout

The 14 methods were frozen on 12 December 2026, after draw 15537. Draws from 15538 onwards have not been used and form an untouched holdout: add them to `data/draws_generator.csv` and re-run the scripts to score the frozen methods on genuinely new draws.

Source: loto.lt rules summary and results archive. Independent analysis, not affiliated with Olifėja or Perlas. Gambling is for adults aged 18 and over. Nothing here is a prediction or a recommendation.
