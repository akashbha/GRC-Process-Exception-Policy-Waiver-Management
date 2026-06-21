import React, { useState } from 'react'
import { X } from 'lucide-react'
import { useCompliance } from '../contexts/ComplianceContext'
import { createException } from '../api/client'

export default function CreateExceptionModal({ isOpen, onClose, onSuccess }) {
  const { complianceMapping } = useCompliance()
  
  const [formData, setFormData] = useState({
    type: Object.keys(complianceMapping || {})[0] || 'Access_Exception',
    requester: '',
    approver: '',
    justification: '',
    end_date: ''
  })
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState('')

  if (!isOpen) return null

  const handleChange = (e) => {
    setFormData(prev => ({ ...prev, [e.target.name]: e.target.value }))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setIsSubmitting(true)
    setError('')
    try {
      await createException(formData)
      
      onSuccess()
      onClose()
    } catch (err) {
      setError(err.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-md overflow-hidden">
        <div className="flex justify-between items-center p-4 border-b border-gray-100 bg-sg-dark text-white">
          <h2 className="font-semibold">Create New Exception</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-white transition-colors">
            <X size={20} />
          </button>
        </div>
        
        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {error && <div className="text-red-500 text-sm p-2 bg-red-50 rounded">{error}</div>}
          
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Exception Type</label>
            <select
              name="type"
              value={formData.type}
              onChange={handleChange}
              className="w-full border border-gray-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-sg-red/20 focus:border-sg-red"
              required
            >
              {Object.keys(complianceMapping || {
                "Access_Exception": [], "Password_Policy_Exception": [], "Data_Export_Exception": [], "Firewall_Rule_Exception": [], "Encryption_Waiver": [], "MFA_Exemption": []
              }).map(type => (
                <option key={type} value={type}>{type.replace(/_/g, ' ')}</option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Requester</label>
              <input
                type="text"
                name="requester"
                value={formData.requester}
                onChange={handleChange}
                className="w-full border border-gray-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-sg-red/20 focus:border-sg-red"
                required
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Approver</label>
              <input
                type="text"
                name="approver"
                value={formData.approver}
                onChange={handleChange}
                className="w-full border border-gray-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-sg-red/20 focus:border-sg-red"
                required
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">End Date</label>
            <input
              type="date"
              name="end_date"
              value={formData.end_date}
              onChange={handleChange}
              className="w-full border border-gray-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-sg-red/20 focus:border-sg-red"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Business Justification</label>
            <textarea
              name="justification"
              value={formData.justification}
              onChange={handleChange}
              rows={3}
              className="w-full border border-gray-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-sg-red/20 focus:border-sg-red resize-none"
              required
            />
          </div>

          <div className="pt-2 flex gap-3">
            <button
              type="submit"
              disabled={isSubmitting}
              className="flex-1 bg-sg-red text-white py-2 rounded-lg text-sm font-medium hover:bg-red-700 transition-colors disabled:opacity-50"
            >
              {isSubmitting ? 'Creating...' : 'Create Exception'}
            </button>
            <button
              type="button"
              onClick={onClose}
              className="flex-1 border border-gray-200 text-gray-700 py-2 rounded-lg text-sm font-medium hover:bg-gray-50 transition-colors"
            >
              Cancel
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
