import React, { useState, useMemo } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { getExceptions, getException, getAlerts, revokeException, transitionException } from '../api/client'
import { useCompliance } from '../contexts/ComplianceContext'
import { useAuth } from '../contexts/AuthContext'
import SeverityBadge from '../components/SeverityBadge'
import LoadingSpinner from '../components/LoadingSpinner'
import CreateExceptionModal from '../components/CreateExceptionModal'
import { 
  Search, RefreshCw, X, ChevronRight, Plus,
  AlertTriangle, Clock, Shield, FileText, CheckCircle 
} from 'lucide-react'

// formatDate helper defined at the top of the file
const formatDate = (d) =>
  d ? new Date(d).toLocaleDateString('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric'
  }) : '—'

export default function Registry() {
  const { getComplianceTags } = useCompliance()
  const { role, isRequester, isAuditor, isSecurityLead, isApprover } = useAuth()
  
  const [searchQuery, setSearchQuery] = useState("")
  const [statusFilter, setStatusFilter] = useState("")
  const [riskFilter, setRiskFilter] = useState("")
  const [typeFilter, setTypeFilter] = useState("")
  const [overdueOnly, setOverdueOnly] = useState(false)
  const [selectedId, setSelectedId] = useState(null)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [showRevokeConfirm, setShowRevokeConfirm] = useState(false)
  const [isCreateOpen, setIsCreateOpen] = useState(false)

  const queryClient = useQueryClient()

  // Data fetching
  const { data: exceptionsData, isLoading, refetch } = useQuery({
    queryKey: ['exceptions', statusFilter, riskFilter, typeFilter],
    queryFn: () => getExceptions({
      status: statusFilter || undefined,
      risk_level: riskFilter || undefined,
      type: typeFilter || undefined,
      limit: 600,
    })
  })

  const { data: detailData, isLoading: loadingDetail } = useQuery({
    queryKey: ['exception-detail', selectedId],
    queryFn: () => getException(selectedId),
    enabled: !!selectedId,
  })

  // Revoke Mutation
  const revokeMutation = useMutation({
    mutationFn: ({ id, reason }) => revokeException(id, role, reason),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['exceptions'] })
      queryClient.invalidateQueries({ queryKey: ['exception-detail', selectedId] })
      queryClient.invalidateQueries({ queryKey: ['portfolio-summary'] })
      setShowRevokeConfirm(false)
      setDrawerOpen(false)
      alert("Exception revoked successfully.")
    }
  })

  // Transition Mutation
  const transitionMutation = useMutation({
    mutationFn: ({ id, toState, notes }) => transitionException(id, toState, role, notes),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['exceptions'] })
      queryClient.invalidateQueries({ queryKey: ['exception-detail', selectedId] })
      queryClient.invalidateQueries({ queryKey: ['portfolio-summary'] })
      alert("Status updated successfully.")
    },
    onError: (err) => {
      alert("Failed to update status: " + err.message)
    }
  })

  // Derived data (filtering + search)
  const allExceptions = exceptionsData?.exceptions ?? []

  const filtered = useMemo(() => {
    let rows = allExceptions
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase()
      rows = rows.filter(e =>
        e.exception_id?.toLowerCase().includes(q) ||
        e.requester?.toLowerCase().includes(q) ||
        e.approver?.toLowerCase().includes(q) ||
        e.type?.toLowerCase().includes(q) ||
        e.justification?.toLowerCase().includes(q)
      )
    }
    if (overdueOnly) {
      rows = rows.filter(e => e.is_overdue === 1)
    }
    return rows
  }, [allExceptions, searchQuery, overdueOnly])

  // Helper functions
  const getScoreColor = (score) => {
    if (score >= 80) return "bg-red-100 text-red-700 font-semibold"
    if (score >= 55) return "bg-orange-100 text-orange-700 font-semibold"
    if (score >= 30) return "bg-yellow-100 text-yellow-700"
    return "bg-green-100 text-green-700"
  }

  const getRowBg = (status, isOverdue) => {
    if (isOverdue) return "bg-red-50"
    switch(status) {
      case "EXPIRED":         return "bg-orange-50"
      case "REVOKED":         return "bg-purple-50"
      case "PENDING_REVIEW":  return "bg-blue-50"
      default:                return "bg-white"
    }
  }

  const openDrawer = (exceptionId) => {
    setSelectedId(exceptionId)
    setDrawerOpen(true)
  }

  const closeDrawer = () => {
    setDrawerOpen(false)
    setSelectedId(null)
    setShowRevokeConfirm(false)
  }

  // Details variables
  const exc = detailData?.exception
  const risk = detailData?.risk
  const hist = detailData?.lifecycle_history
  const alts = detailData?.alerts

  return (
    <div className="space-y-6">
      {/* HEADER */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-800">
            📂 Exception Registry
          </h1>
          <p className="text-sm text-gray-500 mt-1">
            Browse, filter and manage all policy exceptions
          </p>
        </div>
        <div className="flex gap-3">
          <button 
            onClick={() => refetch()}
            className="flex items-center gap-2 px-4 py-2 bg-white border border-gray-200 rounded-lg text-sm text-gray-600 hover:bg-gray-50 transition-colors"
          >
            <RefreshCw size={14} /> Refresh
          </button>
          {(!isAuditor) && (
            <button 
              onClick={() => setIsCreateOpen(true)}
              className="flex items-center gap-2 px-4 py-2 bg-sg-red text-white rounded-lg text-sm font-medium hover:bg-red-700 transition-colors"
            >
              <Plus size={16} /> Create Exception
            </button>
          )}
        </div>
      </div>

      {/* FILTER BAR */}
      <div className="bg-white rounded-xl shadow-sm p-4 mb-4">
        {/* ROW 1 — Search bar */}
        <div className="relative">
          <Search size={16} className="absolute left-3.5 top-3.5 text-gray-400" />
          <input
            type="text"
            placeholder="Search by ID, requester, approver, type or justification..."
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            className="w-full pl-10 pr-4 py-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-sg-red/20 focus:border-sg-red"
          />
        </div>

        {/* ROW 2 — filters and count */}
        <div className="flex flex-wrap gap-3 mt-3 items-center">
          <select 
            value={statusFilter}
            onChange={e => setStatusFilter(e.target.value)}
            className="px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-sg-red/20"
          >
            <option value="">All Statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="EXPIRED">Expired</option>
            <option value="REVOKED">Revoked</option>
            <option value="PENDING_REVIEW">Pending Review</option>
            <option value="RENEWAL_REQUESTED">Renewal Requested</option>
          </select>

          <select 
            value={riskFilter}
            onChange={e => setRiskFilter(e.target.value)}
            className="px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-sg-red/20"
          >
            <option value="">All Risk Levels</option>
            <option value="CRITICAL">Critical</option>
            <option value="HIGH">High</option>
            <option value="MEDIUM">Medium</option>
            <option value="LOW">Low</option>
          </select>

          <select 
            value={typeFilter}
            onChange={e => setTypeFilter(e.target.value)}
            className="px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-sg-red/20"
          >
            <option value="">All Types</option>
            <option value="Access_Exception">Access Exception</option>
            <option value="Password_Policy_Exception">Password Policy Exception</option>
            <option value="Data_Export_Exception">Data Export Exception</option>
            <option value="Firewall_Rule_Exception">Firewall Rule Exception</option>
            <option value="Encryption_Waiver">Encryption Waiver</option>
            <option value="MFA_Exemption">MFA Exemption</option>
          </select>

          <label className="flex items-center gap-2 cursor-pointer text-sm text-gray-600 select-none">
            <input 
              type="checkbox"
              checked={overdueOnly}
              onChange={e => setOverdueOnly(e.target.checked)}
              className="w-4 h-4 rounded accent-sg-red" 
            />
            <span>Overdue only</span>
          </label>

          {(statusFilter || riskFilter || typeFilter || overdueOnly || searchQuery) && (
            <button 
              onClick={() => {
                setStatusFilter("")
                setRiskFilter("")
                setTypeFilter("")
                setOverdueOnly(false)
                setSearchQuery("")
              }}
              className="flex items-center gap-1 px-3 py-2 text-xs text-gray-500 hover:text-gray-700 transition-colors"
            >
              <X size={12} /> Clear filters
            </button>
          )}

          <span className="ml-auto text-sm text-gray-500">
            Showing <strong className="text-gray-800">{filtered.length}</strong> of <strong className="text-gray-800">{allExceptions.length}</strong> exceptions
          </span>
        </div>
      </div>

      {/* MAIN TABLE */}
      <div className="bg-white rounded-xl shadow-sm overflow-hidden">
        {isLoading ? (
          <div className="p-12"><LoadingSpinner /></div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b-2 border-gray-100 bg-gray-50">
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">ID</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Type</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Requester</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Approver</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Start</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">End</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Status</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Risk Level</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider text-center">Age</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider text-center">Score</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider">Anomaly</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold text-gray-500 uppercase tracking-wider text-center">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map(exc => (
                  <tr 
                    key={exc.exception_id}
                    className={`border-b border-gray-50 hover:bg-gray-50 transition-colors cursor-pointer ${getRowBg(exc.status, exc.is_overdue)}`}
                    onClick={() => openDrawer(exc.exception_id)}
                  >
                    <td className="px-4 py-3">
                      <span className="font-mono text-xs font-semibold text-sg-red">
                        {exc.exception_id}
                      </span>
                      {exc.is_overdue === 1 && (
                        <span className="ml-1 text-red-500 font-bold" title="Overdue">⚠</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-col gap-1.5 items-start">
                        <span className="text-xs bg-gray-100 text-gray-700 px-2 py-0.5 rounded-full capitalize w-fit">
                          {exc.type?.replace(/_/g, " ")}
                        </span>
                        <div className="flex flex-wrap gap-1">
                          {getComplianceTags(exc.type).map(tag => (
                            <span key={tag} className="text-[9px] bg-blue-50 text-blue-700 border border-blue-100 px-1.5 py-0.5 rounded font-semibold whitespace-nowrap">
                              {tag}
                            </span>
                          ))}
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-gray-700 font-medium">
                      {exc.requester}
                    </td>
                    <td className="px-4 py-3 text-gray-500 text-xs">
                      {exc.approver}
                    </td>
                    <td className="px-4 py-3 text-gray-500 text-xs">
                      {formatDate(exc.start_date)}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <span className={exc.is_overdue ? "text-red-600 font-semibold" : "text-gray-500"}>
                        {formatDate(exc.end_date)}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <SeverityBadge severity={exc.status} />
                    </td>
                    <td className="px-4 py-3">
                      <SeverityBadge severity={exc.risk_level} />
                    </td>
                    <td className="px-4 py-3 text-gray-600 text-xs text-center">
                      {exc.age_days}d
                    </td>
                    <td className="px-4 py-3 text-center">
                      <span className={`text-xs px-2 py-0.5 rounded-full ${getScoreColor(exc.final_score)}`}>
                        {exc.final_score?.toFixed(0) ?? '—'}/100
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500 capitalize">
                      {exc.anomaly_type ? exc.anomaly_type.replace(/_/g, " ") : "—"}
                    </td>
                    <td className="px-4 py-3 text-center">
                      <button
                        onClick={e => {
                          e.stopPropagation()
                          openDrawer(exc.exception_id)
                        }}
                        className="text-sg-red hover:text-red-700 transition-colors p-1"
                      >
                        <ChevronRight size={16} />
                      </button>
                    </td>
                  </tr>
                ))}

                {filtered.length === 0 && (
                  <tr>
                    <td colSpan={12} className="p-0">
                      <div className="text-center py-16 text-gray-400">
                        <FileText size={40} className="mx-auto mb-3 opacity-30" />
                        <p className="text-sm font-medium">No exceptions match your filters</p>
                      </div>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* SLIDE-IN DETAIL DRAWER */}
      {/* Overlay - keeps DOM mounted, transition controlled */}
      <div
        className={`fixed inset-0 bg-black/30 z-40 transition-opacity duration-200 ${
          drawerOpen ? "opacity-100 pointer-events-auto" : "opacity-0 pointer-events-none"
        }`}
        onClick={closeDrawer}
      />

      {/* Drawer Panel - keeps DOM mounted, CSS transition transform */}
      <div 
        className={`fixed right-0 top-0 h-full w-[600px] bg-white shadow-2xl z-50 flex flex-col transform transition-transform duration-300 ease-out ${
          drawerOpen ? "translate-x-0" : "translate-x-full"
        }`}
      >
        {/* DRAWER HEADER */}
        <div className="flex items-center justify-between p-5 border-b border-gray-100 bg-sg-dark text-white">
          <div>
            <h2 className="text-white font-semibold text-base">
              Exception Detail
            </h2>
            <p className="text-gray-400 text-xs mt-0.5 font-mono">
              {selectedId}
            </p>
          </div>
          <button 
            onClick={closeDrawer}
            className="text-gray-400 hover:text-white transition-colors p-1"
          >
            <X size={20} />
          </button>
        </div>

        {/* DRAWER BODY */}
        <div className="flex-1 overflow-y-auto p-5">
          {loadingDetail ? (
            <LoadingSpinner />
          ) : exc ? (
            <div className="space-y-6">
              {/* INFO GRID */}
              <div className="grid grid-cols-2 gap-3">
                {[
                  { 
                    label: "Type & Compliance", 
                    value: (
                      <div className="flex flex-col gap-1.5 items-start">
                        <span className="text-sm font-semibold text-gray-800 capitalize">
                          {exc.type?.replace(/_/g, " ")}
                        </span>
                        <div className="flex flex-wrap gap-1 mt-0.5">
                          {getComplianceTags(exc.type).map(tag => (
                            <span key={tag} className="text-[10px] bg-blue-50 text-blue-700 border border-blue-100 px-1.5 py-0.5 rounded font-bold">
                              {tag}
                            </span>
                          ))}
                        </div>
                      </div>
                    ), 
                    isNode: true 
                  },
                  { label: "Requester", value: exc.requester },
                  { label: "Approver", value: exc.approver },
                  { label: "Start Date", value: formatDate(exc.start_date) },
                  { label: "End Date", value: formatDate(exc.end_date), isOverdueText: exc.is_overdue },
                  { label: "Age", value: `${exc.age_days} days` },
                  { label: "Status", value: <SeverityBadge severity={exc.status} />, isNode: true },
                  { label: "Risk Level", value: <SeverityBadge severity={exc.risk_level} />, isNode: true }
                ].map((item, index) => (
                  <div key={index} className="bg-gray-50 rounded-lg p-3 border border-gray-100">
                    <p className="text-xs text-gray-400 font-medium mb-1">{item.label}</p>
                    {item.isNode ? (
                      <div>{item.value}</div>
                    ) : (
                      <p className={`text-sm font-semibold capitalize ${item.isOverdueText ? 'text-red-600' : 'text-gray-800'}`}>
                        {item.value}
                      </p>
                    )}
                  </div>
                ))}
              </div>

              {/* Justification block */}
              <div>
                <p className="text-gray-500 text-xs font-semibold mb-2 uppercase tracking-wide">Justification</p>
                <blockquote className="border-l-4 border-sg-red pl-3 py-2 text-sm text-gray-600 italic bg-red-50 rounded-r-lg">
                  {exc.justification || "No justification provided."}
                </blockquote>
              </div>

              {/* RISK SCORE BREAKDOWN */}
              <div className="bg-gray-50 rounded-xl p-4 border border-gray-100">
                <h3 className="text-sm font-semibold text-gray-700 mb-3 uppercase tracking-wider text-[11px]">
                  Risk Score Breakdown
                </h3>

                <div className="space-y-2">
                  <div className="flex justify-between text-sm text-gray-600">
                    <span>Base score ({exc.type?.replace(/_/g, ' ')})</span>
                    <span className="font-semibold">{risk?.base_score?.toFixed(1) ?? '—'}</span>
                  </div>
                  <div className="flex justify-between text-sm text-gray-600">
                    <span>× Duration multiplier</span>
                    <span className="font-semibold">×{risk?.duration_multiplier?.toFixed(1) ?? '1.0'}</span>
                  </div>
                  <div className="flex justify-between text-sm text-gray-600">
                    <span>Anomaly type</span>
                    <span className="font-semibold capitalize text-gray-700">
                      {risk?.anomaly_type ? risk.anomaly_type.replace(/_/g, ' ') : "None"}
                    </span>
                  </div>
                  
                  <hr className="my-2 border-dashed border-gray-200" />

                  <div className="flex justify-between items-center font-bold text-sm text-gray-800">
                    <span>Final Score</span>
                    <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${getScoreColor(risk?.final_score)}`}>
                      {risk?.final_score?.toFixed(0) ?? '—'}/100
                    </span>
                  </div>

                  <div className="w-full bg-gray-200 h-2 rounded-full overflow-hidden mt-3">
                    <div 
                      className={`h-full rounded-full transition-all duration-500 ease-out ${
                        (risk?.final_score ?? 0) >= 80 ? 'bg-red-500' :
                        (risk?.final_score ?? 0) >= 55 ? 'bg-orange-500' :
                        (risk?.final_score ?? 0) >= 30 ? 'bg-yellow-500' : 'bg-green-500'
                      }`}
                      style={{ width: `${risk?.final_score ?? 0}%` }}
                    />
                  </div>
                </div>
              </div>

              {/* LLM AI RISK ASSESSMENT */}
              {risk?.llm_narrative && (
                <div className="bg-blue-50 border border-blue-100 rounded-xl p-4 shadow-sm">
                  <h3 className="text-sm font-semibold text-blue-800 mb-2 flex items-center gap-1.5">
                    <span>🤖</span> AI Risk Assessment
                  </h3>
                  <p className="text-sm text-blue-700 leading-relaxed font-medium">
                    {risk.llm_narrative}
                  </p>
                </div>
              )}

              {/* RECOMMENDED ACTION */}
              {risk?.llm_recommendation && (
                <div className={`rounded-xl p-4 border shadow-sm ${
                  risk?.severity === 'CRITICAL' || risk?.severity === 'HIGH'
                    ? "bg-red-50 border-red-100"
                    : "bg-yellow-50 border-yellow-100"
                }`}>
                  <h3 className={`text-sm font-semibold mb-2 flex items-center gap-1.5 ${
                    risk?.severity === 'CRITICAL' || risk?.severity === 'HIGH'
                      ? "text-red-700" : "text-yellow-700"
                  }`}>
                    <span>📋</span> Recommended Action
                  </h3>
                  <p className={`text-sm leading-relaxed ${
                    risk?.severity === 'CRITICAL' || risk?.severity === 'HIGH'
                      ? "text-red-600 font-medium" : "text-yellow-700 font-medium"
                  }`}>
                    {risk.llm_recommendation}
                  </p>
                </div>
              )}

              {/* LIFECYCLE TIMELINE */}
              {hist && hist.length > 0 && (
                <div className="mb-5">
                  <h3 className="text-sm font-semibold text-gray-700 mb-3 uppercase tracking-wider text-[11px]">
                    Lifecycle History
                  </h3>
                  <div className="relative pl-5">
                    {/* Vertical line */}
                    <div className="absolute left-2 top-1.5 bottom-1.5 w-px bg-gray-200" />
                    
                    {hist.map((event, i) => (
                      <div key={i} className="relative mb-4 last:mb-0">
                        {/* Circle dot */}
                        <div className="absolute -left-[17px] top-1 w-2.5 h-2.5 rounded-full border-2 border-sg-red bg-white" />
                        <p className="text-xs font-semibold text-gray-700 capitalize">
                          {event.from_state?.replace(/_/g, ' ')} → {event.to_state?.replace(/_/g, ' ')}
                        </p>
                        <p className="text-[11px] text-gray-400 mt-0.5">
                          by <span className="font-medium text-gray-600">{event.performed_by}</span> · {formatDate(event.created_at)}
                        </p>
                        {event.notes && (
                          <p className="text-xs text-gray-500 italic mt-1 bg-gray-50 p-1.5 rounded border border-gray-100 inline-block">
                            "{event.notes}"
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* ACTIVE ALERTS */}
              {alts && alts.length > 0 && (
                <div className="mb-5">
                  <h3 className="text-sm font-semibold text-gray-700 mb-3 uppercase tracking-wider text-[11px]">
                    Active Alerts ({alts.length})
                  </h3>
                  <div className="space-y-2">
                    {alts.map((alert, i) => (
                      <div 
                        key={i} 
                        className="flex items-start gap-2.5 p-3 bg-orange-50 rounded-lg border border-orange-100 shadow-sm"
                      >
                        <AlertTriangle size={15} className="text-orange-500 mt-0.5 shrink-0" />
                        <div className="flex-1 min-w-0">
                          <p className="text-xs font-bold text-orange-700 capitalize">
                            {alert.alert_type?.replace(/_/g, " ")}
                          </p>
                          <p className="text-xs text-orange-600 mt-0.5">
                            {alert.message}
                          </p>
                        </div>
                        <SeverityBadge severity={alert.severity} />
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="text-center py-12 text-gray-400">
              No detail data found.
            </div>
          )}
        </div>

        {/* DRAWER FOOTER */}
        {exc && (
          <div className="p-4 border-t border-gray-100 bg-gray-50 flex flex-wrap gap-3">
            {(!isRequester && !isAuditor) && (
              <button
                onClick={() => setShowRevokeConfirm(true)}
                disabled={exc.status === 'REVOKED' || exc.status === 'EXPIRED'}
                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-red-600 text-white rounded-lg text-sm font-medium hover:bg-red-700 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
              >
                🚫 Revoke
              </button>
            )}

            {(!isAuditor) && exc.status === 'ACTIVE' && (
              <button
                onClick={() => transitionMutation.mutate({ id: exc.exception_id, toState: 'RENEWAL_REQUESTED', notes: 'Renewal requested via UI' })}
                disabled={transitionMutation.isPending}
                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
              >
                🔄 Request Renewal
              </button>
            )}

            {(!isAuditor && !isRequester) && exc.status === 'PENDING_REVIEW' && (
              <button
                onClick={() => transitionMutation.mutate({ id: exc.exception_id, toState: 'ACTIVE', notes: 'Approved via UI' })}
                disabled={transitionMutation.isPending}
                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-green-600 text-white rounded-lg text-sm font-medium hover:bg-green-700 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
              >
                ✅ Approve
              </button>
            )}

            {(!isAuditor && !isRequester) && exc.status === 'RENEWAL_REQUESTED' && (
              <button
                onClick={() => transitionMutation.mutate({ id: exc.exception_id, toState: 'RE_APPROVED', notes: 'Renewal approved via UI' })}
                disabled={transitionMutation.isPending}
                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-green-600 text-white rounded-lg text-sm font-medium hover:bg-green-700 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
              >
                ✅ Approve Renewal
              </button>
            )}

            {isSecurityLead && exc.status === 'ACTIVE' && (
              <button
                onClick={() => transitionMutation.mutate({ id: exc.exception_id, toState: 'EXPIRED', notes: 'Force expired via UI' })}
                disabled={transitionMutation.isPending}
                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-orange-600 text-white rounded-lg text-sm font-medium hover:bg-orange-700 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
              >
                ⏳ Force Expire
              </button>
            )}
          </div>
        )}
      </div>

      {/* REVOKE CONFIRMATION MODAL */}
      {showRevokeConfirm && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center">
          <div className="bg-white rounded-xl p-6 shadow-2xl w-96 mx-4 z-60 relative border border-gray-100">
            <h3 className="text-base font-semibold text-gray-800 mb-2">
              Confirm Revocation
            </h3>
            <p className="text-sm text-gray-600 mb-4">
              Are you sure you want to revoke <strong className="text-sg-red">{selectedId}</strong>? This action cannot be undone.
            </p>
            <div className="flex gap-3">
              <button
                onClick={() => revokeMutation.mutate({
                  id: selectedId,
                  reason: "Revoked via dashboard"
                })}
                disabled={revokeMutation.isPending}
                className="flex-1 px-4 py-2 bg-red-600 text-white rounded-lg text-sm font-medium hover:bg-red-700 disabled:opacity-50 transition-colors"
              >
                {revokeMutation.isPending ? "Revoking..." : "Yes, Revoke"}
              </button>
              <button
                onClick={() => setShowRevokeConfirm(false)}
                className="flex-1 px-4 py-2 border border-gray-200 text-gray-600 rounded-lg text-sm hover:bg-gray-50 transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}

      {/* CREATE MODAL */}
      <CreateExceptionModal 
        isOpen={isCreateOpen} 
        onClose={() => setIsCreateOpen(false)} 
        onSuccess={() => {
          queryClient.invalidateQueries({ queryKey: ['exceptions'] })
          queryClient.invalidateQueries({ queryKey: ['portfolio-summary'] })
          alert("Exception created successfully!")
        }} 
      />
    </div>
  )
}
