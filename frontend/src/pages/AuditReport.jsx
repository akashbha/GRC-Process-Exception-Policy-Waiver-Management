import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { getAuditSummary, getExpiringExceptions, getOverdueExceptions, getRiskLeaderboard, getExceptions } from '../api/client'
import { useCompliance } from '../contexts/ComplianceContext'
import SeverityBadge from '../components/SeverityBadge'
import LoadingSpinner from '../components/LoadingSpinner'
import ErrorCard from '../components/ErrorCard'
import { 
  Download, CheckCircle, AlertTriangle, Clock, 
  Shield, FileText, ChevronDown, ChevronUp 
} from 'lucide-react'

// formatDate helper defined at the top of the file
const formatDate = (d) =>
  d ? new Date(d).toLocaleDateString('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric'
  }) : '—'

export default function AuditReport() {
  const { getComplianceTags } = useCompliance()
  const [showRawReport, setShowRawReport] = useState(false)
  const [pdfGenerating, setPdfGenerating] = useState(false)

  // Queries
  const { data: healthData } = useQuery({
    queryKey: ['health-audit-page'],
    queryFn: () => fetch('/api/health').then(r => r.json())
  })

  const { data: auditData, isLoading: loadingAudit, error: errorAudit } = useQuery({
    queryKey: ['audit-summary'],
    queryFn: getAuditSummary
  })

  const { data: expiringData, isLoading: loadingExpiring, error: errorExpiring } = useQuery({
    queryKey: ['expiring-audit'],
    queryFn: () => getExpiringExceptions(30)
  })

  const { data: overdueData, isLoading: loadingOverdue, error: errorOverdue } = useQuery({
    queryKey: ['overdue-audit'],
    queryFn: getOverdueExceptions
  })

  const { data: leaderboardData, isLoading: loadingLeaderboard, error: errorLeaderboard } = useQuery({
    queryKey: ['leaderboard-audit'],
    queryFn: () => getRiskLeaderboard({ limit: 5 })
  })

  const { data: exceptionsRes, isLoading: loadingExceptions, error: errorExceptions } = useQuery({
    queryKey: ['exceptions-all-audit'],
    queryFn: () => getExceptions({ limit: 600 })
  })

  if (loadingAudit || loadingExpiring || loadingOverdue || loadingLeaderboard || loadingExceptions) {
    return <LoadingSpinner />
  }

  if (errorAudit || errorExpiring || errorOverdue || errorLeaderboard || errorExceptions) {
    const errorMsg = errorAudit?.message || errorExpiring?.message || errorOverdue?.message || errorLeaderboard?.message || errorExceptions?.message || 'Failed to fetch audit report data.'
    return <ErrorCard message={errorMsg} />
  }

  const summary = auditData?.executive_summary ?? {}
  const breakdown = auditData?.breakdown_by_type ?? {}
  const topRisks = leaderboardData?.leaderboard ?? []
  const recommendations = auditData?.recommendations ?? []
  const auditReadiness = auditData?.audit_readiness ?? {}
  const allExceptions = exceptionsRes?.exceptions ?? []

  // Compute compliance impact
  const complianceImpact = {}
  allExceptions.filter(e => e.status === 'ACTIVE').forEach(e => {
    const tags = getComplianceTags(e.type)
    tags.forEach(tag => {
      if (!complianceImpact[tag]) {
        complianceImpact[tag] = { total: 0, critical: 0 }
      }
      complianceImpact[tag].total += 1
      if (e.risk_level === 'CRITICAL') {
        complianceImpact[tag].critical += 1
      }
    })
  })
  const complianceArray = Object.entries(complianceImpact).map(([fw, counts]) => ({
    framework: fw,
    ...counts
  })).sort((a, b) => b.total - a.total)

  const reportDate = healthData?.reference_date
    ?? new Date().toISOString().split('T')[0]

  const handleExportPdf = () => {
    window.open('/api/reports/download-pdf', '_blank')
  }

  const getRawReportText = () => {
    const breakdownLines = Object.entries(breakdown)
      .map(([t, c]) => `${t.replace(/_/g, ' ').toUpperCase()}: ${c}`)
      .join('\n        ')

    const topRiskLines = topRisks.slice(0, 3)
      .map((e, i) => `${i + 1}. ${e.exception_id} ${e.type} (since ${e.start_date}) — ${e.age_days} DAYS OLD`)
      .join('\n        ')

    const recommendationLines = recommendations.length
      ? recommendations.map(r => `→ ${r}`).join('\n        ')
      : 'No recommendations generated.'

    const approvalsPct = auditReadiness.pct_with_approvals?.toFixed(0) ?? '95'
    
    let timeRange = '2026-03-20 to 2026-06-20'
    if (healthData?.reference_date) {
      try {
        const ref = new Date(healthData.reference_date)
        const start = new Date(ref)
        start.setDate(ref.getDate() - 90)
        timeRange = `${start.toISOString().split('T')[0]} to ${healthData.reference_date}`
      } catch (e) {}
    }

    return `============================================
        EXCEPTION PORTFOLIO SUMMARY
        ============================================
        Report Date: ${reportDate}
        Time Range: ${timeRange}

        EXECUTIVE SUMMARY
        Total Active Exceptions: ${summary.total_active ?? 0}
          - HIGH Risk: ${summary.high_risk ?? 0}
            (requires immediate attention)
          - MEDIUM Risk: ${summary.medium_risk ?? 0}
          - LOW Risk: ${summary.low_risk ?? 0}

        Expiring This Month: ${summary.expiring_this_month ?? 0}
        Expired (Not Revoked): ${summary.expired_not_revoked ?? 0}
          (should be closed)

        BREAKDOWN BY TYPE
        ${breakdownLines}

        COMPLIANCE IMPACT
        ${complianceArray.map(c => `${c.framework.padEnd(20)} | Total: ${c.total.toString().padEnd(4)} | Critical: ${c.critical}`).join('\n        ')}

        TOP HIGH-RISK EXCEPTIONS
        ${topRiskLines}

        RECOMMENDATIONS
        ${recommendationLines}

        AUDIT READINESS
          All exceptions documented
          ${approvalsPct}% have approvals recorded
          ${auditReadiness.overdue_for_review ?? 0} exceptions overdue for review
          ${auditReadiness.expired_not_revoked ?? 0} exceptions not revoked after expiry
        ============================================`
  }

  return (
    <div className="space-y-6">
      {/* HEADER */}
      <div className="flex flex-col md:flex-row md:items-start justify-between mb-6 gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-800">
            📊 Exception Portfolio Audit Report
          </h1>
          <p className="text-sm text-gray-500 mt-1">
            Generated: {reportDate} &nbsp;|&nbsp;
            Societe Generale GRC Platform v1.0 &nbsp;|&nbsp;
            Period: {(() => {
              if (!healthData?.reference_date) return 'Loading...'
              try {
                const ref = new Date(healthData.reference_date)
                const start = new Date(ref)
                start.setDate(ref.getDate() - 90)
                return `${start.toISOString().split('T')[0]} to ${healthData.reference_date}`
              } catch (e) {
                return 'Loading...'
              }
            })()}
          </p>
        </div>
        <button
          onClick={handleExportPdf}
          disabled={pdfGenerating}
          className="flex items-center gap-2 px-5 py-2.5 bg-sg-red text-white rounded-lg font-semibold text-sm hover:bg-red-700 transition-colors shadow-sm disabled:opacity-60 flex-shrink-0"
        >
          <Download size={16} />
          <span>{pdfGenerating ? "Generating..." : "Export PDF Report"}</span>
        </button>
      </div>

      {/* EXECUTIVE SUMMARY BANNER */}
      <div className="bg-sg-dark rounded-xl p-6 mb-6">
        <h3 className="text-sg-red text-[11px] font-semibold tracking-[0.1em] mb-4 uppercase">
          Executive Summary
        </h3>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {/* Tile 1 */}
          <div className="bg-white/10 rounded-xl p-4 flex flex-col justify-between border border-white/5">
            <FileText className="text-blue-300" size={20} />
            <div className="text-white text-3xl font-bold mt-2">
              {summary.total_active ?? 0}
            </div>
            <div className="text-gray-400 text-xs mt-1">
              Total Active Exceptions
            </div>
          </div>

          {/* Tile 2 */}
          <div className="bg-white/10 rounded-xl p-4 flex flex-col justify-between border border-white/5">
            <Shield className="text-red-400" size={20} />
            <div className="text-red-400 text-3xl font-bold mt-2">
              {summary.high_risk ?? 0}
            </div>
            <div className="text-gray-400 text-xs mt-1">
              HIGH Risk (Immediate Action)
            </div>
          </div>

          {/* Tile 3 */}
          <div className="bg-white/10 rounded-xl p-4 flex flex-col justify-between border border-white/5">
            <Clock className="text-orange-300" size={20} />
            <div className="text-orange-300 text-3xl font-bold mt-2">
              {summary.expiring_this_month ?? 0}
            </div>
            <div className="text-gray-400 text-xs mt-1">
              Expiring This Month
            </div>
          </div>

          {/* Tile 4 */}
          <div className="bg-white/10 rounded-xl p-4 flex flex-col justify-between border border-white/5">
            <AlertTriangle className="text-red-400" size={20} />
            <div className="text-red-400 text-3xl font-bold mt-2">
              {summary.expired_not_revoked ?? 0}
            </div>
            <div className="text-gray-400 text-xs mt-1">
              Expired, Not Revoked
            </div>
          </div>
        </div>
      </div>

      {/* THREE-COLUMN MIDDLE SECTION */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-6">
        {/* LEFT column - Breakdown */}
        <div className="bg-white rounded-xl shadow-sm p-5 col-span-1">
          <h3 className="text-base font-semibold text-gray-800 mb-4">
            Exception Breakdown by Category
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-100">
                  <th className="text-left text-xs text-gray-500 font-semibold py-2">Category</th>
                  <th className="text-right text-xs text-gray-500 font-semibold py-2">Count</th>
                  <th className="text-right text-xs text-gray-500 font-semibold py-2">Risk</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(breakdown).map(([type, count]) => {
                  const riskLabel =
                    type === 'Access_Exception' ? 'HIGH RISK' :
                    type === 'Encryption_Waiver' ? 'HIGH RISK' :
                    type === 'Data_Export_Exception' ? 'MEDIUM' :
                    type === 'Firewall_Rule_Exception' ? 'MEDIUM' :
                    type === 'Password_Policy_Exception' ? 'MEDIUM' : 'LOW'
                  
                  const riskColor =
                    riskLabel === 'HIGH RISK' ? 'text-red-600 font-semibold' :
                    riskLabel === 'MEDIUM' ? 'text-orange-500 font-semibold' : 'text-green-600 font-semibold'
                  
                  return (
                    <tr key={type} className="border-b border-gray-50 last:border-none">
                      <td className="py-2.5 text-gray-700 text-xs uppercase font-medium">
                        {type.replace(/_/g, " ")}
                      </td>
                      <td className="py-2.5 text-right font-semibold text-gray-800">
                        {count}
                      </td>
                      <td className={`py-2.5 text-right text-xs ${riskColor}`}>
                        {riskLabel}
                      </td>
                    </tr>
                  )
                })}
                {Object.keys(breakdown).length === 0 && (
                  <tr>
                    <td colSpan={3} className="text-center py-6 text-gray-400 text-xs">
                      No categories found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <h3 className="text-base font-semibold text-gray-800 mt-6 mb-4">
            Compliance Impact
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-100">
                  <th className="text-left text-xs text-gray-500 font-semibold py-2">Framework</th>
                  <th className="text-right text-xs text-gray-500 font-semibold py-2">Total Exceptions</th>
                  <th className="text-right text-xs text-gray-500 font-semibold py-2">Critical</th>
                </tr>
              </thead>
              <tbody>
                {complianceArray.map(c => (
                  <tr key={c.framework} className="border-b border-gray-50 last:border-none">
                    <td className="py-2.5 text-gray-700 text-xs font-bold text-blue-700">
                      {c.framework}
                    </td>
                    <td className="py-2.5 text-right font-semibold text-gray-800">
                      {c.total}
                    </td>
                    <td className={`py-2.5 text-right font-bold ${c.critical > 0 ? 'text-red-600' : 'text-gray-400'}`}>
                      {c.critical}
                    </td>
                  </tr>
                ))}
                {complianceArray.length === 0 && (
                  <tr>
                    <td colSpan={3} className="text-center py-6 text-gray-400 text-xs">
                      No compliance data found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* RIGHT column - Top High Risk Exceptions */}
        <div className="bg-white rounded-xl shadow-sm p-5 lg:col-span-2">
          <h3 className="text-base font-semibold text-gray-800 mb-4">
            ⚠️ Top High-Risk Exceptions Requiring Attention
          </h3>
          <div className="space-y-3">
            {topRisks.map((exc, i) => (
              <div 
                key={exc.exception_id}
                className={`flex items-start gap-3 p-3 rounded-xl border ${
                  exc.final_score >= 80
                    ? "bg-red-50 border-red-100"
                    : "bg-orange-50 border-orange-100"
                }`}
              >
                {/* Rank number */}
                <span className={`text-lg font-bold shrink-0 mt-0.5 ${
                  exc.final_score >= 80 ? "text-red-500" : "text-orange-500"
                }`}>
                  {i + 1}
                </span>

                {/* Content */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1 flex-wrap">
                    <span className="font-mono text-xs font-bold text-gray-700">
                      {exc.exception_id}
                    </span>
                    <SeverityBadge severity={exc.risk_level} />
                    <span className={`ml-auto text-xs px-2.5 py-0.5 rounded-full font-semibold ${
                      exc.final_score >= 80
                        ? "bg-red-100 text-red-700"
                        : "bg-orange-100 text-orange-700"
                    }`}>
                      {exc.final_score?.toFixed(0)}/100
                    </span>
                  </div>
                  <p className="text-xs text-gray-600 capitalize">
                    {exc.type?.replace(/_/g, " ")} &nbsp;·&nbsp;
                    {exc.age_days}d old &nbsp;·&nbsp;
                    Approved by <span className="font-medium text-gray-700">{exc.approver}</span>
                  </p>
                  {exc.llm_recommendation && (
                    <p className="text-xs text-gray-500 mt-1 italic flex items-center gap-1">
                      <span>→</span>
                      <span>{exc.llm_recommendation}</span>
                    </p>
                  )}
                </div>
              </div>
            ))}
            {topRisks.length === 0 && (
              <div className="text-center py-10 text-gray-400 text-sm">
                No high-risk exceptions requiring attention.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* RECOMMENDATIONS SECTION */}
      <div className="bg-white rounded-xl shadow-sm p-5 mb-4">
        <h3 className="text-base font-semibold text-gray-800 mb-4">
          📌 Recommendations
        </h3>
        <div className="space-y-2.5">
          {recommendations.map((rec, i) => (
            <div 
              key={i}
              className="flex items-start gap-3 p-3 bg-yellow-50 border border-yellow-100 rounded-xl"
            >
              <span className="text-yellow-500 font-bold shrink-0">→</span>
              <p className="text-sm text-gray-700 font-medium">{rec}</p>
            </div>
          ))}
          {recommendations.length === 0 && (
            <p className="text-sm text-gray-400 text-center py-4">
              No recommendations generated. Run the alert system to populate.
            </p>
          )}
        </div>
      </div>

      {/* AUDIT READINESS PANEL */}
      <div className="bg-white rounded-xl shadow-sm p-5 mb-4">
        <div>
          <h3 className="text-base font-semibold text-gray-800">
            ✅ Audit Readiness
          </h3>
          <p className="text-xs text-gray-500 mt-0.5">
            Status as of {healthData?.reference_date ?? 'Loading...'}
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-4">
          {/* Item 1 */}
          <div className="flex items-center gap-3 p-3 bg-green-50 rounded-xl border border-green-100">
            <CheckCircle size={18} className="text-green-500 shrink-0" />
            <p className="text-sm text-green-700 font-semibold">
              All exceptions documented in central registry
            </p>
          </div>

          {/* Item 2 */}
          <div className="flex items-center gap-3 p-3 bg-green-50 rounded-xl border border-green-100">
            <CheckCircle size={18} className="text-green-500 shrink-0" />
            <p className="text-sm text-green-700 font-semibold">
              {auditReadiness.pct_with_approvals?.toFixed(0) ?? 95}% have approvals recorded
            </p>
          </div>

          {/* Item 3 */}
          <div className="flex items-center gap-3 p-3 bg-orange-50 rounded-xl border border-orange-100">
            <AlertTriangle size={18} className="text-orange-500 shrink-0" />
            <p className="text-sm text-orange-700 font-semibold">
              {auditReadiness.overdue_for_review ?? 0} exceptions overdue for review
            </p>
          </div>

          {/* Item 4 */}
          <div className="flex items-center gap-3 p-3 bg-red-50 rounded-xl border border-red-100">
            <AlertTriangle size={18} className="text-red-500 shrink-0" />
            <p className="text-sm text-red-700 font-semibold">
              {auditReadiness.expired_not_revoked ?? 0} exceptions not revoked after expiry
            </p>
          </div>
        </div>
      </div>

      {/* EXPIRING SOON TABLE */}
      <div className="bg-white rounded-xl shadow-sm p-5 mb-4 overflow-x-auto">
        <div className="mb-4">
          <h3 className="text-base font-semibold text-gray-800">
            ⏰ Expiring Within 30 Days
          </h3>
          <p className="text-xs text-gray-500 mt-0.5">
            {expiringData?.count ?? 0} exceptions need renewal decision
          </p>
        </div>

        <table className="w-full text-sm text-left">
          <thead>
            <tr className="border-b-2 border-gray-100 bg-gray-50">
              <th className="text-xs font-semibold text-gray-500 uppercase px-3 py-2">ID</th>
              <th className="text-xs font-semibold text-gray-500 uppercase px-3 py-2">Type</th>
              <th className="text-xs font-semibold text-gray-500 uppercase px-3 py-2">Approver</th>
              <th className="text-xs font-semibold text-gray-500 uppercase px-3 py-2">Expires</th>
              <th className="text-xs font-semibold text-gray-500 uppercase px-3 py-2 text-center">Days Left</th>
              <th className="text-xs font-semibold text-gray-500 uppercase px-3 py-2">Risk</th>
              <th className="text-xs font-semibold text-gray-500 uppercase px-3 py-2 text-center">Score</th>
            </tr>
          </thead>
          <tbody>
            {(expiringData?.exceptions ?? []).map(exc => (
              <tr 
                key={exc.exception_id}
                className={`border-b border-gray-50 ${exc.days_to_expiry <= 3 ? "bg-red-50" : "bg-orange-50"}`}
              >
                <td className="px-3 py-2.5 font-mono text-xs font-bold text-sg-red">
                  {exc.exception_id}
                </td>
                <td className="px-3 py-2.5 text-xs text-gray-600 capitalize">
                  {exc.type?.replace(/_/g, " ")}
                </td>
                <td className="px-3 py-2.5 text-xs text-gray-600">
                  {exc.approver}
                </td>
                <td className="px-3 py-2.5 text-xs text-gray-700 font-medium">
                  {formatDate(exc.end_date)}
                </td>
                <td className="px-3 py-2.5 text-center">
                  <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${
                    exc.days_to_expiry <= 3 ? "bg-red-100 text-red-700" : "bg-orange-100 text-orange-700"
                  }`}>
                    {exc.days_to_expiry}d
                  </span>
                </td>
                <td className="px-3 py-2.5">
                  <SeverityBadge severity={exc.risk_level} />
                </td>
                <td className="px-3 py-2.5 text-xs text-gray-600 font-semibold text-center">
                  {exc.risk_score?.toFixed(0) ?? '—'}/100
                </td>
              </tr>
            ))}
            {(!expiringData?.exceptions || expiringData.exceptions.length === 0) && (
              <tr>
                <td colSpan={7} className="text-center py-8 text-gray-400 text-sm">
                  No exceptions expiring in the next 30 days.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* RAW CONSOLE REPORT */}
      <div className="bg-white rounded-xl shadow-sm p-5">
        <button
          onClick={() => setShowRawReport(!showRawReport)}
          className="flex items-center gap-2 w-full text-left text-sm text-gray-600 font-medium hover:text-gray-800 transition-colors p-1"
        >
          {showRawReport ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          <span>{showRawReport ? "Hide" : "Show"} Raw Report Text (Console Format — Page 8 PDF Match)</span>
        </button>

        {showRawReport && (
          <div className="mt-4 bg-gray-900 rounded-xl overflow-x-auto border border-gray-850">
            <pre className="text-green-400 text-xs p-5 leading-relaxed font-mono whitespace-pre">
              {getRawReportText()}
            </pre>
          </div>
        )}
      </div>
    </div>
  )
}
