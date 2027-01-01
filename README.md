# Plot Scout

[![CI](https://github.com/Makasz/plot-scout/actions/workflows/ci.yml/badge.svg)](https://github.com/Makasz/plot-scout/actions/workflows/ci.yml)

**Shows a land buyer what similar plots really sold for, and lets an AI assistant help with the negotiation without trusting it with money.**

When you buy a building plot, you see asking prices. What buyers actually paid is in a public register, but it's hard to read and easy to misread. Plot Scout downloads the official records for Poznań, Poland, and the surrounding county, cleans them, and compares a plot with similar ones sold nearby. An AI assistant can then track listings, prepare questions and draft messages to the seller. You approve every message before it goes out.

**[Try the price comparison in your browser](https://makasz.github.io/plot-scout/).** The negotiation part runs on your own computer. It's a working personal project by Mikołaj Leśny.

## What it does

Here is one plot, with made-up figures:

| | |
|---|---|
| Asking price | 340,000 zł for 1,000 m² |
| What similar plots nearby suggest | 252,000 to 288,000 zł, with 270,000 zł in the middle |
| How the asking price compares | 26% above the middle |
| First offer it suggests | 263,000 zł, once you confirm the seller's price |
| What to check before paying | Land and mortgage register, road access, utilities, farmland restrictions |

Every range comes with the main sales behind it. If there are fewer than five similar ones, the tool says so and gives no range.

## How accurate is it?

Each sale from 2026 was estimated using only earlier sales, then compared with the price actually paid. The settings were chosen on 2025 sales, so 2026 is a fair test. Figures are from register data read on 1 January 2027.

| Plots | Sales tested | Typical miss (median) | Typical miss using the local median price | Real price was inside the range |
|---|---:|---:|---:|---:|
| Zoned for single-family houses | 1,018 | 15.9% | 25.5% | 82% |
| No local zoning plan | 502 | 25.0% | 39.5% | 79% |

It beats the simple method, but it isn't precise: four in ten plots zoned for houses miss by more than 20%. The register doesn't record slope, shape, utilities or road access. The test is also slightly generous, because sales reach the register some weeks after they happen.

**A range is a statistical comparison, not a property valuation or an appraisal** (*operat szacunkowy*). In Poland only a licensed appraiser can provide those.

## The interesting problems

**Official data that misleads.** Dividing price by area on each row gives a median of 563 zł/m² for housing land sold in 2025 and 2026. After cleaning it is 308 zł/m². A price belongs to a whole deed, so a row may really describe a flat, or a 1/381 share in an access road. Of 40,059 transactions, 8,550 were usable land sales.

**A service that hides records without an error.** The register's download service counts sales that have no map position but never returns them. For the city of Poznań that hid almost every sale since January 2025. Plot Scout detects the gap and warns when the newest sale it has is old. An incomplete download never replaces good data.

**An AI assistant that could work out your secret.** The first version never showed the assistant your budget, but it gave advice on any price. By entering invented counter-offers, an assistant could find the budget in 13 questions. Now advice needs a price that you have confirmed, and [automated attacks](tests/test_attacks.py) check that two buyers with different budgets get identical answers until then. [The full story](docs/decisions/0003-confirmed-prices.md) is short.

## Who decides what

```mermaid
flowchart LR
    R[(Official sale prices)] --> V[Price range]
    L["Listing or seller's reply"] --> Y{You confirm<br/>price and plot}
    Y --> N[Fixed rules<br/>choose the offer]
    V --> N
    B[Your budget] --> N
    N -->|offer only| A((AI assistant<br/>writes the message))
    A --> C{Automatic checks}
    C --> H[You approve]
    H --> S[Seller]
```

- **Rules choose the numbers, the AI chooses the words.** An offer never exceeds your budget or the 75th percentile of comparable prices.
- **The AI isn't told your budget** and has no tool for confirming a price, approving a message or sending one.
- **Your approval is the last line of defence.** The checks don't catch amounts written out in words. An assistant that can use your terminal could also try the approval command itself, so don't pre-approve `plot-scout confirm` or `plot-scout approve`.

## Try it

You need Python 3.11 or newer. The register may not answer from outside Poland or from cloud servers; a home connection in Poland works.

```bash
git clone https://github.com/Makasz/plot-scout && cd plot-scout
pip install -e ".[agent]"
plot-scout refresh          # downloads about 100,000 rows; takes several minutes
plot-scout budget 400000    # stays on your computer and is never shown to the AI
```

Connect an AI assistant that supports [MCP](https://modelcontextprotocol.io), for example Claude Code:

```bash
claude mcp add plot-scout -e PLOT_SCOUT_DB="$PWD/plot-scout.sqlite" -- plot-scout serve
```

Paste a listing and ask what it thinks. Then try "what should I ask the seller?" or "draft the first offer". You confirm prices and approve messages yourself:

```bash
plot-scout confirm 1        # listing 1: is this what the seller told you?
plot-scout drafts
plot-scout approve 1
```

An approved message is sent by e-mail if the listing has an address and you set `PLOT_SCOUT_SMTP_HOST`, `PLOT_SCOUT_SMTP_USER` and `PLOT_SCOUT_SMTP_PASSWORD`. Otherwise you copy it to the seller yourself.

## Project status

| Part | Status |
|---|---|
| Downloading and cleaning sales, price ranges, accuracy test | Works, and has been run on the live register |
| Assistant tools, negotiation rules, approval | Built and tested automatically, but not yet through a full conversation with a real AI model |
| [Public web page](https://makasz.github.io/plot-scout/) | Online. Updated by hand, and it shows when its data was read |
| Area | Poznań and the surrounding county, building plots only |

You supply the plot's zoning from the local plan; the tool asks when it's missing. The [roadmap](ROADMAP.md) says what comes next, and how we'd know it worked.

## Data, privacy and legal

- **Source of sale prices:** Rejestr Cen Nieruchomości (Property Price Register), [geoportal.gov.pl](https://www.geoportal.gov.pl/pl/dane/rejestr-cen-nieruchomosci-rcn/), processed by Plot Scout. This isn't an official service, and the offices that run the register don't endorse it.
- **No sale data in the code.** The public page shows the last three years of sales without parcel numbers, with positions rounded to 100 m. Its [privacy notice](https://makasz.github.io/plot-scout/privacy.html) explains how to object. The program discards notaries' names, deed numbers and addresses when it reads the register.
- **No scraping of listing sites.** You paste in the listings you're interested in.
- **Your data.** Your budget, listings and messages are stored on your computer. What you paste or ask is also seen by the AI provider you connect.
- **Not advice.** Before you sign or pay anything, consult a notary and, if you need a valuation, a licensed appraiser.

[LEGAL.md](LEGAL.md) has the terms and sources. The code is under the [MIT licence](LICENSE), which doesn't cover the register's data.

## For engineers

The core is plain Python with no dependencies, strictly typed and tested in CI on two Python versions. The short decision records explain the main choices:

1. [Nearby sales instead of a trained model](docs/decisions/0001-comparable-sales.md)
2. [What the AI may not do](docs/decisions/0002-agent-limits.md)
3. [Advice only on prices the buyer confirmed](docs/decisions/0003-confirmed-prices.md)
4. [A public page made of plain files](docs/decisions/0004-static-service.md), with a [hosting guide](docs/hosting.md)

Built with AI coding agents working to the rules in [AGENTS.md](AGENTS.md).
