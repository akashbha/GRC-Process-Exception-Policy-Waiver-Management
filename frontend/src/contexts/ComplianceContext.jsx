import { createContext, useContext, useState, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';

const ComplianceContext = createContext(null);

export const ComplianceProvider = ({ children }) => {
  const { data: complianceMapping, isLoading, isError } = useQuery({
    queryKey: ['compliance-mapping'],
    queryFn: async () => {
      const res = await fetch('/api/config/compliance-mapping');
      if (!res.ok) {
        throw new Error('Failed to fetch compliance mapping');
      }
      return res.json();
    },
    staleTime: Infinity, // The mapping rarely changes during a session
  });

  const getComplianceTags = (type) => {
    if (!type || !complianceMapping) return [];
    const normalized = String(type).trim().toLowerCase().replace(/ /g, "_");
    const key = Object.keys(complianceMapping).find(k => k.toLowerCase() === normalized);
    return key ? complianceMapping[key] : [];
  };

  const value = {
    complianceMapping,
    getComplianceTags,
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-sg-gray">
        <div className="text-xl font-bold text-sg-red">Loading Compliance Mapping...</div>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-sg-gray">
        <div className="text-xl font-bold text-red-600">Failed to load compliance mapping.</div>
      </div>
    );
  }

  return (
    <ComplianceContext.Provider value={value}>
      {children}
    </ComplianceContext.Provider>
  );
};

export const useCompliance = () => {
  const context = useContext(ComplianceContext);
  if (!context) {
    throw new Error('useCompliance must be used within a ComplianceProvider');
  }
  return context;
};
