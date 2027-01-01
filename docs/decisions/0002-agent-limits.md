# 2. What the agent may not do

**Context.** The agent reads text written by people with opposing interests, and writes messages with financial consequences. Instructions in a prompt can be argued away. Missing capabilities can't.

**Decision**

- The agent is never told the buyer's budget. It receives the next allowed offer and a reason that doesn't mention the budget.
- Offers come from fixed rules, tested across a wide range of asking prices and budgets.
- The server has no tool to approve or send. Approval happens in the buyer's terminal.
- Every money amount in a draft must be the allowed offer or a seller's price that the buyer confirmed. See [decision 3](0003-confirmed-prices.md).

**Consequences**

- Negotiation is less flexible. The agent can't propose an unusual deal that includes a different figure. The buyer can always write to the seller directly.
- A series of offers that stops at the budget may reveal it indirectly, as it would in any negotiation.
