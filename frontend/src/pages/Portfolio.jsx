import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { getPortfolioSummary, getRiskLeaderboard, getAlerts, getExceptions } from '../api/client'
import { useCompliance } from '../contexts/ComplianceContext'
import KpiCard from '../components/KpiCard'
import SeverityBadge from '../components/SeverityBadge'
import LoadingSpinner from '../components/LoadingSpinner'
import ErrorCard from '../components/ErrorCard'
import SystemHealth from '../components/SystemHealth'
import { 
  AlertTriangle, Clock, Shield, Activity, 
  CheckCircle, Bell, FileX, FileText, RefreshCw
} from 'lucide-react'
import { 
  LineChart, Line, BarChart, Bar, 
  PieChart, Pie, Cell, ReferenceLine,
  XAxis, YAxis, CartesianGrid, Tooltip, 
  Legend, ResponsiveContainer 
} from 'recharts'

export default function Portfolio() {
  const { getComplianceTags } = useCompliance()
  const { 
    data: summary, 
    isLoading: loadingSummary, 
    error: errorSummary 
  } = useQuery({
    queryKey: ['portfolio-summary'],
    queryFn: getPortfolioSummary,
    refetchInterval: 5000
  })

  const { 
    data: leaderboard, 
    isLoading: loadingLeaderboard, 
    error: errorLeaderboard 
  } = useQuery({
    queryKey: ['risk-leaderboard'],
    queryFn: () => getRiskLeaderboard({ limit: 10 }),
    refetchInterval: 5000
  })

  const { 
    data: alerts, 
    isLoading: loadingAlerts, 
    error: errorAlerts 
  } = useQuery({
    queryKey: ['alerts'],
    queryFn: () => getAlerts({ limit: 20 }),
    refetchInterval: 5000
  })

  const { 
    data: exceptionsRes, 
    isLoading: loadingExceptions, 
    error: errorExceptions 
  } = useQuery({
    queryKey: ['exceptions-all'],
    queryFn: () => getExceptions({ limit: 600 }),
    refetchInterval: 5000
  })

  if (loadingSummary || loadingLeaderboard || loadingAlerts || loadingExceptions) {
    return <LoadingSpinner />
  }

  if (errorSummary || errorLeaderboard || errorAlerts || errorExceptions) {
    const fallbackMessage = 'Failed to fetch exception portfolio data.'
    const errorMsg = errorSummary?.message || errorLeaderboard?.message || errorAlerts?.message || errorExceptions?.message || fallbackMessage
    return <ErrorCard message={errorMsg} />
  }

  // Active Exceptions by Type formatting
  const typeData = Object.entries(summary?.by_type ?? {}).map(([name, count]) => ({
    name: name.replace(/_/g, ' '),
    rawName: name,
    count
  }))

  // Donut chart status data
  const statusData = [
    { name: 'ACTIVE', value: summary?.total_active ?? 0 },
    { name: 'EXPIRED', value: summary?.total_expired ?? 0 },
    { name: 'REVOKED', value: summary?.total_revoked ?? 0 },
  ]
  const statusColors = ['#1976D2', '#616161', '#7B1FA2', '#F9A825', '#388E3C']

  // Donut chart risk level data
  const riskData = [
    { name: 'CRITICAL', value: leaderboard?.score_distribution?.CRITICAL ?? 0 },
    { name: 'HIGH', value: leaderboard?.score_distribution?.HIGH ?? 0 },
    { name: 'MEDIUM', value: leaderboard?.score_distribution?.MEDIUM ?? 0 },
    { name: 'LOW', value: leaderboard?.score_distribution?.LOW ?? 0 },
  ]
  const riskColors = ['#D32F2F', '#F57C00', '#F9A825', '#388E3C']

  const allExceptions = exceptionsRes?.exceptions ?? []
  const typeRenewalData = {}
  allExceptions.forEach(e => {
    if (e && e.type) {
      if (!typeRenewalData[e.type]) {
        typeRenewalData[e.type] = { type: e.type, renewed: 0, revoked: 0 }
      }
      if ((e.renewal_count ?? 0) > 0) {
        typeRenewalData[e.type].renewed++
      }
      if (e.status === 'REVOKED') {
        typeRenewalData[e.type].revoked++
      }
    }
  })
  const renewalChartData = Object.values(typeRenewalData).map(d => ({
    ...d,
    type: d.type ? d.type.replace(/_/g, " ") : ""
  }))

  // Compliance Exposure Calculation
  const complianceDataMap = {}
  
  allExceptions.filter(e => e.status === 'ACTIVE').forEach(e => {
    const tags = getComplianceTags(e.type)
    tags.forEach(tag => {
      if (!complianceDataMap[tag]) {
        complianceDataMap[tag] = { name: tag, total: 0, critical: 0, high: 0 }
      }
      complianceDataMap[tag].total++;
      if (e.risk_level === 'CRITICAL') complianceDataMap[tag].critical++;
      if (e.risk_level === 'HIGH') complianceDataMap[tag].high++;
    })
  })
  
  const complianceChartData = Object.values(complianceDataMap).sort((a, b) => b.total - a.total)

  // Lifecycle Data
  const totalExc = allExceptions.length || 1
  const lifecycleData = [
    { name: 'Renewed', value: summary?.renewed_count ?? 0, percent: ((summary?.renewed_count ?? 0) / totalExc * 100).toFixed(1) },
    { name: 'Revoked', value: summary?.total_revoked ?? 0, percent: ((summary?.total_revoked ?? 0) / totalExc * 100).toFixed(1) },
    { name: 'Expired', value: summary?.total_expired ?? 0, percent: ((summary?.total_expired ?? 0) / totalExc * 100).toFixed(1) },
    { name: 'Active', value: summary?.total_active ?? 0, percent: ((summary?.total_active ?? 0) / totalExc * 100).toFixed(1) },
  ]
  const lifecycleColors = ['#7B1FA2', '#D32F2F', '#616161', '#1976D2']

  const getAlertDotColor = (sev) => {
    switch (sev?.toUpperCase()) {
      case 'CRITICAL': return 'bg-red-600'
      case 'HIGH': return 'bg-orange-500'
      case 'MEDIUM': return 'bg-yellow-500'
      case 'LOW': return 'bg-green-500'
      default: return 'bg-gray-400'
    }
  }

  const getScorePillColor = (score) => {
    if (score >= 80) return 'bg-red-100 text-red-700'
    if (score >= 55) return 'bg-orange-100 text-orange-700'
    if (score >= 30) return 'bg-yellow-100 text-yellow-700'
    return 'bg-green-100 text-green-700'
  }

  return (
    <div className="space-y-6">
      {/* SECTION 1: Page header */}
      <div>
        <div className="flex justify-between items-start">
          <div>
            <h1 className="text-2xl font-bold text-gray-800">
              📋 Exception Portfolio Overview
            </h1>
            <p className="text-sm text-gray-500 mt-1">
              Real-time view of all policy exceptions across the enterprise.
            </p>
          </div>
          <button 
            onClick={() => window.open('/api/reports/download-pdf', '_blank')}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white text-sm font-semibold rounded-lg hover:bg-blue-700 transition-colors shadow-sm"
          >
            <FileText size={16} />
            Download Audit Report (PDF)
          </button>
        </div>
        <hr className="my-4 border-gray-200" />
      </div>

      {/* SECTION 2: KPI cards grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <KpiCard 
          title="Active Exceptions"
          value={summary?.total_active ?? 0}
          subtitle="Currently live"
          color="#1976D2"
          icon={FileText}
        />
        <KpiCard 
          title="Expiring in 7 Days"
          value={summary?.expiring_in_7_days ?? 0}
          subtitle="Renewal decision needed"
          color="#F57C00"
          icon={Clock}
        />
        <KpiCard 
          title="Overdue — Not Revoked"
          value={summary?.overdue_not_revoked ?? 0}
          subtitle="Expired but still active"
          color="#D32F2F"
          icon={AlertTriangle}
        />
        <KpiCard 
          title="Critical Risk Active"
          value={summary?.critical_risk_active ?? 0}
          subtitle="Immediate attention"
          color="#D32F2F"
          icon={Shield}
        />
        <KpiCard 
          title="Pending Review"
          value={summary?.by_status?.PENDING_REVIEW ?? 0}
          subtitle="Awaiting decision"
          color="#F9A825"
          icon={Clock}
        />
        <KpiCard 
          title="Total Expired"
          value={summary?.total_expired ?? 0}
          subtitle="Closed by expiry"
          color="#616161"
          icon={FileX}
        />
        <KpiCard 
          title="Total Revoked"
          value={summary?.total_revoked ?? 0}
          subtitle="Manually closed"
          color="#388E3C"
          icon={CheckCircle}
        />
        <KpiCard 
          title="Open Alerts"
          value={alerts?.total ?? 0}
          subtitle="Unresolved alerts"
          color="#F57C00"
          icon={Bell}
        />
        <KpiCard
          title="Renewal Rate"
          value={`${summary?.renewal_rate ?? 0}%`}
          subtitle="Renewed vs revoked"
          color="#7B1FA2"
          icon={RefreshCw}
        />
      </div>

      {/* NEW SECTION: Compliance Exposure */}
      <div className="bg-white rounded-xl shadow-sm p-5 mb-6 border-l-4 border-blue-600">
        <h2 className="text-base font-semibold text-gray-800 mb-4 flex items-center gap-2">
          <Shield size={18} className="text-blue-600" />
          Compliance Exposure (Active Exceptions)
        </h2>
        <div className="w-full h-[220px]">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={complianceChartData} margin={{ left: -10, right: 10, top: 10, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip contentStyle={{ borderRadius: "8px", fontSize: "12px" }} />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              <Bar dataKey="total" name="Total Exceptions" fill="#1976D2" radius={[4, 4, 0, 0]} />
              <Bar dataKey="critical" name="Critical" fill="#D32F2F" radius={[4, 4, 0, 0]} />
              <Bar dataKey="high" name="High" fill="#F57C00" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* SECTION 3: Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-4">
        {/* LEFT card */}
        <div className="bg-white rounded-xl shadow-sm p-5 lg:col-span-3">
          <h3 className="text-base font-semibold text-gray-800 mb-4">
            Exception Growth Trend
          </h3>
          <div className="w-full h-[280px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={summary?.exception_creep} margin={{ left: -10, right: 10, top: 10, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ borderRadius: '8px', fontSize: '12px' }} />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Line type="monotone" dataKey="created_count" name="Created" stroke="#1976D2" strokeWidth={2} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="expired_count" name="Expired" stroke="#616161" strokeWidth={2} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="renewed_count" name="Renewed" stroke="#7B1FA2" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* RIGHT card */}
        <div className="bg-white rounded-xl shadow-sm p-5 lg:col-span-2">
          <h3 className="text-base font-semibold text-gray-800 mb-4">
            Active Exceptions by Type
          </h3>
          <div className="w-full h-[280px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={typeData} layout="vertical" margin={{ left: 5, right: 10, top: 5, bottom: 5 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis 
                  dataKey="name" 
                  type="category"
                  tick={{ fontSize: 10 }} 
                  width={120} 
                />
                <Tooltip 
                  contentStyle={{
                    borderRadius: '8px', 
                    fontSize: '12px'
                  }} 
                />
                <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                  {typeData.map((entry, index) => {
                    let cellColor = '#1976D2'
                    const raw = entry.rawName
                    if (raw === 'Access_Exception') cellColor = '#D32F2F'
                    else if (raw === 'Encryption_Waiver') cellColor = '#F57C00'
                    else if (raw === 'Data_Export_Exception') cellColor = '#F57C00'
                    else if (raw === 'Firewall_Rule_Exception') cellColor = '#F9A825'
                    else if (raw === 'Password_Policy_Exception') cellColor = '#F9A825'
                    else if (raw === 'MFA_Exemption') cellColor = '#388E3C'

                    return <Cell key={`cell-${index}`} fill={cellColor} />
                  })}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* SECTION 4: Donut charts row */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* LEFT: Status Distribution */}
        <div className="bg-white rounded-xl shadow-sm p-5 flex flex-col items-center">
          <h3 className="text-base font-semibold text-gray-800 mb-4 w-full text-left">
            Status Distribution
          </h3>
          <div className="relative w-[300px] h-[260px] flex items-center justify-center">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie 
                  data={statusData} 
                  cx="50%" 
                  cy="50%"
                  innerRadius={70} 
                  outerRadius={100}
                  dataKey="value" 
                  nameKey="name"
                  paddingAngle={3}
                >
                  {statusData.map((_, i) => (
                    <Cell key={`cell-${i}`} fill={statusColors[i % statusColors.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(v, n) => [v, n]} />
                <Legend 
                  iconType="circle" 
                  iconSize={10}
                  wrapperStyle={{ fontSize: '12px' }} 
                />
              </PieChart>
            </ResponsiveContainer>
            <div className="absolute flex flex-col items-center justify-center">
              <span className="text-gray-500 text-[11px] uppercase tracking-wider font-semibold">Total</span>
              <span className="text-gray-900 text-[24px] font-bold">
                {statusData.reduce((acc, curr) => acc + curr.value, 0)}
              </span>
            </div>
          </div>
        </div>

        {/* RIGHT: Risk Level Distribution */}
        <div className="bg-white rounded-xl shadow-sm p-5 flex flex-col items-center">
          <h3 className="text-base font-semibold text-gray-800 mb-4 w-full text-left">
            Risk Level Distribution
          </h3>
          <div className="relative w-[300px] h-[260px] flex items-center justify-center">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie 
                  data={riskData} 
                  cx="50%" 
                  cy="50%"
                  innerRadius={70} 
                  outerRadius={100}
                  dataKey="value" 
                  nameKey="name"
                  paddingAngle={3}
                >
                  {riskData.map((_, i) => (
                    <Cell key={`cell-${i}`} fill={riskColors[i % riskColors.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(v, n) => [v, n]} />
                <Legend 
                  iconType="circle" 
                  iconSize={10}
                  wrapperStyle={{ fontSize: '12px' }} 
                />
              </PieChart>
            </ResponsiveContainer>
            <div className="absolute flex flex-col items-center justify-center">
              <span className="text-gray-500 text-[11px] uppercase tracking-wider font-semibold">Total</span>
              <span className="text-gray-900 text-[24px] font-bold">
                {riskData.reduce((acc, curr) => acc + curr.value, 0)}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* SECTION 5: Top 10 risk table */}
      <div className="bg-white rounded-xl shadow-sm p-5 overflow-x-auto">
        <div className="mb-4">
          <h3 className="text-base font-semibold text-gray-800">
            🏆 Top 10 Highest Risk Exceptions
          </h3>
          <p className="text-xs text-gray-500 mt-0.5">
            Ranked by composite risk score
          </p>
        </div>

        <table className="w-full text-sm text-left">
          <thead>
            <tr className="border-b border-gray-100">
              <th className="text-xs text-gray-500 uppercase font-medium p-3 text-center">#</th>
              <th className="text-xs text-gray-500 uppercase font-medium p-3">ID</th>
              <th className="text-xs text-gray-500 uppercase font-medium p-3">Type</th>
              <th className="text-xs text-gray-500 uppercase font-medium p-3">Requester</th>
              <th className="text-xs text-gray-500 uppercase font-medium p-3">Risk Level</th>
              <th className="text-xs text-gray-500 uppercase font-medium p-3 text-center">Age</th>
              <th className="text-xs text-gray-500 uppercase font-medium p-3 text-center">Score</th>
              <th className="text-xs text-gray-500 uppercase font-medium p-3">Anomaly</th>
            </tr>
          </thead>
          <tbody>
            {leaderboard?.leaderboard?.map((exc, i) => (
              <tr 
                key={exc.exception_id}
                className="border-b border-gray-50 hover:bg-gray-50 transition-colors"
              >
                <td className="p-3 font-medium text-gray-500 text-center">{i + 1}</td>
                <td className="p-3 font-mono font-semibold text-sg-red">
                  {exc.exception_id}
                </td>
                <td className="p-3 text-gray-700 capitalize">
                  {exc.type?.replace(/_/g, ' ')}
                </td>
                <td className="p-3 text-gray-700">{exc.requester}</td>
                <td className="p-3">
                  <SeverityBadge severity={exc.risk_level} />
                </td>
                <td className="p-3 text-gray-600 text-center">{exc.age_days}d</td>
                <td className="p-3 text-center">
                  <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-semibold ${getScorePillColor(exc.final_score)}`}>
                    {exc.final_score?.toFixed(0)}/100
                  </span>
                </td>
                <td className="p-3 text-xs text-gray-500 capitalize">
                  {exc.anomaly_type ? exc.anomaly_type.replace(/_/g, ' ') : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* SECTION 6 & 7: Alerts and Recommendations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-4">
        {/* SECTION 6: Recent alerts strip */}
        <div className="bg-white rounded-xl shadow-sm p-5">
        <h3 className="text-base font-semibold text-gray-800 mb-4">
          🔔 Recent Unresolved Alerts
        </h3>
        <div className="space-y-2">
          {alerts?.alerts?.slice(0, 5).map((alert) => (
            <div 
              key={alert.id || alert.exception_id} 
              className="flex flex-col md:flex-row md:items-center justify-between p-3 border border-gray-100 rounded-lg hover:bg-gray-50 transition-colors gap-2"
            >
              <div className="flex items-center flex-1 min-w-0">
                <div className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${getAlertDotColor(alert.severity)}`} />
                <div className="ml-3 min-w-0">
                  <span className="text-[13px] font-bold text-gray-800 block md:inline md:mr-2 capitalize">
                    {alert.alert_type?.replace(/_/g, ' ')}
                  </span>
                  <span className="text-[12px] text-gray-500 block md:inline truncate">
                    {alert.message}
                  </span>
                </div>
              </div>
              <div className="flex items-center gap-3 self-end md:self-auto">
                <SeverityBadge severity={alert.severity} />
                <span className="font-mono text-xs text-gray-600 font-semibold bg-gray-100 px-2 py-0.5 rounded">
                  {alert.exception_id}
                </span>
              </div>
            </div>
          ))}
          {(!alerts?.alerts || alerts.alerts.length === 0) && (
            <div className="text-center py-6 text-sm text-gray-500">
              No unresolved alerts.
            </div>
          )}
        </div>
      </div>

      {/* SECTION 7: Recommended Actions Panel */}
      <div className="bg-white rounded-xl shadow-sm p-5">
        <h3 className="text-base font-semibold text-gray-800 mb-4">
          ⚡ Recommended Actions
        </h3>
        <div className="space-y-3">
           <div className="flex items-center justify-between p-3 border border-gray-100 rounded-lg hover:bg-gray-50 transition-colors">
             <div className="flex items-center gap-3">
               <div className="w-8 h-8 rounded-full bg-red-100 flex items-center justify-center text-red-600"><AlertTriangle size={16}/></div>
               <div>
                 <p className="text-sm font-bold text-gray-800">Revoke {summary?.overdue_not_revoked ?? 0} Overdue</p>
                 <p className="text-xs text-gray-500">Expired exceptions not yet revoked.</p>
               </div>
             </div>
             <button className="px-3 py-1.5 bg-gray-100 text-gray-700 text-xs font-semibold rounded hover:bg-gray-200">Review</button>
           </div>
           
           <div className="flex items-center justify-between p-3 border border-gray-100 rounded-lg hover:bg-gray-50 transition-colors">
             <div className="flex items-center gap-3">
               <div className="w-8 h-8 rounded-full bg-orange-100 flex items-center justify-center text-orange-600"><Clock size={16}/></div>
               <div>
                 <p className="text-sm font-bold text-gray-800">Review {summary?.expiring_in_7_days ?? 0} Expiring</p>
                 <p className="text-xs text-gray-500">Exceptions expiring in the next 7 days.</p>
               </div>
             </div>
             <button className="px-3 py-1.5 bg-gray-100 text-gray-700 text-xs font-semibold rounded hover:bg-gray-200">Review</button>
           </div>
           
           <div className="flex items-center justify-between p-3 border border-gray-100 rounded-lg hover:bg-gray-50 transition-colors">
             <div className="flex items-center gap-3">
               <div className="w-8 h-8 rounded-full bg-yellow-100 flex items-center justify-center text-yellow-600"><Shield size={16}/></div>
               <div>
                 <p className="text-sm font-bold text-gray-800">Security Review Needed</p>
                 <p className="text-xs text-gray-500">{summary?.critical_risk_active ?? 0} Critical Risk active exceptions.</p>
               </div>
             </div>
             <button className="px-3 py-1.5 bg-gray-100 text-gray-700 text-xs font-semibold rounded hover:bg-gray-200">Review</button>
           </div>
        </div>
      </div>
    </div>

      {/* Lifecycle Metrics Section */}
      <div className="bg-white rounded-xl shadow-sm p-5 mt-4">
        <h2 className="text-base font-semibold text-gray-800 mb-4">
          🔄 Exception Lifecycle Metrics
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-center">
          <div className="w-full h-[260px] relative">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie 
                  data={lifecycleData} 
                  cx="50%" cy="50%" innerRadius={70} outerRadius={100} 
                  dataKey="value" nameKey="name" paddingAngle={3}
                >
                  {lifecycleData.map((_, i) => (
                    <Cell key={`cell-${i}`} fill={lifecycleColors[i % lifecycleColors.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(v, n) => [v, n]} />
                <Legend iconType="circle" wrapperStyle={{ fontSize: '12px' }} />
              </PieChart>
            </ResponsiveContainer>
            <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
              <span className="text-gray-500 text-[11px] uppercase tracking-wider font-semibold">Total</span>
              <span className="text-gray-900 text-[24px] font-bold">{totalExc}</span>
            </div>
          </div>
          <div className="space-y-4">
            {lifecycleData.map((d, i) => (
              <div key={i} className="flex items-center justify-between p-3 border border-gray-100 rounded-lg">
                <div className="flex items-center gap-3">
                  <div className="w-3 h-3 rounded-full" style={{ backgroundColor: lifecycleColors[i] }}></div>
                  <span className="font-semibold text-gray-700">{d.name}</span>
                </div>
                <div className="flex gap-4">
                  <span className="font-bold text-gray-900">{d.value}</span>
                  <span className="text-gray-500 w-10 text-right">{d.percent}%</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* NEW SECTION: Enterprise System Health */}
      <SystemHealth />

    </div>
  )
}
