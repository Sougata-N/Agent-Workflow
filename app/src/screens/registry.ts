export interface NavItem {
  id: string
  label: string
}

export const NAV: NavItem[] = [
  { id: 'overview', label: 'Overview' },
  { id: 'visibility', label: 'Visibility' },
  { id: 'mtd-ytd', label: 'MTD / YTD' },
  { id: 'stock-status', label: 'Stock status' },
  { id: 'idle', label: 'SM / NM / Obsolete' },
  { id: 'forecast', label: 'Demand forecast' },
  { id: 'requirements', label: 'Requirements' },
  { id: 'inventory-forecast', label: 'Inventory forecast' },
  { id: 'pr', label: 'PR advice & workflow' },
  { id: 'criticality', label: 'Criticality' },
  { id: 'alerts', label: 'Alerts' },
  { id: 'planning', label: 'MRP, ROP & duplicates' },
  { id: 'value', label: 'Savings & opportunity' },
  { id: 'budget', label: 'Budget vs actual' },
  { id: 'kpis', label: 'KPIs' },
  { id: 'variable-pay', label: 'Variable pay' },
  { id: 'poc', label: 'POC results' },
  { id: 'notifications', label: 'Notifications' },
  { id: 'milestones', label: 'Milestones' },
  { id: 'reports', label: 'Reports' },
]
