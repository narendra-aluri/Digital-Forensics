import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, EyeOff, Shield, Lock, User, AlertTriangle, Activity, Cpu } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!username.trim() || !password) {
      setError('Username and password are required.');
      return;
    }

    setLoading(true);
    try {
      await login(username.trim(), password);
      navigate('/', { replace: true });
    } catch (err) {
      setError(err.message || 'Authentication failed. Verify your credentials.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#060b18] flex flex-col items-center justify-center relative overflow-hidden">
      {/* Animated grid background */}
      <div
        className="absolute inset-0 opacity-[0.04]"
        style={{
          backgroundImage:
            'linear-gradient(rgba(0,210,255,0.6) 1px, transparent 1px), linear-gradient(90deg, rgba(0,210,255,0.6) 1px, transparent 1px)',
          backgroundSize: '48px 48px',
        }}
      />

      {/* Radial glow */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[700px] h-[700px] bg-cyan-500/5 rounded-full blur-3xl pointer-events-none" />

      {/* Top status bar */}
      <div className="absolute top-0 inset-x-0 h-10 flex items-center justify-between px-6 border-b border-cyan-900/30 bg-black/30 backdrop-blur-sm">
        <div className="flex items-center gap-2 text-[11px] font-mono text-cyan-500/60">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
          FORENSICAI SECURE GATEWAY
        </div>
        <div className="flex items-center gap-4 text-[10px] font-mono text-gray-600">
          <span>TLS 1.3 ENCRYPTED</span>
          <span className="text-cyan-700">|</span>
          <span>AUTHORIZED ACCESS ONLY</span>
        </div>
      </div>

      {/* Login card */}
      <div className="relative z-10 w-full max-w-md px-4">
        {/* Logo / branding */}
        <div className="flex flex-col items-center mb-8">
          <div className="relative mb-4">
            <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-cyan-600/30 to-blue-700/30 border border-cyan-500/40 flex items-center justify-center shadow-2xl shadow-cyan-950/60">
              <Activity className="w-9 h-9 text-cyan-400" />
            </div>
            {/* Corner accents */}
            <div className="absolute -top-1 -left-1 w-3 h-3 border-t-2 border-l-2 border-cyan-400/60 rounded-tl" />
            <div className="absolute -top-1 -right-1 w-3 h-3 border-t-2 border-r-2 border-cyan-400/60 rounded-tr" />
            <div className="absolute -bottom-1 -left-1 w-3 h-3 border-b-2 border-l-2 border-cyan-400/60 rounded-bl" />
            <div className="absolute -bottom-1 -right-1 w-3 h-3 border-b-2 border-r-2 border-cyan-400/60 rounded-br" />
          </div>
          <h1 className="text-3xl font-black tracking-widest text-white font-mono uppercase">
            Forensic<span className="text-cyan-400">AI</span>
          </h1>
          <p className="text-xs font-mono text-gray-500 tracking-widest uppercase mt-1">
            Digital Forensics Investigation Platform
          </p>
        </div>

        {/* Card */}
        <div className="bg-[#0a1020]/90 border border-gray-700/60 rounded-2xl shadow-2xl shadow-black/60 backdrop-blur-xl overflow-hidden">
          {/* Card header stripe */}
          <div className="h-1 w-full bg-gradient-to-r from-transparent via-cyan-500 to-transparent" />

          <div className="p-8">
            <div className="flex items-center gap-2 mb-6">
              <Shield className="w-4 h-4 text-cyan-400" />
              <span className="text-sm font-semibold text-gray-300 font-mono tracking-wider uppercase">
                Investigator Authentication
              </span>
            </div>

            {/* Error banner */}
            {error && (
              <div className="mb-5 flex items-start gap-3 px-4 py-3 rounded-lg bg-red-950/60 border border-red-700/50 text-red-300 text-sm">
                <AlertTriangle className="w-4 h-4 mt-0.5 flex-shrink-0 text-red-400" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-5" autoComplete="off">
              {/* Username */}
              <div>
                <label className="block text-xs font-mono font-semibold text-gray-400 uppercase tracking-widest mb-2">
                  Badge ID / Username
                </label>
                <div className="relative">
                  <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500" />
                  <input
                    type="text"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="Enter investigator username"
                    disabled={loading}
                    autoFocus
                    className="w-full bg-[#070d1a] border border-gray-700/80 rounded-lg pl-10 pr-4 py-3 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-cyan-500 focus:ring-1 focus:ring-cyan-500/40 transition-colors font-mono disabled:opacity-50"
                  />
                </div>
              </div>

              {/* Password */}
              <div>
                <label className="block text-xs font-mono font-semibold text-gray-400 uppercase tracking-widest mb-2">
                  Passphrase
                </label>
                <div className="relative">
                  <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter secure passphrase"
                    disabled={loading}
                    className="w-full bg-[#070d1a] border border-gray-700/80 rounded-lg pl-10 pr-12 py-3 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-cyan-500 focus:ring-1 focus:ring-cyan-500/40 transition-colors font-mono disabled:opacity-50"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-500 hover:text-cyan-400 transition-colors"
                    tabIndex={-1}
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              {/* Submit */}
              <button
                type="submit"
                disabled={loading}
                className="relative w-full mt-2 py-3 rounded-lg bg-gradient-to-r from-cyan-700 to-blue-700 hover:from-cyan-600 hover:to-blue-600 text-white font-semibold text-sm font-mono tracking-wider uppercase transition-all shadow-lg shadow-cyan-950/40 focus:outline-none focus:ring-2 focus:ring-cyan-500/50 disabled:opacity-60 disabled:cursor-not-allowed overflow-hidden"
              >
                {loading ? (
                  <span className="flex items-center justify-center gap-2">
                    <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                    Authenticating...
                  </span>
                ) : (
                  <span className="flex items-center justify-center gap-2">
                    <Shield className="w-4 h-4" />
                    Secure Sign In
                  </span>
                )}
              </button>
            </form>

            {/* Divider + hint */}
            <div className="mt-6 pt-5 border-t border-gray-800/60">
              <div className="flex items-center gap-2 text-[11px] font-mono text-gray-600">
                <Cpu className="w-3 h-3" />
                <span>AI-Powered Forensic Investigation Suite · v2.0</span>
              </div>
            </div>
          </div>

          {/* Card footer */}
          <div className="px-8 py-3 bg-black/20 border-t border-gray-800/40 flex items-center justify-between text-[10px] font-mono text-gray-700">
            <span>⚠ AUTHORIZED PERSONNEL ONLY</span>
            <span>ALL ACCESS MONITORED &amp; LOGGED</span>
          </div>
        </div>

        {/* Bottom label */}
        <p className="text-center text-[10px] font-mono text-gray-700 mt-6 tracking-wider">
          UNAUTHORIZED ACCESS IS A CRIMINAL OFFENCE · BTech CSE Major Project 2024
        </p>
      </div>
    </div>
  );
}
