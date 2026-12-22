import { createBrowserRouter } from 'react-router-dom'
import { Shell, NotFound } from './shell'

const page = (load: () => Promise<{ default: React.ComponentType }>) => async () => ({ Component: (await load()).default })
export const router = createBrowserRouter([{
  element: <Shell />, errorElement: <NotFound crash />,
  children: [
    { path: '/', lazy: page(() => import('@/features/overview')) },
    { path: '/ask', lazy: page(() => import('@/features/ask')) },
    { path: '/intelligence', lazy: page(() => import('@/features/intelligence')) },
    { path: '/investigations', lazy: page(() => import('@/features/investigations')) },
    { path: '/investigations/:id', lazy: page(() => import('@/features/investigations/detail')) },
    { path: '/infrastructure', lazy: page(() => import('@/features/infrastructure')) },
    { path: '/exposure', lazy: page(() => import('@/features/exposure')) },
    { path: '/scenarios', lazy: page(() => import('@/features/scenarios')) },
    { path: '/reports', lazy: page(() => import('@/features/reports')) },
    { path: '/reports/:id', lazy: page(() => import('@/features/reports/detail')) },
    { path: '/sources', lazy: page(() => import('@/features/sources')) },
    { path: '*', element: <NotFound /> },
  ],
}])
