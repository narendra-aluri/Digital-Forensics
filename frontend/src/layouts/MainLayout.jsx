import React, { useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  FolderPlus,
  HardDrive,
  FileSearch,
  Cpu,
  Share2,
  Clock,
  Sparkles,
  FileText,
  ShieldCheck,
  Settings as SettingsIcon,
  Menu,
  ChevronLeft,
  Bell,
  Activity,
  Layers,
  LogOut,
  UserCheck,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';

const NAV_ITEMS = [
  { name: 'Dashboard', path: '/', icon: LayoutDashboard },
  { name: 'New Investigation', path: '/new-investigation', icon: FolderPlus },
  { name: 'Evidence Management', path: '/evidence', icon: HardDrive },
  { name: 'File Recovery', path: '/recovery', icon: FileSearch },
  { name: 'Artifact Extraction', path: '/extraction', icon: Layers },
  { name: 'AI Classification', path: '/classification', icon: Cpu },
  { name: 'Evidence Correlation', path: '/correlation', icon: Share2 },
  { name: 'Investigation Timeline', path: '/timeline', icon: Clock },
  { name: 'Explainable AI', path: '/explainable-ai', icon: Sparkles },
  { name: 'Reports', path: '/reports', icon: FileText },
  { name: 'Audit Logs', path: '/audit-logs', icon: ShieldCheck },
  { name: 'Settings', path: '/settings', icon: SettingsIcon },
];

export default function MainLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const currentNav = NAV_ITEMS.find((item) => item.path === location.pathname) || {
    name: 'Forensics Workspace',
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  // Derive display values from the authenticated user
  const displayName = user?.full_name || user?.username || 'Investigator';
  const displayRole = (user?.role || 'investigator').toUpperCase();
  const initials = displayName
    .split(' ')
    .map((n) => n[0])
    .slice(0, 2)
    .join('')
    .toUpperCase();

  return (
    <div className="flex h-screen bg-[#0a0f1e] text-gray-100 overflow-hidden font-sans">
      {/* Sidebar */}
      <aside
        className={`bg-navy-800 border-r border-gray-800/80 flex flex-col transition-all duration-300 z-30 select-none ${
          collapsed ? 'w-20' : 'w-64'
        }`}
      >
        {/* Brand header */}
        <div className="h-16 flex items-center justify-between px-4 border-b border-gray-800/80">
          <div className="flex items-center gap-3 overflow-hidden">
            <div className="w-9 h-9 rounded-lg bg-gradient-to-tr from-cyan-600 to-blue-500 flex items-center justify-center flex-shrink-0 shadow-lg shadow-cyan-950/60">
              <Activity className="w-5 h-5 text-white" />
            </div>
            {!collapsed && (
              <div className="flex flex-col overflow-hidden">
                <span className="font-bold text-sm tracking-wider uppercase text-white font-mono leading-none">
                  Forensic<span className="text-cyan-400">AI</span>
                </span>
                <span className="text-[10px] text-cyan-400/80 font-mono tracking-widest uppercase mt-1">
                  Major Project
                </span>
              </div>
            )}
          </div>

          <button
            onClick={() => setCollapsed(!collapsed)}
            className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-navy-700 transition-colors"
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <Menu className="w-5 h-5" /> : <ChevronLeft className="w-5 h-5" />}
          </button>
        </div>

        {/* Navigation list */}
        <nav className="flex-1 overflow-y-auto py-4 px-2 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all group ${
                    isActive
                      ? 'bg-gradient-to-r from-cyan-950/60 to-blue-950/30 text-cyan-400 border border-cyan-500/30 shadow-md shadow-cyan-950/30'
                      : 'text-gray-400 hover:text-gray-200 hover:bg-navy-700/50'
                  } ${collapsed ? 'justify-center px-0' : ''}`
                }
                title={collapsed ? item.name : undefined}
              >
                <Icon className="w-5 h-5 flex-shrink-0 transition-colors group-hover:text-cyan-400" />
                {!collapsed && <span className="truncate">{item.name}</span>}
              </NavLink>
            );
          })}
        </nav>

        {/* Investigator profile footer */}
        <div className="p-3 border-t border-gray-800/80 bg-navy-900/60">
          <div className="flex items-center gap-3">
            {/* Avatar circle with initials */}
            <div className="w-8 h-8 rounded-full bg-gradient-to-br from-cyan-800 to-blue-800 border border-cyan-500/40 flex items-center justify-center text-cyan-200 text-xs font-bold flex-shrink-0">
              {initials}
            </div>

            {!collapsed && (
              <div className="flex-1 flex flex-col overflow-hidden min-w-0">
                <span className="text-xs font-semibold text-gray-200 truncate">{displayName}</span>
                <div className="flex items-center gap-1.5 mt-0.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse flex-shrink-0" />
                  <span className="text-[10px] text-emerald-400 font-mono truncate">{displayRole}</span>
                </div>
              </div>
            )}

            {/* Logout button */}
            {!collapsed && (
              <button
                onClick={handleLogout}
                title="Sign out"
                className="p-1.5 rounded-lg text-gray-500 hover:text-red-400 hover:bg-red-950/30 transition-colors flex-shrink-0"
              >
                <LogOut className="w-4 h-4" />
              </button>
            )}
          </div>

          {/* Collapsed logout */}
          {collapsed && (
            <button
              onClick={handleLogout}
              title="Sign out"
              className="mt-2 w-full flex items-center justify-center p-1.5 rounded-lg text-gray-500 hover:text-red-400 hover:bg-red-950/30 transition-colors"
            >
              <LogOut className="w-4 h-4" />
            </button>
          )}
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col h-screen overflow-hidden">
        {/* Top Navbar */}
        <header className="h-16 bg-navy-800/80 border-b border-gray-800/80 flex items-center justify-between px-6 backdrop-blur-md z-20">
          {/* Breadcrumb / Page Title */}
          <div className="flex items-center gap-2 text-sm font-mono">
            <span className="text-gray-500">ForensicAI</span>
            <span className="text-gray-600">/</span>
            <span className="text-cyan-400 font-semibold">{currentNav.name}</span>
          </div>

          {/* Right Header: session info + notifications */}
          <div className="flex items-center gap-3">
            {/* Authenticated user badge */}
            <div className="hidden sm:flex items-center gap-2 px-3 py-1 rounded-full bg-navy-900 border border-cyan-800/40 text-xs font-mono text-cyan-300">
              <UserCheck className="w-3 h-3 text-emerald-400" />
              <span className="text-gray-400">Session:</span>
              <span className="font-bold text-emerald-400">AUTHENTICATED</span>
            </div>

            <div className="hidden sm:flex items-center gap-2 px-3 py-1 rounded-full bg-navy-900 border border-gray-800 text-xs font-mono text-gray-400">
              <span className="w-2 h-2 rounded-full bg-cyan-400" />
              API: <span className="text-gray-200 font-bold ml-1">ACTIVE (5000)</span>
            </div>

            <button
              className="p-2 rounded-lg text-gray-400 hover:text-white hover:bg-navy-700 relative transition-colors"
              title="Notifications"
            >
              <Bell className="w-4 h-4" />
              <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-cyan-400 rounded-full animate-ping" />
              <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-cyan-400 rounded-full" />
            </button>
          </div>
        </header>

        {/* Scrollable page content */}
        <main className="flex-1 overflow-y-auto bg-[#0a0f1e] p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
