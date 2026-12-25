// colours and short names used across the screens
const SECTORS = { 'Real Estate and Construction': '#6B5B4E', 'Food and Agriculture': '#4E7D2D', 'Consumer Goods': '#7A4FA3', 'Industrial Goods and Manufacturing': '#2D6A8E',
  'Business Services': '#3558B8', 'Financial Services': '#0F6B62', 'Retail': '#A23B72', 'Chemicals and Materials': '#8A6A12', 'Energy': '#B0452B', 'Healthcare': '#B03A5B',
  'Environment': '#3C7450', 'Travel and Hospitality': '#8C4F88', 'Enterprise Infrastructure': '#4A5A9A', 'Auto': '#B4541A', 'Enterprise Applications': '#5B4FB0', 'Energy Tech': '#96501F' }
const MORE = ['#2D6A8E', '#7A4FA3', '#4E7D2D', '#B4541A', '#0F6B62', '#A23B72', '#3558B8', '#8A6A12']
export function sectorColor(s) {
  if (!s) return '#5F6D7C'
  if (SECTORS[s]) return SECTORS[s]
  let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) >>> 0
  return MORE[h % MORE.length]
}
export const initials = n => { const w = n.replace(/[^\p{L}\p{N} ]/gu, ' ').trim().split(/\s+/); return ((w[0]?.[0] || '') + (w[1]?.[0] || '')).toUpperCase() || '?' }
// the three-year verdict where there is one, else the one-year rough screen
export const STAGE = { 'Mainboard – Profitability Route': ['Mainboard', 'good'], 'BSE SME': ['BSE SME', 'hot'], 'NSE Emerge (SME)': ['NSE Emerge', 'hot'], 'Not Eligible': ['Not eligible', ''],
  'Insufficient Data': ['More data needed', ''], 'Mainboard-scale': ['Mainboard-scale', 'good'], 'SME-scale': ['SME-scale', 'hot'] }
export const shades = ['var(--s1)', 'var(--s2)', 'var(--s3)', 'var(--s4)', 'var(--s5)']
export const shadeInk = ['var(--ink)', 'var(--ink)', '#0B1420', '#fff', '#fff']
