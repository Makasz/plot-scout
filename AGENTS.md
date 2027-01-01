# Working on this repository

## Rules that must hold

- The agent's tools never reveal the budget, approve a message or send one.
- Nothing the agent can enter changes an answer that depends on the budget, unless the buyer confirmed it.
- No offer exceeds the budget or the 75th percentile of comparable prices.
- An incomplete download never replaces existing data.
- A valuation uses only sales made before its date.
- The public files are built from the register alone, without parcel numbers or exact positions.
- `site/value.js` and `valuation.py` give the same values. Change them together.
- Never commit register data, listings, messages or a `.sqlite` file.

## Before you finish

1. Run `make check`.
2. Break the line you changed on purpose, and confirm that a test fails.
3. If you touched `sales.py` or `valuation.py`, run `plot-scout refresh` and `plot-scout backtest`. Choose settings on one year and report the error on a later one. Update the README.

## Data

The register's behaviour is documented in the comments in `register.py`, and `tests/helpers.py` imitates it. If the real service surprises you, make the fake one do the same first.
