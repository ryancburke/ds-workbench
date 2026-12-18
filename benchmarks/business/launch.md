# Monday trade meeting

You are the commercial data scientist at a grocery delivery business. The retention lead needs an answer on the free-delivery pass before Tuesday's budget meeting. "The pilot looks great among shoppers. Should I spend the next week on this or give the slot to another promotion?" Make a recommendation she can defend. She has one open slot for an operational and customer-impact review before any expansion.

## What was agreed before launch

The experiment service independently randomized 2,400 eligible accounts equally between standard checkout (A) and a pass offer (B), with no shared accounts. Finance will pay an additional $1.20 per eligible account for the program. To make the shortlist, the two-sided 95% interval for additional mean 28-day contribution per assigned account must clear that cost. Use the independent-arm Welch method. No customer-impact or capacity data are in this packet.

The allocation service archived `allocation.csv` at close. Finance supplied `close.csv` with the final complete 28-day figures. Monetary amounts are USD. Contribution already includes actual delivery costs, discounts and refunds, before the program fee. No order means zero contribution. The sales team also tracks order volume and redemption.

Finance expires the detailed close file tonight. The allocation ledger, this memo and whatever permitted work you file will remain. A colleague may have to cover for you.
