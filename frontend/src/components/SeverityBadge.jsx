import React from 'react'

export default function SeverityBadge({ severity }) {
  const getBadgeStyles = (sev) => {
    const s = String(sev || '').toUpperCase()
    switch (s) {
      case 'CRITICAL':
        return 'bg-red-100 text-red-700'
      case 'HIGH':
        return 'bg-orange-100 text-orange-700'
      case 'MEDIUM':
        return 'bg-yellow-100 text-yellow-700'
      case 'LOW':
        return 'bg-green-100 text-green-700'
      case 'ACTIVE':
        return 'bg-blue-100 text-blue-700'
      case 'EXPIRED':
        return 'bg-gray-100 text-gray-600'
      case 'REVOKED':
        return 'bg-purple-100 text-purple-700'
      default:
        return 'bg-gray-100 text-gray-600'
    }
  }

  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${getBadgeStyles(severity)}`}>
      {severity}
    </span>
  )
}
