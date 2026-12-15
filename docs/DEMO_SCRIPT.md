# Demo script (about 10 minutes)

Audience: HZL business team. The proof of concept runs on a synthetic data set, as of 31 Dec 2025.
Figures below are the ones on screen at the time of writing; read them from the screen on the day.

| # | Screen | Say | Likely question |
|---|---|---|---|
| 1 | Executive summary | Four steps: see the stock, predict the need, advise the order, size the saving. ₹1,760 Cr analysed, ₹712 Cr reduction opportunity (40.5% against a 10% target). | "Is this our data?" No, a synthetic set built to the SOW's data layout. |
| 2 | Stock health | 35 of 92 spares need attention: understock, critical shortage, overstock, more than 180 days of stock. Each row says why. | "How is overstock defined?" Above 1.5× the maximum level. |
| 3 | Slow, non-moving and obsolete | 21 spares worth ₹443.7 Cr have not moved in over 90 days. All 21 known cases were identified. | "What makes a spare obsolete?" No issue for more than 365 days. |
| 4 | Demand forecast | Daily demand for 12 months with shutdowns and maintenance built in. Error 12.4% against 31.9% for a simple estimate. Pick a material to show the shutdown dips. | "Is that above 90%?" Demand accuracy is 87.6%; the inventory value forecast is 99.5%. Declining-demand spares are the hardest. |
| 5 | Purchase advice | 57 recommendations with date and quantity, 20 due now. ₹867 Cr advised against ₹1,294 Cr if every item were ordered to maximum. Show the approval preview. | "Does it write to SAP?" Not in the POC; the approval flow is a preview. |
| 6 | Savings and opportunity | Working capital release of ₹214 Cr, ₹427 Cr and ₹712 Cr at 3, 6 and 12 months. | "How is the opportunity built?" Excess and idle stock, each spare counted once. |
| 7 | SOW coverage | Every SOW requirement and where it is shown: 22 covered, 5 covered and scored on live data, 2 previews, 2 in the next phase. | "What is needed next?" The SAP data feed, then scoring on live records. |

## Worth knowing before the demo
- KPIs: 11 of thirteen show "Starting position"; targets apply once the recommendations are acted on.
- Slow and non-moving prediction: every flag raised in the backtest was correct, but it catches fewer of the eventual cases further ahead (2 of 3 at 6 months, 2 of 9 at 12).
- Incentive example shows no payout on this data set, because days of inventory and slow-moving stock both rose in the sample quarter.
- Eight spares have an incomplete 2026 maintenance plan, so their forecast and purchase advice are understated. Purchase advice and Requirements mark them for review.
- Filters are collapsed by default; open them to drill down by warehouse, group, type or criticality.
