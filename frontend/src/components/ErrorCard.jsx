import React from 'react'
import { AlertCircle } from 'lucide-react'

export default function ErrorCard({ message }) {
  return (
    <div className="bg-red-50 border border-red-200 rounded-xl p-5 text-red-800 flex items-start gap-3 my-4 max-w-2xl mx-auto shadow-sm">
      <AlertCircle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
      <div>
        <h4 className="font-semibold text-[15px] mb-1">An error occurred</h4>
        <p className="text-[13px] text-red-700">{message || 'Something went wrong while fetching data. Please try again.'}</p>
      </div>
    </div>
  )
}
