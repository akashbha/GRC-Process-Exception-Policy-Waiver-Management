import React from 'react'

export default function KpiCard({ title, value, subtitle, color = '#1976D2', icon: Icon, trend, trendLabel }) {
  return (
    <div 
      className="bg-white rounded-xl shadow-sm p-5 flex flex-col justify-between border-l-4"
      style={{ borderLeftColor: color }}
    >
      <div className="flex justify-between items-start">
        <span className="text-gray-500 text-[12px] font-medium uppercase tracking-[0.05em] leading-tight">
          {title}
        </span>
        {Icon && (
          <div 
            className="flex items-center justify-center w-10 h-10 rounded-full transition-transform hover:scale-105"
            style={{ 
              backgroundColor: `${color}20`, 
              color: color 
            }}
          >
            <Icon size={20} />
          </div>
        )}
      </div>

      <div className="mt-2">
        <span className="text-gray-900 text-[32px] font-bold tracking-tight block leading-none">
          {value}
        </span>
      </div>

      <div className="mt-2 text-gray-400 text-[12px] flex items-center flex-wrap">
        <span>{subtitle}</span>
        {trend && (
          <span 
            className={`inline-flex items-center gap-0.5 ml-2 font-semibold ${
              trend === 'up' || trend > 0 ? 'text-green-600' : 'text-red-600'
            }`}
          >
            <span>{trend === 'up' || trend > 0 ? '↑' : '↓'}</span>
            <span>{trendLabel}</span>
          </span>
        )}
      </div>
    </div>
  )
}
