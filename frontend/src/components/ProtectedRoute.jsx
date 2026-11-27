import React, { useEffect } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';

/**
 * ProtectedRoute – wraps any route that requires authentication.
 *
 * While the AuthContext is still verifying the saved token with the backend
 * (loading === true), it shows a minimal dark loading screen to avoid
 * a flash-redirect to /login for valid sessions.
 *
 * Once loading is done:
 *  - Authenticated  → render the children/outlet normally.
 *  - Unauthenticated → redirect to /login, preserving the intended destination.
 */
export default function ProtectedRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-screen bg-[#060b18] flex flex-col items-center justify-center gap-4">
        <div className="w-10 h-10 border-2 border-cyan-500/30 border-t-cyan-400 rounded-full animate-spin" />
        <p className="text-xs font-mono text-cyan-500/60 tracking-widest uppercase animate-pulse">
          Verifying Session…
        </p>
      </div>
    );
  }

  if (!isAuthenticated) {
    // Redirect to login, saving where the user was trying to go
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return children;
}
