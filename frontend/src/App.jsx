import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import Navbar from './components/Navbar'
import Portfolio from './pages/Portfolio'
import Heatmap from './pages/Heatmap'
import Registry from './pages/Registry'
import AuditReport from './pages/AuditReport'
import { ComplianceProvider } from './contexts/ComplianceContext'
import { AuthProvider } from './contexts/AuthContext'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30000,   // 30 seconds
      refetchOnWindowFocus: false,
    }
  }
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ComplianceProvider>
          <BrowserRouter>
            <div className="flex min-h-screen bg-sg-gray">
              <Navbar />
              <main className="flex-1 ml-60 p-6 overflow-auto">
                <Routes>
                  <Route path="/"         element={<Portfolio />} />
                  <Route path="/heatmap"  element={<Heatmap />} />
                  <Route path="/registry" element={<Registry />} />
                  <Route path="/audit"    element={<AuditReport />} />
                </Routes>
              </main>
            </div>
          </BrowserRouter>
        </ComplianceProvider>
      </AuthProvider>
    </QueryClientProvider>
  )
}
