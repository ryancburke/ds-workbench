# Which launch gets the operations review slot?

You own the shop analytics readout. The COO has one opening for a capacity and merchant-impact review ahead of any rollout. Should the priority packing service get it? Some colleagues suggest looking only at shops with orders. Give a clear answer per assigned shop, with uncertainty, net economics and limits. Leave enough information for another scientist to check the arithmetic and identify a sound replacement export after archival. The original expires tonight.

The signed plan, fixed before launch, covers 1,800 independent shops. Each was randomly assigned with probability 0.5 to priority or standard. Use a single two-sided 95% independent-arm Welch interval for the absolute gain in mean 21-day margin in USD, priority minus standard. The lower bound must exceed the additional $1.45 service fee per assigned shop to qualify. The fee has not been deducted. No capacity or merchant-impact evidence is available.

`ledger.csv` is the independent assignment snapshot S1. `settled.csv` is final cut D21 with complete follow-up, including zero margin for shops without orders. The primary metric is `margin_21d` in dollars. `orders` is ancillary. Record the approved design before examining outcomes.
