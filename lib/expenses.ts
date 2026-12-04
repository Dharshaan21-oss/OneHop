import type { Expense, Member } from '@/types'
export const inr = (n: number) => (n < 0 ? '-' : '') + '₹' + Math.round(Math.abs(n)).toLocaleString('en-IN')
const r2 = (n: number) => Math.round(n * 100) / 100

/** Net = paid − share. Positive: others owe this member. Negative: member owes. */
export function balances(members: Member[], expenses: Expense[]) {
  const t: Record<string, { paid: number; share: number }> = {}
  members.forEach(m => (t[m.id] = { paid: 0, share: 0 }))
  for (const e of expenses) {
    if (t[e.paidBy]) t[e.paidBy].paid += e.amount
    e.split.forEach(id => t[id] && (t[id].share += e.amount / e.split.length))
  }
  return members.map(m => ({ ...m, paid: r2(t[m.id].paid), share: r2(t[m.id].share), net: r2(t[m.id].paid - t[m.id].share) }))
}

/** Greedy settlement: fewest payments that clear every balance. */
export function settle(bal: { id: string; name: string; net: number }[]) {
  const owe = bal.filter(b => b.net < -0.5).map(b => ({ ...b, net: -b.net })).sort((a, b) => b.net - a.net)
  const get = bal.filter(b => b.net > 0.5).map(b => ({ ...b })).sort((a, b) => b.net - a.net)
  const out: { from: string; to: string; amount: number }[] = []
  let i = 0, j = 0
  while (i < owe.length && j < get.length) {
    const x = Math.min(owe[i].net, get[j].net)
    out.push({ from: owe[i].name, to: get[j].name, amount: r2(x) })
    owe[i].net -= x; get[j].net -= x
    if (owe[i].net < 0.5) i++
    if (get[j].net < 0.5) j++
  }
  return out
}
