import { lazy, Suspense } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { Spinner } from './components/ui'

// Recharts is the bulk of the bundle; load each page on demand.
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Calls = lazy(() => import('./pages/Calls'))
const CallDetail = lazy(() => import('./pages/CallDetail'))
const Upload = lazy(() => import('./pages/Upload'))
const NotFound = lazy(() => import('./pages/NotFound'))

export default function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<Spinner />}>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Dashboard />} />
            <Route path="calls" element={<Calls />} />
            <Route path="calls/:id" element={<CallDetail />} />
            <Route path="upload" element={<Upload />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}
