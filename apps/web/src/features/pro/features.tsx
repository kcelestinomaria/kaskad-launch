import type { ProFeature } from '@kaskad/shared-types'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { accountQuery } from '@/lib/account'

export const PRO: Record<ProFeature, { title: string; line: string; does: string[]; ask: string }> = {
  watchlist: {
    title: 'Watchlist and alerts', line: 'Name the products you rely on. Hear about it when attackers start using a flaw in one of them.',
    does: ['Choose products and suppliers to watch', 'Get an email when a flaw is confirmed in attacks, with its source', 'Skip the rest: no alert without evidence behind it'],
    ask: 'When did you last find out late that something you use had a serious flaw? What happened?',
  },
  inventory: {
    title: 'Your software list', line: 'Bring the list of software your organisation runs, and see which updates cannot wait.',
    does: ['Upload a spreadsheet of what you run', 'See it matched against known and exploited flaws', 'Sort by what is being attacked now'],
    ask: 'How do you decide today which updates to install first? How long does it take?',
  },
  team: {
    title: 'Team workspaces', line: 'Work on the same investigation with colleagues.',
    does: ['Share investigations and reports with named people', 'Decide who can edit and who can read', 'See who changed what'],
    ask: 'Tell us about the last time you had to share findings like these. How did you do it?',
  },
  reports: {
    title: 'Scheduled reports', line: 'A report on what matters to you, delivered on the day you choose, with your name on it.',
    does: ['Pick a topic, a country or a product', 'Receive it weekly or monthly', 'Add your logo for clients or managers'],
    ask: 'Who do you report to about security, and how did you make the last report?',
  },
  api: {
    title: 'API and integrations', line: 'Bring KASKAD’s linked records into the tools you already use.',
    does: ['Your own key, with higher limits', 'Connections to tools such as MISP and OpenCTI', 'Changes since your last visit, not everything again'],
    ask: 'Which tool would you connect first, and what would you do with the data?',
  },
}

/** A quiet pointer from a free page to the paid feature that continues it. */
export function ProLink({ to, children }: { to: ProFeature; children: string }) {
  if (!useQuery(accountQuery).data?.enabled) return null
  return <Link to={`/pro/${to}`} className="inline-flex w-fit items-center gap-2 text-[14px] text-mute hover:text-ink"><ProTag /><span className="quiet-link">{children}</span></Link>
}
export const ProTag = () => <span className="rounded-[2px] border border-warn/60 px-1 text-[11px] leading-4 font-medium text-warn">Pro</span>
