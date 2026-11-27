import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'react-hot-toast';

import { AuthProvider } from './contexts/AuthContext';
import ProtectedRoute from './components/ProtectedRoute';
import Login from './pages/Login';
import MainLayout from './layouts/MainLayout';
import Dashboard from './pages/Dashboard';
import NewInvestigation from './pages/NewInvestigation';
import EvidenceManagement from './pages/EvidenceManagement';
import FileRecovery from './pages/FileRecovery';
import ArtifactExtraction from './pages/ArtifactExtraction';
import AIClassification from './pages/AIClassification';
import EvidenceCorrelation from './pages/EvidenceCorrelation';
import InvestigationTimeline from './pages/InvestigationTimeline';
import ExplainableAI from './pages/ExplainableAI';
import Reports from './pages/Reports';
import AuditLogs from './pages/AuditLogs';
import Settings from './pages/Settings';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
});

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Toaster
            position="top-right"
            toastOptions={{
              style: {
                background: '#0d1526',
                color: '#fff',
                border: '1px solid #1e2a3a',
                fontSize: '13px',
                fontFamily: 'monospace',
              },
            }}
          />
          <Routes>
            {/* Public route — login page */}
            <Route path="/login" element={<Login />} />

            {/* Protected routes — require authentication */}
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <MainLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<Dashboard />} />
              <Route path="new-investigation" element={<NewInvestigation />} />
              <Route path="evidence" element={<EvidenceManagement />} />
              <Route path="recovery" element={<FileRecovery />} />
              <Route path="extraction" element={<ArtifactExtraction />} />
              <Route path="classification" element={<AIClassification />} />
              <Route path="correlation" element={<EvidenceCorrelation />} />
              <Route path="timeline" element={<InvestigationTimeline />} />
              <Route path="explainable-ai" element={<ExplainableAI />} />
              <Route path="reports" element={<Reports />} />
              <Route path="audit-logs" element={<AuditLogs />} />
              <Route path="settings" element={<Settings />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>

            {/* Catch-all: redirect unknown paths to login */}
            <Route path="*" element={<Navigate to="/login" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}
