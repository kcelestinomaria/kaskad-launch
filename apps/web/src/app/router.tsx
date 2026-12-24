import { createBrowserRouter } from 'react-router-dom'
import { Private } from '@/components/sign-in'
import { Shell, NotFound } from './shell'

const page = (load: () => Promise<{ default: React.ComponentType }>) => async () => ({ Component: (await load()).default })
const own = (title: string, why: string, load: () => Promise<{ default: React.ComponentType }>) => async () => {
  const Page = (await load()).default
  return { Component: () => <Private title={title} why={why}><Page /></Private> }
}
const cases = ['Investigations', 'Collect records around a question, note what you find and turn it into a report. Only you can open them.'] as const
const saved = ['Reports', 'Keep a fixed copy of an answer, a scenario or an investigation, then print or export it.'] as const
export const router = createBrowserRouter([{
  element: <Shell />, errorElement: <NotFound crash />,
  children: [
    { path: '/', lazy: page(() => import('@/features/overview')) },
    { path: '/ask', lazy: page(() => import('@/features/ask')) },
    { path: '/intelligence', lazy: page(() => import('@/features/intelligence')) },
    { path: '/investigations', lazy: own(...cases, () => import('@/features/investigations')) },
    { path: '/investigations/:id', lazy: own(...cases, () => import('@/features/investigations/detail')) },
    { path: '/infrastructure', lazy: page(() => import('@/features/infrastructure')) },
    { path: '/exposure', lazy: page(() => import('@/features/exposure')) },
    { path: '/scenarios', lazy: page(() => import('@/features/scenarios')) },
    { path: '/reports', lazy: own(...saved, () => import('@/features/reports')) },
    { path: '/reports/:id', lazy: own(...saved, () => import('@/features/reports/detail')) },
    { path: '/sources', lazy: page(() => import('@/features/sources')) },
    { path: '/account', lazy: page(() => import('@/features/account')) },
    { path: '/pro/:feature?', lazy: page(() => import('@/features/pro')) },
    { path: '*', element: <NotFound /> },
  ],
}])
