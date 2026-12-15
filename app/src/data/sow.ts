// Statement of Work coverage: each SOW requirement, the screen that covers it, and an honest status.
// Static by design: it describes what this proof of concept shows, not a computed figure.

export type SowStatus = 'demo' | 'simulated' | 'needs-hzl' | 'not-in-poc'

export const SOW_STATUS: Record<SowStatus, { label: string; tone: 'good' | 'warn' | 'info' | 'neutral' }> = {
  demo: { label: 'Shown on demo data', tone: 'good' },
  simulated: { label: 'Simulated, not connected', tone: 'warn' },
  'needs-hzl': { label: 'Needs HZL input to score', tone: 'info' },
  'not-in-poc': { label: 'Not in this POC', tone: 'neutral' },
}

export interface SowItem {
  requirement: string
  /** Screen ids from the registry. Empty when nothing in the dashboard covers it. */
  screens: string[]
  status: SowStatus
  note?: string
}

export interface SowSection {
  title: string
  items: SowItem[]
}

export const SOW: SowSection[] = [
  {
    title: 'A. Inventory monitoring and control',
    items: [
      {
        requirement: 'Visibility of inventory across units, warehouses and material categories',
        screens: ['visibility', 'overview'],
        status: 'demo',
        note: 'One demo plant, position as of the data date. Real-time needs the SAP feed.',
      },
      { requirement: 'Alerts for overstock, understock, slow-moving and non-moving materials', screens: ['alerts', 'stock-status', 'idle'], status: 'demo' },
      { requirement: 'Pipeline (on-order) inventory tracked to forecast inventory levels', screens: ['inventory-forecast'], status: 'demo' },
      {
        requirement: 'Dashboards for inventory turnover, days on hand, month-to-date and year-to-date',
        screens: ['overview', 'mtd-ytd', 'kpis'],
        status: 'demo',
        note: 'Month and year views show consumption per unit of measure for the one demo plant.',
      },
    ],
  },
  {
    title: 'B. Demand forecasting and planning',
    items: [
      {
        requirement: 'Forecast from consumption history, maintenance and project plans, seasonality, shutdowns and lead times',
        screens: ['forecast'],
        status: 'demo',
      },
      { requirement: 'Forecast adjusted automatically from actual versus forecast deviation', screens: ['forecast'], status: 'demo' },
      { requirement: 'Material requirement forecast for the next 3, 6 and 12 months', screens: ['requirements'], status: 'demo' },
    ],
  },
  {
    title: 'C. Purchase requisition (PR) recommendation',
    items: [
      { requirement: 'When to raise a PR and for what quantity', screens: ['pr'], status: 'demo' },
      { requirement: 'PRs prioritised by criticality and impact on operations', screens: ['criticality', 'pr'], status: 'demo' },
      {
        requirement: 'Integration with the SAP PR module, with workflow-based approval',
        screens: ['pr'],
        status: 'simulated',
        note: 'The approval flow is shown on screen. Nothing is written to SAP.',
      },
      { requirement: 'Alerts for deviation from planned PR timelines or excess stock', screens: ['alerts'], status: 'demo' },
    ],
  },
  {
    title: 'D. Analytics and decision support',
    items: [
      { requirement: 'Dashboards for inventory health', screens: ['overview', 'stock-status'], status: 'demo' },
      { requirement: 'Cost savings through optimised ordering', screens: ['value'], status: 'demo' },
      { requirement: 'Budget versus actual cost in consumption, PR and PO', screens: ['budget'], status: 'demo' },
      { requirement: 'Inventory reduction targets and working capital improvement', screens: ['value', 'milestones'], status: 'demo' },
      {
        requirement: 'Drill-down by material, category and location',
        screens: ['visibility'],
        status: 'demo',
        note: 'Filters at the top of each data screen: warehouse, material group, type, criticality, category.',
      },
    ],
  },
  {
    title: 'KPIs and incentive scheme',
    items: [
      {
        requirement: 'The 13 SOW KPIs with baseline, target and actual',
        screens: ['kpis'],
        status: 'needs-hzl',
        note: 'All 13 are calculated. Several baselines and targets are assumed and marked * for HZL to confirm.',
      },
      {
        requirement: 'Incentive and penalty slabs for days of inventory and slow-moving inventory',
        screens: ['variable-pay'],
        status: 'demo',
        note: 'A worked example of the SOW slab tables. Not a payment instruction.',
      },
    ],
  },
  {
    title: 'Proof of concept: the seven insights',
    items: [
      {
        requirement: 'Month-on-month gross inventory forecast for the next 3 months',
        screens: ['inventory-forecast', 'poc'],
        status: 'demo',
        note: 'Checked against the last three actual months of the demo data.',
      },
      { requirement: 'Overstock inventory, including high holdings', screens: ['stock-status'], status: 'needs-hzl', note: 'Needs HZL-confirmed status labels to score accuracy.' },
      { requirement: 'Understock inventory', screens: ['stock-status'], status: 'needs-hzl', note: 'Needs HZL-confirmed status labels to score accuracy.' },
      { requirement: 'Potential non-moving and slow-moving prediction', screens: ['idle', 'poc'], status: 'demo' },
      { requirement: 'PR creation date and quantity suggestion', screens: ['pr'], status: 'needs-hzl', note: 'Needs the PRs buyers actually raised to score accuracy.' },
      { requirement: 'MRP eligibility from the consumption trend', screens: ['planning'], status: 'needs-hzl', note: 'Needs the HZL MRP-type master to confirm.' },
      { requirement: 'Potential duplicate material codes', screens: ['planning', 'poc'], status: 'demo' },
      {
        requirement: 'Success test: accuracy above 90% and at least 10% inventory reduction opportunity',
        screens: ['poc', 'value'],
        status: 'needs-hzl',
        note: 'The opportunity is identified on demo data. Accuracy on four insights waits for HZL validation.',
      },
    ],
  },
  {
    title: 'Reports, notifications and platform',
    items: [
      { requirement: 'Reports and dashboards for each process and overall', screens: ['reports'], status: 'demo', note: 'Every table exports to CSV.' },
      {
        requirement: 'Push notifications and mail alerts to end users',
        screens: ['notifications'],
        status: 'simulated',
        note: 'Previews of each message with owner and action. Nothing is sent.',
      },
      { requirement: 'Milestone tracking: POC, SAP integration, four quarters and year one', screens: ['milestones'], status: 'demo' },
      { requirement: 'Works within the HZL platform', screens: [], status: 'not-in-poc', note: 'The POC runs as a standalone web page.' },
      { requirement: 'Data availability and buffer to prevent data loss', screens: [], status: 'not-in-poc', note: 'Part of the production build, after SAP integration.' },
    ],
  },
]
