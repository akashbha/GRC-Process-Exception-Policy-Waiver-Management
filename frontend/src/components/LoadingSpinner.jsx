import React from 'react'

export default function LoadingSpinner() {
  return (
    <div className="flex flex-col items-center justify-center min-h-[300px] gap-3">
      <div className="w-8 h-8 border-4 border-sg-red border-t-transparent rounded-full animate-spin"></div>
      <span className="text-gray-500 text-[13px] font-medium">Loading...</span>
    </div>
  )
}
