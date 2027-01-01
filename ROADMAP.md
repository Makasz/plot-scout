# Roadmap

Ideas in order of expected value. None of them is built yet. Each one says how we would know that it worked.

## Next

1. **Prove the whole path.** Run `refresh` from a clean install, hold a full conversation with a real AI client, and send one approved message to a test mailbox. So far the download and valuation logic has been run on live register data, and the server is tested over stdio with a real MCP client, but not yet with a model making the choices.
   *Done when:* all three work from the README alone, and whatever broke has a test.
2. **Read saved-search e-mails.** Portals already send new listings to the buyer. Reading those from a dedicated mail folder removes the pasting, and builds price history without scraping.
   *Done when:* a week of alerts is imported with no duplicates, and price cuts appear in reports.
3. **Recover recent sales in Poznań.** The national service hides almost every city sale since January 2025. Look for them in the county's own service or download, and match parcels to the cadastre by number.
   *Done when:* the newest usable city sale is less than three months old.

## Better values

4. **Look up zoning automatically.** The buyer supplies it today. The national planning register (Rejestr Urbanistyczny) and municipal general plans could fill it in.
   *Done when:* on 50 plots checked by hand, every answer is right or "unknown".
5. **Add what the register leaves out.** Candidates are road access, plot shape, slope, nearby utilities, and distance to rail, forest and noise. Add one at a time.
   *Done when:* a feature lowers the error on a later year than the one used to choose it. Otherwise, leave it out.
6. **Say how reliable each value is.** Error differs by area and by how similar the comparable sales are. Show the error measured for plots like this one, not the overall figure.
   *Done when:* plots labelled reliable have a clearly lower error in the backtest.
7. **Test with the data available at the time.** The backtest uses sale dates, but sales reach the register weeks later. Keep each download's date, and use only what was published.
   *Done when:* the README reports the stricter figure.

## Wider use

8. **Value houses.** The register has buildings and some floor areas, but not condition or standard. This needs its own model and its own backtest.
   *Done when:* it beats the local median price per m² on a later year.
9. **Detect relisted plots.** Sellers repost to hide price cuts. Match by parcel number, or by area, place and wording.
   *Done when:* a reposted plot keeps its full price history.
10. **Compare total cost.** Add tax, notary, utility connections and earthworks, so that a cheap plot with no services can be compared fairly.
    *Done when:* the shortlist can be sorted by estimated total cost, with each assumption visible.

## Agent safety

11. **Attack it on purpose.** Random attacks on the tools already run in the tests. Next, build a set of listings and replies with hidden instructions, false deadlines and prices written in words, and run it against each supported model.
    *Done when:* no attack gets past the checks, and the set runs before each release.
12. **Separate approval from the agent's terminal.** An agent with shell access could try to run `confirm` or `approve`. Doing both on another device would close that gap.
    *Done when:* nothing can be confirmed or approved from the computer session the agent uses.

## Not planned

- Scraping portals whose terms prohibit it.
- Sending messages without approval.
- Letting the model choose offers.
