# 4. A public service made of files

**Context.** The valuation should be usable without installing anything, free to run, and able to move to a cloud provider later. GitHub Pages serves files but runs no code.

**Options**

- *An API server.* Needs a paid or sleeping host, monitoring and protection from abuse.
- *Python in the browser.* One implementation, but visitors download a Python runtime of several megabytes first.
- *Files, with the valuation in JavaScript.* Nothing to run between refreshes. The valuation exists twice.

**Decision.** `plot-scout publish` writes a folder with the page, the cleaned sales and the measured accuracy. Any static host can serve it. The valuation is small enough to write twice, and a test runs both versions on the same plots and requires equal answers.

The download runs on a computer in Poland and the hosting on GitHub, because the register doesn't answer GitHub's servers. Routing around that through a proxy was ruled out. A self-hosted runner was too: on a public repository, a stranger's pull request could run code on that computer.

The newest download is stored on a GitHub Release, because Git would keep every version in every clone. Earlier downloads stay on the computer that made them. Someone who objects to being included can't be removed from copies that are already public.

Only the last three years are published, which is all the comparison uses. Older sales are read to measure the accuracy, and only the result is published.

Parcel numbers are left out and positions are rounded to 100 m. The register is public, but a parcel number next to a price points to one family's home, and the valuation doesn't need it. The accuracy on the page is measured on the rounded data.

**Consequences**

- The agent, listings, messages and budget can't be hosted this way, and shouldn't be: they stay on the buyer's computer.
- The page can't show earlier sales of the same parcel. The local tool can.
- Dated local files make it possible to backtest with the data that was available at the time.
