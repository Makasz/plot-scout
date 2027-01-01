# 1. Nearby sales instead of a trained model

**Context.** A plot can be valued with a trained regression model, or by weighting similar recent sales nearby, as an appraiser would.

**Decision.** Take the 12 most similar sales, weighted by distance, age and size, and read the range from their weighted price per square metre. Only sales with the same zoning count. With fewer than five, give no value.

**Evidence.** Ten combinations of weights and neighbour counts were tried on 500 sales from 2025. Median error stayed between 13.7% and 14.8%, so the settings matter little. The range uses the 5th and 95th percentiles, because the 10th and 90th held only 73% of prices. The 2026 figures in the README were measured afterwards, without further changes.

**Consequences**

- Every value comes with sales a buyer can quote to a seller. A regression coefficient doesn't help in a negotiation.
- There is nothing to train or monitor, and new data takes effect on refresh.
- Error is limited by what the register leaves out. Slope, access and utilities are the features most worth adding next.
