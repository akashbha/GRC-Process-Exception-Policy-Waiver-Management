import React, { createContext, useContext, useState } from 'react'

const AuthContext = createContext()

export const useAuth = () => useContext(AuthContext)

export const AuthProvider = ({ children }) => {
  const [role, setRole] = useState('Security Lead') // default role for testing

  const value = {
    role,
    setRole,
    isRequester: role === 'Requester',
    isApprover: role === 'Approver',
    isSecurityLead: role === 'Security Lead',
    isAuditor: role === 'Auditor'
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}
