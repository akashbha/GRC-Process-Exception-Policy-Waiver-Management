import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 10000,
})

// Add response interceptor for error handling
api.interceptors.response.use(
  res => res.data,
  err => {
    console.error('API error:', err)
    throw err
  }
)

export const getPortfolioSummary = () =>
  api.get('/risk/portfolio-summary')

export const getExceptions = (params = {}) =>
  api.get('/exceptions', { params })

export const getException = (id) =>
  api.get(`/exceptions/${id}`)

export const getAlerts = (params = {}) =>
  api.get('/alerts', { params })

export const getAlertsSummary = () =>
  api.get('/alerts/summary')

export const getAlertsConsolidated = () =>
  api.get('/alerts/consolidated')

export const getRiskLeaderboard = (params = {}) =>
  api.get('/risk/leaderboard', { params })

export const getRiskHeatmap = () =>
  api.get('/risk/heatmap')

export const getAuditSummary = () =>
  api.get('/reports/audit-summary')

export const getExpiringExceptions = (days = 30) =>
  api.get('/reports/expiring', { params: { days } })

export const getOverdueExceptions = () =>
  api.get('/reports/overdue')

export const resolveAlert = (alertId, resolvedBy) =>
  api.post(`/alerts/${alertId}/resolve`,
           { resolved_by: resolvedBy })

export const revokeException = (id, performedBy, reason) =>
  api.post(`/exceptions/${id}/revoke`,
           { performed_by: performedBy, reason })

export const transitionException = (id, toState, performedBy, notes = "") =>
  api.post(`/exceptions/${id}/transition`, { to_state: toState, performed_by: performedBy, notes })

export const createException = (data) =>
  api.post('/exceptions', data)

export const getSystemHealth = () =>
  api.get('/system/health')

export default api
