# Plot Scout

[![CI](https://github.com/Makasz/plot-scout/actions/workflows/ci.yml/badge.svg)](https://github.com/Makasz/plot-scout/actions/workflows/ci.yml)

Helps a private buyer find, value and negotiate a building plot around Poznań. It works from what buyers actually paid, and it gives an AI agent the tools to do the legwork without letting it spend money or speak for you.

- **Data.** Sales from Poland's public Property Price Register for Poznań and the surrounding county, cleaned into comparable land sales.
- **Value.** A price range for a plot, with the sales behind it and a measured error.
- **Agent.** An [MCP](https://modelcontextprotocol.io) server for Claude Code, Codex, Cursor or another client. It tracks listings and price cuts, ranks them, drafts messages in Polish and advises on the next offer.
- **Public page.** Anyone can value a plot in the browser from the same data, refreshed weekly. See [Public service](#public-service).
- **You.** The agent gets no advice on a price until you confirm it, and nothing reaches a seller until you approve it.

## How good are the values?

Each 2026 sale was valued using only earlier sales, then compared with the price paid. Settings were chosen on 2025 sales, so 2026 is a fair test. Register data as of 1 January 2027:

| Plots | Sales tested | Median error | Error using the commune's median price per m² | Price inside the range |
|---|---:|---:|---:|---:|
| Zoned for single-family houses | 1,018 | 15.9% | 25.5% | 82% |
| No local plan | 502 | 25.0% | 39.5% | 79% |

Four in ten plots with housing zoning still miss by more than 20%. Slope, shape, utilities and road access aren't in the register. Treat the range as a starting point for questions, not as an appraisal.

Run `plot-scout backtest` to measure it on current data.

## Why the register needs care

Dividing price by area on each row of the register gives a median of 563 zł/m² for housing land sold in 2025 and 2026. After cleaning, it is 308 zł/m². Three things cause most of the trouble:

- **A price belongs to a deed, not to a parcel.** The same row can describe a plot, the land under a flat, or a 1/381 share in an access road. Of 40,059 transactions, 8,550 are usable land sales. `plot-scout refresh` prints how many were dropped for each reason.
- **The service hides rows.** It counts sales that have no geometry but never returns them, without an error. In Poznań that hides almost every sale since January 2025. The client detects the difference, and reports warn when the newest available sale is old.
- **Hidden rows still take up places in a page.** Pages come back short, and a simple client stops early or skips data. Here each page is checked, and an incomplete download never replaces good data.

## Use it

```bash
git clone https://github.com/Makasz/plot-scout && cd plot-scout
pip install -e ".[agent]"
plot-scout refresh          # downloads about 100,000 rows; takes a few minutes
plot-scout budget 400000    # stays on your computer and is never shown to the agent
```

Connect the agent, for example in Claude Code:

```bash
claude mcp add plot-scout -e PLOT_SCOUT_DB="$PWD/plot-scout.sqlite" -- plot-scout serve
```

Then paste a listing and ask what it thinks. Useful next requests are "what should I ask the seller?", "draft the first offer" and "they answered 340 thousand, now what?".

The agent asks you to confirm each new price before it can advise. You confirm prices and approve messages yourself:

```bash
plot-scout confirm 1        # listing 1: is this what the seller told you?
plot-scout drafts
plot-scout approve 1
```

An approved message is sent by e-mail if the listing has an address and you set `PLOT_SCOUT_SMTP_HOST`, `PLOT_SCOUT_SMTP_USER` and `PLOT_SCOUT_SMTP_PASSWORD`. Otherwise you copy it to the seller.

## Public service

Free to run. The register doesn't answer GitHub's servers, so a computer in Poland does the weekly download with [`release.py`](scripts/release.py), and GitHub stores and serves the result:

```mermaid
flowchart LR
    R[(Price register)] -->|weekly| C[Home computer:<br/>clean and check]
    C -->|one file per download| S[(GitHub Release)]
    S -->|GitHub Actions| P[GitHub Pages]
    P --> W[Page: value a plot]
    P --> J[JSON for other programs]
```

- **Page:** `https://makasz.github.io/plot-scout/`. Enter a parcel number or click the map. The valuation runs in the visitor's browser, and a test requires it to agree with the Python code.
- **Data:** `data/sales.json` and `data/status.json` at the same address. Programs can read both directly.
- **Nothing suspicious goes live.** An incomplete download, a county with no sales, or a fifth of the sales disappearing stops the run. The published page and data stay as they were.
- **Nothing private goes live.** The files are built from the register only. Parcel numbers are left out and positions are rounded to 100 m. Listings, messages, the budget and the agent stay on your computer.

[Hosting](docs/hosting.md) covers the first launch, upkeep and moving to a cloud provider.

## Negotiating safely

```mermaid
flowchart LR
    R[(Price register)] --> V[Value range]
    L[Listings and replies<br/>entered by the agent] --> Y{You confirm<br/>price and plot}
    Y --> V
    V --> N[Fixed rules:<br/>next offer]
    B[Your budget] --> N
    N -->|offer only| A((AI agent))
    A -->|draft| C{Checks}
    C -->|refused, with reason| A
    C --> H[You approve]
    H --> S[Seller]
    S -->|reply, untrusted| A
    A --> L
```

- **Rules choose the numbers, the model chooses the words.** Offers never exceed your budget or the 75th percentile of comparable prices, and concessions shrink each round.
- **The agent isn't told your budget and can't work it out from made-up prices.** Advice depends on the budget, so the agent gets it only for a price and plot you have confirmed. The real negotiation still gives something away: an offer that stops rising hints at your limit, as it would to the seller.
- **Drafts are checked.** A message may name only the allowed offer and seller's prices you have confirmed. The check runs again at approval.
- **There is no tool for confirming, approving or sending.** An agent with access to your terminal could still try the command line, so don't pre-approve `plot-scout confirm` or `plot-scout approve` in its permissions.

The first version got this wrong. It never showed the budget, but it gave advice on any price, so an agent could enter invented counter-offers and find the budget in 13 calls. [Decision 3](docs/decisions/0003-confirmed-prices.md) describes the leak and the fix. [The attack tests](tests/test_attacks.py) run the same random attack against two buyers with different budgets and require identical answers.

## Limits

- **Listings aren't scraped.** [Otodom's terms](https://www.otodom.pl/regulamin/pl/) prohibit using its content without written consent. You give the agent listings by pasting them or from your saved-search e-mails.
- **Plots only.** The register also covers houses, but valuing them needs a different model.
- **You supply the zoning** from the local plan. The tool asks when it's missing.
- **Amounts written out in words** aren't caught by the message check. Your approval is the last line of defence.
- **The test is slightly generous.** It uses sale dates, while sales reach the register some weeks later.
- Before signing anything, have a notary check the land and mortgage register, road access and any farmland restrictions.

Ideas for what comes next are in the [roadmap](ROADMAP.md).

## Design decisions

1. [Nearby sales instead of a trained model](docs/decisions/0001-comparable-sales.md)
2. [What the agent may not do](docs/decisions/0002-agent-limits.md)
3. [Advice only on prices the buyer confirmed](docs/decisions/0003-confirmed-prices.md)
4. [A public service made of files](docs/decisions/0004-static-service.md)

Built with AI coding agents working to the rules in [AGENTS.md](AGENTS.md). The code contains no register data; the cleaned sales are on the `data` release. The client never reads notaries' names, deed numbers or addresses.
