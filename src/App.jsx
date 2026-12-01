import React from 'react';
import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import Layout from './components/layout/Layout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import AgentsPage from './pages/AgentsPage';
import PaymentsPage from './pages/PaymentsPage';
import SecurityPage from './pages/SecurityPage';
import ChatPage from './pages/ChatPage';
import AuditLogPage from './pages/AuditLogPage';
import useSocket from './hooks/useSocket';

// Protected Route wrapper checking localStorage
function ProtectedRoute({ children }) {
  const auth = localStorage.getItem('finfox_auth');
  const location = useLocation();

  if (!auth) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return children;
}

export default function App() {
  const socketData = useSocket();

  const activeAlerts = socketData?.alerts?.filter((a) => !a.resolved) || [];

  return (
    <Routes>
      {/* Public Route */}
      <Route path="/login" element={<LoginPage />} />

      {/* Root redirect */}
      <Route
        path="/"
        element={
          localStorage.getItem('finfox_auth') ? (
            <Navigate to="/dashboard" replace />
          ) : (
            <Navigate to="/login" replace />
          )
        }
      />

      {/* Protected Routes inside Layout */}
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <Layout alertCount={activeAlerts.length} pendingApprovalsCount={2}>
              <DashboardPage socketData={socketData} />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/agents"
        element={
          <ProtectedRoute>
            <Layout alertCount={activeAlerts.length} pendingApprovalsCount={2}>
              <AgentsPage agents={socketData.agentStatuses} />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/payments"
        element={
          <ProtectedRoute>
            <Layout alertCount={activeAlerts.length} pendingApprovalsCount={2}>
              <PaymentsPage />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/security"
        element={
          <ProtectedRoute>
            <Layout alertCount={activeAlerts.length} pendingApprovalsCount={2}>
              <SecurityPage
                alerts={socketData.alerts}
                onResolveAlert={(id) => {
                  socketData.setAlerts((prev) =>
                    prev.map((a) => (a.id === id ? { ...a, resolved: true } : a))
                  );
                }}
              />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/chat"
        element={
          <ProtectedRoute>
            <Layout alertCount={activeAlerts.length} pendingApprovalsCount={2}>
              <ChatPage />
            </Layout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/audit"
        element={
          <ProtectedRoute>
            <Layout alertCount={activeAlerts.length} pendingApprovalsCount={2}>
              <AuditLogPage />
            </Layout>
          </ProtectedRoute>
        }
      />

      {/* Catch-all redirect */}
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
