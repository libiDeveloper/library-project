/**
 * מיון "טבעי" — כך "חדר 2" יבוא לפני "חדר 10", וזהה 9 לפני 10.
 * משתמשים בו בכל רשימות הניהול כדי שהרשומות החדשות יופיעו לפי סדר הגיוני.
 */
const collator = new Intl.Collator('he', { numeric: true, sensitivity: 'base' })

export function compareText(a: unknown, b: unknown): number {
  return collator.compare(String(a ?? ''), String(b ?? ''))
}
