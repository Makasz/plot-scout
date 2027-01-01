# 3. Advice only on prices the buyer confirmed

**Context.** The agent enters listings and the seller's replies, and then asks for advice. Advice depends on the budget: above a certain price the answer changes from an offer to "wait". An agent following hidden instructions could enter invented counter-offers, watch the answer flip and close in on the budget. In a test, 13 calls recovered it to within about 300 zł. An invented price also counted as the seller's own, so a draft could quote it.

Hiding a value isn't enough. Nothing the agent controls may change an answer that depends on it.

**Options**

- *Limit the number of questions.* Slows the search down, but each answer still leaks.
- *Make the answers vaguer.* The same, and the advice gets worse for an honest agent.
- *Ask the buyer to confirm the inputs.* Costs the buyer one command per new price.

**Decision.** The buyer confirms the seller's price, the plot's area, its zoning and its parcel number together, in the terminal. Advice uses only the latest confirmed set. If the agent changes any of them, it gets no advice until the buyer confirms again. All four are covered because area, zoning and parcel change the value range, which would reveal the budget in the same way.

**Evidence.** A test plays the same random attack against two buyers with different budgets and requires every answer to be identical. It fails without the rule.

**Consequences**

- One more step for the buyer, at a moment when they should be reading the seller's answer anyway.
- Each confirmed price still gives one honest answer, and a run of real offers that stops reveals roughly where the limit is.
- It protects against invented input, not against a buyer who confirms without reading.
