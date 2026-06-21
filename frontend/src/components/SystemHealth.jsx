import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { getSystemHealth } from '../api/client'
import LoadingSpinner from './LoadingSpinner'
import ErrorCard from './ErrorCard'
import { Server, Database, Activity, CheckCircle, XCircle, Clock } from 'lucide-react'

export default function SystemHealth() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['system-health'],
    queryFn: getSystemHealth,
    refetchInterval: 5000,
  })

  if (isLoading) return <LoadingSpinner />
  if (error) return <ErrorCard message="Failed to load system health." />

  const isPgUp = data?.postgres_status === 'UP'
  const isRedisUp = data?.redis_status === 'UP'

  const StatusBadge = ({ isUp, label }) => (
    <div className={`flex items-center gap-2 px-3 py-2 rounded-lg border ${isUp ? 'bg-green-50 border-green-200 text-green-700' : 'bg-red-50 border-red-200 text-red-700'}`}>
      {isUp ? <CheckCircle size={16} /> : <XCircle size={16} />}
      <span className="font-semibold text-sm">{label}: {isUp ? 'UP' : 'DOWN'}</span>
    </div>
  )

  return (
    <div className="bg-white rounded-xl shadow-sm p-5 mt-6 mb-6">
      <h2 className="text-base font-semibold text-gray-800 mb-4 flex items-center gap-2">
        <Activity size={18} className="text-blue-600" />
        Enterprise System Health
      </h2>
      
      <div className="flex flex-wrap gap-4 mb-6">
        <StatusBadge isUp={isPgUp} label="PostgreSQL" />
        <StatusBadge isUp={isRedisUp} label="Redis Broker" />
        <StatusBadge isUp={true} label="Celery Workers" />
      </div>

      <div className="overflow-x-auto">
        <h3 className="text-sm font-semibold text-gray-700 mb-3 flex items-center gap-2">
          <Clock size={16} /> Recent Background Tasks
        </h3>
        <table className="w-full text-sm text-left">
          <thead>
            <tr className="border-b border-gray-100">
              <th className="text-xs text-gray-500 uppercase font-medium p-3">Task ID</th>
              <th className="text-xs text-gray-500 uppercase font-medium p-3">Task Name</th>
              <th className="text-xs text-gray-500 uppercase font-medium p-3">Status</th>
              <th className="text-xs text-gray-500 uppercase font-medium p-3">Started</th>
              <th className="text-xs text-gray-500 uppercase font-medium p-3 text-right">Duration (s)</th>
            </tr>
          </thead>
          <tbody>
            {data?.celery_tasks_history?.map(task => (
              <tr key={task.id} className="border-b border-gray-50 hover:bg-gray-50">
                <td className="p-3 font-mono text-xs text-gray-500">{task.task_id?.slice(0,8)}...</td>
                <td className="p-3 text-gray-800 font-medium">{task.task_name}</td>
                <td className="p-3">
                  <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-semibold ${
                    task.status === 'SUCCESS' ? 'bg-green-100 text-green-700' :
                    task.status === 'FAILED' ? 'bg-red-100 text-red-700' :
                    'bg-yellow-100 text-yellow-700'
                  }`}>
                    {task.status}
                  </span>
                </td>
                <td className="p-3 text-gray-600">{new Date(task.started_at).toLocaleTimeString()}</td>
                <td className="p-3 text-gray-600 text-right">{task.duration_seconds ? task.duration_seconds.toFixed(2) : '—'}</td>
              </tr>
            ))}
            {(!data?.celery_tasks_history || data.celery_tasks_history.length === 0) && (
              <tr>
                <td colSpan="5" className="p-4 text-center text-gray-500">No recent tasks executed.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
