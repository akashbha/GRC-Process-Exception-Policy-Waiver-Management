import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { getRiskHeatmap, getExceptions, getAlerts } from '../api/client'
import LoadingSpinner from '../components/LoadingSpinner'
import ErrorCard from '../components/ErrorCard'
import { 
  BarChart, Bar, Cell, XAxis, YAxis, 
  CartesianGrid, Tooltip, ResponsiveContainer 
} from 'recharts'

export default function Heatmap() {
  // Query 1: Heatmap values
  const { 
    data: heatmapData, 
    isLoading: loadingHeatmap, 
    error: errorHeatmap 
  } = useQuery({ 
    queryKey: ['heatmap'], 
    queryFn: getRiskHeatmap 
  })

  // Query 2: Active exceptions for supporting analysis
  const { 
    data: exceptionsResponse, 
    isLoading: loadingExceptions, 
    error: errorExceptions 
  } = useQuery({
    queryKey: ['exceptions-active-heatmap'],
    queryFn: () => getExceptions({ status: 'ACTIVE', limit: 600 })
  })

  // Query 3: Alerts for anomaly breakdown
  const { 
    data: alertsResponse, 
    isLoading: loadingAlerts, 
    error: errorAlerts 
  } = useQuery({
    queryKey: ['alerts-heatmap'],
    queryFn: () => getAlerts({ limit: 100 })
  })

  if (loadingHeatmap || loadingExceptions || loadingAlerts) {
    return <LoadingSpinner />
  }

  if (errorHeatmap || errorExceptions || errorAlerts) {
    const fallbackMessage = 'Failed to fetch risk heatmap data.'
    const errorMsg = errorHeatmap?.message || errorExceptions?.message || errorAlerts?.message || fallbackMessage
    return <ErrorCard message={errorMsg} />
  }

  // -------------------------------------------------------------
  // Heatmap configuration
  // -------------------------------------------------------------
  const xLabels = heatmapData?.x_labels ?? ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
  const yLabels = heatmapData?.y_labels ?? ["Access_Exception", "Data_Export_Exception", "Encryption_Waiver", "Firewall_Rule_Exception", "Password_Policy_Exception", "MFA_Exemption"]
  
  // Accept both 'values' and 'z_values' just in case
  const zValues = heatmapData?.values ?? heatmapData?.z_values ?? []
  const flatValues = zValues && zValues.length ? zValues.flat() : []
  const maxVal = flatValues.length ? Math.max(...flatValues, 1) : 1

  const getColor = (val) => {
    const intensity = val / maxVal
    if (intensity === 0)    return "#F9FAFB"
    if (intensity < 0.25)   return "#FEF3C7"
    if (intensity < 0.5)    return "#FCD34D"
    if (intensity < 0.75)   return "#F97316"
    return "#DC2626"
  }

  // -------------------------------------------------------------
  // Data processing: average risk score by type
  // -------------------------------------------------------------
  const activeExceptions = exceptionsResponse?.exceptions ?? []
  const typeScores = {}
  activeExceptions.forEach(e => {
    if (e.type) {
      if (!typeScores[e.type]) {
        typeScores[e.type] = []
      }
      typeScores[e.type].push(e.final_score ?? 0)
    }
  })
  
  const avgData = Object.entries(typeScores)
    .map(([type, scores]) => ({
      type: type.replace(/_/g, " "),
      rawType: type,
      avg: scores.length ? (scores.reduce((a, b) => a + b, 0) / scores.length) : 0
    }))
    .sort((a, b) => b.avg - a.avg)

  // -------------------------------------------------------------
  // Data processing: multi-exception offenders
  // -------------------------------------------------------------
  const requesterMap = {}
  activeExceptions.forEach(e => {
    if (e.requester) {
      requesterMap[e.requester] = (requesterMap[e.requester] ?? 0) + 1
    }
  })
  const offenders = Object.entries(requesterMap)
    .filter(([_, c]) => c >= 3)
    .map(([requester, count]) => ({ requester, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 10)

  // -------------------------------------------------------------
  // Data processing: anomaly breakdown
  // -------------------------------------------------------------
  const alertsList = alertsResponse?.alerts ?? []
  const alertTypeCounts = {}
  alertsList.forEach(a => {
    if (a.alert_type) {
      alertTypeCounts[a.alert_type] = (alertTypeCounts[a.alert_type] ?? 0) + 1
    }
  })
  const anomalyData = Object.entries(alertTypeCounts)
    .map(([type, count]) => ({
      type: type.replace(/_/g, " "),
      count
    }))
    .sort((a, b) => b.count - a.count)

  return (
    <div className="space-y-6">
      {/* SECTION 1: Page header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-800">
          🔥 Risk Concentration Heatmap
        </h1>
        <p className="text-sm text-gray-500 mt-1">
          Darker = more active exceptions at that type × risk level combination.
        </p>
        <hr className="my-4 border-gray-200" />
      </div>

      {/* SECTION 2: Main heatmap card */}
      <div className="bg-white rounded-xl shadow-sm p-5">
        <h3 className="text-base font-semibold text-gray-800 mb-4">
          Risk Concentration Matrix
        </h3>
        
        <div className="overflow-x-auto">
          <div className="min-w-[600px] flex flex-col gap-[3px]">
            {/* Header row */}
            <div 
              className="grid gap-[3px]"
              style={{ gridTemplateColumns: `140px repeat(${xLabels.length}, minmax(0, 1fr))` }}
            >
              <div /> {/* Top-left empty corner */}
              {xLabels.map((xLabel) => (
                <div 
                  key={xLabel} 
                  className="bg-gray-100 text-center text-[12px] font-semibold text-gray-700 py-2 rounded-[4px] uppercase tracking-wider"
                >
                  {xLabel}
                </div>
              ))}
            </div>

            {/* Data rows */}
            {yLabels.map((yLabel, yi) => (
              <div 
                key={yLabel}
                className="grid gap-[3px] items-center"
                style={{ gridTemplateColumns: `140px repeat(${xLabels.length}, minmax(0, 1fr))` }}
              >
                {/* Row label */}
                <div className="text-right text-[12px] font-semibold text-gray-600 pr-3 capitalize py-2 truncate">
                  {yLabel.replace(/_/g, ' ')}
                </div>

                {/* Grid cells */}
                {xLabels.map((xLabel, xi) => {
                  const val = zValues[yi]?.[xi] ?? 0
                  const cellColor = getColor(val)
                  const intensity = val / maxVal
                  const textColorClass = intensity > 0.5 ? 'text-white' : 'text-gray-700'
                  
                  return (
                    <div 
                      key={`${yi}-${xi}`}
                      style={{ backgroundColor: cellColor }}
                      className={`h-16 rounded-[6px] flex items-center justify-center text-[20px] font-bold transition-all hover:scale-[1.02] cursor-pointer shadow-sm ${textColorClass}`}
                      title={`${yLabel.replace(/_/g, ' ')} × ${xLabel}: ${val} exceptions`}
                    >
                      {val}
                    </div>
                  )
                })}
              </div>
            ))}
          </div>
        </div>

        {/* Legend */}
        <div className="mt-4 flex items-center justify-between max-w-sm">
          <span className="text-[11px] text-gray-500 font-medium">0 exceptions</span>
          <div className="flex-1 h-3 mx-3 rounded bg-gradient-to-r from-[#F9FAFB] to-[#DC2626] border border-gray-200"></div>
          <span className="text-[11px] text-gray-500 font-medium">Max ({maxVal})</span>
        </div>
      </div>

      {/* SECTION 3: Two supporting charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* LEFT card */}
        <div className="bg-white rounded-xl shadow-sm p-5">
          <h3 className="text-base font-semibold text-gray-800 mb-4">
            Average Risk Score by Type
          </h3>
          <div className="w-full h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={avgData} margin={{ left: -10, right: 10, top: 10, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                <XAxis 
                  dataKey="type" 
                  tick={{ fontSize: 10 }}
                  angle={-20} 
                  textAnchor="end"
                  height={50} 
                />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip
                  formatter={(v) => [v.toFixed(1), "Avg Score"]}
                  contentStyle={{ borderRadius: '8px', fontSize: '12px' }}
                />
                <Bar dataKey="avg" radius={[4, 4, 0, 0]}>
                  {avgData.map((entry, i) => {
                    const raw = entry.rawType || ""
                    let barColor = "#388E3C"
                    if (raw.includes("Access")) barColor = "#D32F2F"
                    else if (raw.includes("Encryption")) barColor = "#F57C00"
                    else if (raw.includes("Data")) barColor = "#F57C00"
                    else if (raw.includes("Firewall")) barColor = "#F9A825"
                    else if (raw.includes("Password")) barColor = "#F9A825"
                    
                    return <Cell key={`cell-${i}`} fill={barColor} />
                  })}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* RIGHT card */}
        <div className="bg-white rounded-xl shadow-sm p-5 flex flex-col justify-between">
          <div>
            <h3 className="text-base font-semibold text-gray-800 mb-4">
              Multi-Exception Offenders
            </h3>
            
            {offenders.length === 0 ? (
              <div className="text-green-600 text-center py-16 text-sm font-semibold">
                ✅ No offenders found — all requesters have fewer than 3 active exceptions
              </div>
            ) : (
              <div className="w-full h-[230px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={offenders} layout="vertical" margin={{ left: 5, right: 10, top: 5, bottom: 5 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis 
                      dataKey="requester" 
                      type="category" 
                      tick={{ fontSize: 11 }} 
                      width={100} 
                    />
                    <Tooltip contentStyle={{ borderRadius: '8px', fontSize: '12px' }} />
                    <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                      {offenders.map((o, i) => (
                        <Cell 
                          key={`cell-${i}`} 
                          fill={o.count >= 5 ? "#D32F2F" : "#F57C00"} 
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* SECTION 4: Anomaly breakdown card */}
      <div className="bg-white rounded-xl shadow-sm p-5">
        <h3 className="text-base font-semibold text-gray-800 mb-4">
          🎯 Detected Anomalies by Type
        </h3>
        <div className="w-full h-[200px]">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={anomalyData} layout="vertical" margin={{ left: 5, right: 10, top: 5, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis type="number" tick={{ fontSize: 11 }} />
              <YAxis 
                dataKey="type" 
                type="category"
                tick={{ fontSize: 10 }} 
                width={200} 
              />
              <Tooltip contentStyle={{ borderRadius: '8px', fontSize: '12px' }} />
              <Bar dataKey="count" fill="#E30614" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  )
}
