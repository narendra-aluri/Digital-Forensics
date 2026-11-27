import React, { useState, useEffect } from 'react';
import {
  User,
  Shield,
  Sliders,
  Server,
  Key,
  Lock,
  Save,
  CheckCircle2,
  AlertCircle,
  Clock,
  Globe,
  Calendar,
  Layers,
  Database,
  RefreshCw,
  LogOut,
  UserCheck,
  UserX,
  UserPlus,
  Eye,
  EyeOff,
  Bell,
  Cpu,
  HardDrive,
  FileText,
  Activity,
  Check,
  X,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { api } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import PageHeader from '../components/PageHeader';
import Badge from '../components/Badge';
import LoadingSpinner from '../components/LoadingSpinner';

const TIMEZONES = [
  { value: 'UTC', label: 'UTC (Coordinated Universal Time)' },
  { value: 'America/New_York', label: 'America/New_York (US Eastern Time)' },
  { value: 'America/Chicago', label: 'America/Chicago (US Central Time)' },
  { value: 'America/Denver', label: 'America/Denver (US Mountain Time)' },
  { value: 'America/Los_Angeles', label: 'America/Los_Angeles (US Pacific Time)' },
  { value: 'Europe/London', label: 'Europe/London (GMT / BST)' },
  { value: 'Europe/Paris', label: 'Europe/Paris (CET / CEST)' },
  { value: 'Europe/Berlin', label: 'Europe/Berlin (CET / CEST)' },
  { value: 'Asia/Kolkata', label: 'Asia/Kolkata (IST - Indian Standard Time)' },
  { value: 'Asia/Dubai', label: 'Asia/Dubai (GST - Gulf Standard Time)' },
  { value: 'Asia/Singapore', label: 'Asia/Singapore (SGT)' },
  { value: 'Asia/Tokyo', label: 'Asia/Tokyo (JST - Japan Standard Time)' },
  { value: 'Australia/Sydney', label: 'Australia/Sydney (AEST / AEDT)' },
  { value: 'Pacific/Auckland', label: 'Pacific/Auckland (NZST)' },
];

const DATE_FORMATS = [
  { value: 'YYYY-MM-DD', label: 'YYYY-MM-DD (ISO 8601 — Forensic Standard)' },
  { value: 'DD/MM/YYYY', label: 'DD/MM/YYYY (International / UK)' },
  { value: 'MM/DD/YYYY', label: 'MM/DD/YYYY (US Standard)' },
  { value: 'DD-MM-YYYY', label: 'DD-MM-YYYY (Hyphenated European)' },
];

const PAGE_SIZES = [10, 25, 50, 100];

export default function Settings() {
  const { user: authUser, logout, refreshUser } = useAuth();
  const [activeTab, setActiveTab] = useState('profile');
  const [loading, setLoading] = useState(true);

  // Profile State
  const [profile, setProfile] = useState({
    username: '',
    full_name: '',
    email: '',
    badge_number: '',
    role: 'investigator',
    status: 'active',
    created_at: null,
    last_login: null,
    permissions: [],
  });
  const [savingProfile, setSavingProfile] = useState(false);

  // Preferences State
  const [preferences, setPreferences] = useState({
    theme: 'cyber-dark',
    date_format: 'YYYY-MM-DD',
    timezone: 'UTC',
    page_size: 25,
    notifications_enabled: true,
    sound_alerts: false,
    export_notifications: true,
    default_dashboard_view: 'all',
  });
  const [savingPrefs, setSavingPrefs] = useState(false);

  // Password / Security State
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPasswords, setShowPasswords] = useState(false);
  const [changingPassword, setChangingPassword] = useState(false);
  const [securityInfo, setSecurityInfo] = useState(null);

  // System Diagnostics State
  const [systemStatus, setSystemStatus] = useState(null);
  const [loadingStatus, setLoadingStatus] = useState(false);

  // Admin User Management State
  const [adminUsers, setAdminUsers] = useState([]);
  const [loadingUsers, setLoadingUsers] = useState(false);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newUserData, setNewUserData] = useState({
    username: '',
    password: '',
    full_name: '',
    email: '',
    badge_number: '',
    role: 'investigator',
  });
  const [creatingUser, setCreatingUser] = useState(false);

  useEffect(() => {
    loadAllSettings();
  }, []);

  const loadAllSettings = async () => {
    try {
      setLoading(true);
      const [profRes, prefRes, secRes] = await Promise.all([
        api.settings.getProfile(),
        api.settings.getPreferences(),
        api.settings.getSecurityInfo(),
      ]);

      if (profRes.success && profRes.profile) {
        setProfile(profRes.profile);
      }
      if (prefRes.success && prefRes.preferences) {
        setPreferences(prefRes.preferences);
        localStorage.setItem('forensic_preferences', JSON.stringify(prefRes.preferences));
      }
      if (secRes.success) {
        setSecurityInfo(secRes);
      }

      // If user is admin, load admin user list and system status
      if (profRes.profile?.is_admin || authUser?.role === 'admin') {
        loadAdminData();
      }
    } catch (err) {
      console.error('Failed to load settings:', err);
      toast.error('Unable to synchronize settings with backend.');
    } finally {
      setLoading(false);
    }
  };

  const loadAdminData = async () => {
    try {
      setLoadingUsers(true);
      const [usersRes, statusRes] = await Promise.all([
        api.settings.admin.getUsers(),
        api.settings.getSystemStatus(),
      ]);
      if (usersRes.success) {
        setAdminUsers(usersRes.users || []);
      }
      if (statusRes.success) {
        setSystemStatus(statusRes);
      }
    } catch (err) {
      console.error('Failed loading admin telemetry:', err);
    } finally {
      setLoadingUsers(false);
    }
  };

  // 1. Handle Profile Update
  const handleUpdateProfile = async (e) => {
    e.preventDefault();
    if (!profile.full_name?.trim()) {
      toast.error('Investigator name cannot be empty.');
      return;
    }
    try {
      setSavingProfile(true);
      const res = await api.settings.updateProfile({
        full_name: profile.full_name,
        email: profile.email,
        badge_number: profile.badge_number,
      });
      if (res.success) {
        toast.success(res.message || 'Profile saved successfully.');
        if (refreshUser) refreshUser();
      }
    } catch (err) {
      const msg = err.response?.data?.message || 'Profile update failed.';
      toast.error(msg);
    } finally {
      setSavingProfile(false);
    }
  };

  // 2. Handle Preferences Update
  const handleUpdatePreferences = async (e) => {
    e.preventDefault();
    try {
      setSavingPrefs(true);
      const res = await api.settings.updatePreferences(preferences);
      if (res.success) {
        toast.success(res.message || 'Preferences updated.');
        localStorage.setItem('forensic_preferences', JSON.stringify(preferences));
        if (refreshUser) refreshUser();
      }
    } catch (err) {
      const msg = err.response?.data?.message || 'Failed to update preferences.';
      toast.error(msg);
    } finally {
      setSavingPrefs(false);
    }
  };

  // 3. Handle Password Change
  const handleChangePassword = async (e) => {
    e.preventDefault();
    if (!currentPassword) {
      toast.error('Current password is required.');
      return;
    }
    if (!newPassword || newPassword.length < 8) {
      toast.error('New password must be at least 8 characters long.');
      return;
    }
    if (newPassword !== confirmPassword) {
      toast.error('New password and confirmation do not match.');
      return;
    }

    try {
      setChangingPassword(true);
      const res = await api.settings.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      if (res.success) {
        toast.success(res.message || 'Passphrase changed successfully.');
        setCurrentPassword('');
        setNewPassword('');
        setConfirmPassword('');
        // Refresh security audit log history
        const secRes = await api.settings.getSecurityInfo();
        if (secRes.success) setSecurityInfo(secRes);
      }
    } catch (err) {
      const msg = err.response?.data?.message || 'Password change failed.';
      toast.error(msg);
    } finally {
      setChangingPassword(false);
    }
  };

  // 4. Handle System Status Refresh
  const handleRefreshSystemStatus = async () => {
    try {
      setLoadingStatus(true);
      const res = await api.settings.getSystemStatus();
      if (res.success) {
        setSystemStatus(res);
        toast.success('Backend diagnostic telemetry refreshed.');
      }
    } catch (err) {
      toast.error('Failed to probe backend diagnostic status.');
    } finally {
      setLoadingStatus(false);
    }
  };

  // 5. Handle Admin User Status Change
  const handleToggleUserStatus = async (userObj) => {
    const nextStatus = userObj.status === 'active' ? 'suspended' : 'active';
    try {
      const res = await api.settings.admin.updateUserStatus(userObj.id, nextStatus);
      if (res.success) {
        toast.success(res.message);
        setAdminUsers((prev) =>
          prev.map((u) => (u.id === userObj.id ? { ...u, status: nextStatus } : u))
        );
      }
    } catch (err) {
      const msg = err.response?.data?.message || 'Status change failed.';
      toast.error(msg);
    }
  };

  // 6. Handle Admin Create User
  const handleCreateUser = async (e) => {
    e.preventDefault();
    if (!newUserData.username || !newUserData.password) {
      toast.error('Username and password are required.');
      return;
    }
    if (newUserData.password.length < 8) {
      toast.error('Password must be at least 8 characters.');
      return;
    }
    try {
      setCreatingUser(true);
      const res = await api.settings.admin.createUser(newUserData);
      if (res.success) {
        toast.success(res.message);
        setShowCreateModal(false);
        setNewUserData({
          username: '',
          password: '',
          full_name: '',
          email: '',
          badge_number: '',
          role: 'investigator',
        });
        loadAdminData();
      }
    } catch (err) {
      const msg = err.response?.data?.message || 'Failed to create user.';
      toast.error(msg);
    } finally {
      setCreatingUser(false);
    }
  };

  const isAdmin = profile.is_admin || authUser?.role === 'admin';

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[50vh] space-y-4">
        <LoadingSpinner size="lg" />
        <span className="font-mono text-sm text-gray-400">Loading investigator configuration...</span>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <PageHeader
        title="Settings & Investigator Configuration"
        subtitle="Manage examiner profile, cryptographic credentials, UI preferences, session security, and administrative controls"
      />

      {/* Navigation Tabs */}
      <div className="flex items-center gap-2 border-b border-gray-800 pb-2 overflow-x-auto font-mono text-xs">
        <button
          onClick={() => setActiveTab('profile')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-lg transition-colors whitespace-nowrap ${
            activeTab === 'profile'
              ? 'bg-cyan-600/20 text-cyan-400 border border-cyan-800/80 font-bold'
              : 'text-gray-400 hover:text-gray-200 hover:bg-navy-900 border border-transparent'
          }`}
        >
          <User className="w-4 h-4" />
          Examiner Profile
        </button>

        <button
          onClick={() => setActiveTab('security')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-lg transition-colors whitespace-nowrap ${
            activeTab === 'security'
              ? 'bg-cyan-600/20 text-cyan-400 border border-cyan-800/80 font-bold'
              : 'text-gray-400 hover:text-gray-200 hover:bg-navy-900 border border-transparent'
          }`}
        >
          <Shield className="w-4 h-4" />
          Security & Password
        </button>

        <button
          onClick={() => setActiveTab('preferences')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-lg transition-colors whitespace-nowrap ${
            activeTab === 'preferences'
              ? 'bg-cyan-600/20 text-cyan-400 border border-cyan-800/80 font-bold'
              : 'text-gray-400 hover:text-gray-200 hover:bg-navy-900 border border-transparent'
          }`}
        >
          <Sliders className="w-4 h-4" />
          Application Preferences
        </button>

        <button
          onClick={() => setActiveTab('session')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-lg transition-colors whitespace-nowrap ${
            activeTab === 'session'
              ? 'bg-cyan-600/20 text-cyan-400 border border-cyan-800/80 font-bold'
              : 'text-gray-400 hover:text-gray-200 hover:bg-navy-900 border border-transparent'
          }`}
        >
          <Clock className="w-4 h-4" />
          Session & Account
        </button>

        {isAdmin && (
          <button
            onClick={() => {
              setActiveTab('admin');
              if (!adminUsers.length) loadAdminData();
            }}
            className={`flex items-center gap-2 px-4 py-2.5 rounded-lg transition-colors whitespace-nowrap ${
              activeTab === 'admin'
                ? 'bg-purple-600/20 text-purple-400 border border-purple-800/80 font-bold'
                : 'text-purple-400/70 hover:text-purple-300 hover:bg-purple-950/20 border border-transparent'
            }`}
          >
            <Server className="w-4 h-4" />
            Administrative Controls
          </button>
        )}
      </div>

      {/* ========================================================================= */}
      {/* TAB A: EXAMINER PROFILE                                                   */}
      {/* ========================================================================= */}
      {activeTab === 'profile' && (
        <div className="space-y-6">
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-gray-800 pb-4">
              <div className="flex items-center gap-3">
                <div className="w-12 h-12 rounded-xl bg-cyan-950/80 border border-cyan-800/50 flex items-center justify-center text-cyan-400 font-bold font-mono text-lg">
                  {profile.full_name
                    ? profile.full_name
                        .split(' ')
                        .map((n) => n[0])
                        .slice(0, 2)
                        .join('')
                        .toUpperCase()
                    : 'DF'}
                </div>
                <div>
                  <h3 className="text-base font-bold text-gray-100 flex items-center gap-2">
                    {profile.full_name || 'Investigator Profile'}
                    <Badge variant={profile.status === 'active' ? 'success' : 'error'}>
                      {profile.status.toUpperCase()}
                    </Badge>
                  </h3>
                  <p className="text-xs text-gray-400 font-mono mt-0.5">
                    Username: <span className="text-cyan-400 font-semibold">{profile.username}</span> | Role: <span className="text-purple-400 font-semibold uppercase">{profile.role}</span>
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2 font-mono text-xs text-gray-400">
                <Calendar className="w-3.5 h-3.5 text-gray-500" />
                <span>Account Created: {profile.created_at ? new Date(profile.created_at).toLocaleDateString() : 'N/A'}</span>
              </div>
            </div>

            <form onSubmit={handleUpdateProfile} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5">
                    Investigator Full Name
                  </label>
                  <input
                    type="text"
                    value={profile.full_name || ''}
                    onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
                    required
                    placeholder="e.g. Dr. Sarah Jenkins"
                    className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2 text-sm text-gray-100 focus:outline-none focus:border-cyan-500"
                  />
                </div>

                <div>
                  <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5">
                    Official Email Address
                  </label>
                  <input
                    type="email"
                    value={profile.email || ''}
                    onChange={(e) => setProfile({ ...profile, email: e.target.value })}
                    placeholder="examiner@forensics.internal"
                    className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2 text-sm text-gray-100 focus:outline-none focus:border-cyan-500"
                  />
                </div>

                <div>
                  <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5">
                    Badge / Warrant Number
                  </label>
                  <input
                    type="text"
                    value={profile.badge_number || ''}
                    onChange={(e) => setProfile({ ...profile, badge_number: e.target.value })}
                    placeholder="e.g. DF-LEAD-001"
                    className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2 text-sm text-gray-100 font-mono focus:outline-none focus:border-cyan-500"
                  />
                </div>

                <div>
                  <label className="block text-xs font-mono uppercase text-gray-500 mb-1.5">
                    Username (System Identity — Immutable)
                  </label>
                  <input
                    type="text"
                    value={profile.username}
                    disabled
                    className="w-full bg-navy-950/50 border border-gray-800/60 rounded-lg px-3.5 py-2 text-sm text-gray-500 font-mono cursor-not-allowed"
                  />
                </div>
              </div>

              <div className="pt-4 flex justify-end">
                <button
                  type="submit"
                  disabled={savingProfile}
                  className="flex items-center gap-2 px-5 py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-mono text-xs font-semibold shadow-lg shadow-cyan-950/40 transition-colors disabled:opacity-50"
                >
                  <Save className="w-4 h-4" />
                  {savingProfile ? 'Saving Profile...' : 'Save Profile Changes'}
                </button>
              </div>
            </form>
          </div>

          {/* Role Permissions Card */}
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-4">
            <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400 border-b border-gray-800 pb-3 flex items-center gap-2">
              <Key className="w-4 h-4" />
              Assigned Forensic Permissions & Authority
            </h3>
            <p className="text-xs text-gray-400">
              Permissions are derived strictly from your authenticated account role (<span className="text-purple-400 font-mono uppercase font-bold">{profile.role}</span>) and enforced by Flask API decorators.
            </p>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 pt-1">
              {profile.permissions?.map((perm) => (
                <div
                  key={perm}
                  className="p-2.5 rounded-lg bg-navy-950 border border-gray-800/80 flex items-center gap-2 font-mono text-xs text-gray-300"
                >
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0" />
                  <span className="truncate">{perm}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB B: SECURITY & PASSWORD                                                */}
      {/* ========================================================================= */}
      {activeTab === 'security' && (
        <div className="space-y-6">
          {/* Password Change Box */}
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-4">
            <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400 border-b border-gray-800 pb-3 flex items-center gap-2">
              <Lock className="w-4 h-4" />
              Update Account Passphrase
            </h3>
            <p className="text-xs text-gray-400">
              Passwords are cryptographically hashed using PBKDF2-SHA256 prior to persistence in SQLite. Passwords and token secrets are never exposed in logs or API responses.
            </p>

            <form onSubmit={handleChangePassword} className="space-y-4 max-w-lg">
              <div>
                <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5">
                  Current Passphrase
                </label>
                <div className="relative">
                  <input
                    type={showPasswords ? 'text' : 'password'}
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    required
                    placeholder="Enter current password"
                    className="w-full bg-navy-950 border border-gray-800 rounded-lg pl-3.5 pr-10 py-2 text-sm text-gray-100 font-mono focus:outline-none focus:border-cyan-500"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPasswords(!showPasswords)}
                    className="absolute right-3 top-2.5 text-gray-500 hover:text-gray-300"
                  >
                    {showPasswords ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5">
                  New Passphrase (Minimum 8 Characters)
                </label>
                <input
                  type={showPasswords ? 'text' : 'password'}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                  placeholder="Enter new strong passphrase"
                  className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2 text-sm text-gray-100 font-mono focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div>
                <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5">
                  Confirm New Passphrase
                </label>
                <input
                  type={showPasswords ? 'text' : 'password'}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                  placeholder="Re-enter new passphrase"
                  className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2 text-sm text-gray-100 font-mono focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div className="pt-2">
                <button
                  type="submit"
                  disabled={changingPassword}
                  className="flex items-center gap-2 px-5 py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-mono text-xs font-semibold shadow-lg shadow-cyan-950/40 transition-colors disabled:opacity-50"
                >
                  <Lock className="w-4 h-4" />
                  {changingPassword ? 'Updating Password...' : 'Change Passphrase'}
                </button>
              </div>
            </form>
          </div>

          {/* Password Audit Trail */}
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-4">
            <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400 border-b border-gray-800 pb-3 flex items-center gap-2">
              <Shield className="w-4 h-4" />
              Cryptographic Password Change History
            </h3>
            <p className="text-xs text-gray-400">
              Verified records extracted directly from the tamper-evident SHA-256 Audit Log for this investigator account.
            </p>

            {securityInfo?.password_history?.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left font-mono text-xs">
                  <thead className="bg-navy-950 text-gray-400 uppercase text-[10px] border-b border-gray-800">
                    <tr>
                      <th className="py-2.5 px-3">Seq #</th>
                      <th className="py-2.5 px-3">Action</th>
                      <th className="py-2.5 px-3">Status</th>
                      <th className="py-2.5 px-3">Timestamp (UTC)</th>
                      <th className="py-2.5 px-3">Client IP</th>
                      <th className="py-2.5 px-3">Record Hash</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800/60">
                    {securityInfo.password_history.map((hist) => (
                      <tr key={hist.id} className="hover:bg-navy-900/40 transition-colors">
                        <td className="py-2.5 px-3 text-cyan-400">#{hist.sequence_number}</td>
                        <td className="py-2.5 px-3 text-gray-200">{hist.action}</td>
                        <td className="py-2.5 px-3">
                          <Badge variant={hist.status === 'SUCCESS' ? 'success' : 'error'}>
                            {hist.status}
                          </Badge>
                        </td>
                        <td className="py-2.5 px-3 text-gray-400">{hist.timestamp ? new Date(hist.timestamp).toUTCString() : 'N/A'}</td>
                        <td className="py-2.5 px-3 text-gray-400">{hist.ip_address}</td>
                        <td className="py-2.5 px-3 text-gray-500 font-mono text-[10px]">{hist.record_hash}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="p-4 rounded-lg bg-navy-950 border border-gray-800 text-xs font-mono text-gray-500 text-center">
                No previous password changes recorded for this account.
              </div>
            )}
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB C: APPLICATION PREFERENCES                                            */}
      {/* ========================================================================= */}
      {activeTab === 'preferences' && (
        <div className="space-y-6">
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-6">
            <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400 border-b border-gray-800 pb-3 flex items-center gap-2">
              <Sliders className="w-4 h-4" />
              Investigator Display & Localization Preferences
            </h3>

            <form onSubmit={handleUpdatePreferences} className="space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
                {/* Timezone Preference */}
                <div>
                  <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5 flex items-center gap-1.5">
                    <Globe className="w-3.5 h-3.5 text-cyan-400" />
                    Investigation Display Timezone
                  </label>
                  <select
                    value={preferences.timezone}
                    onChange={(e) => setPreferences({ ...preferences, timezone: e.target.value })}
                    className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2.5 text-sm text-gray-100 font-mono focus:outline-none focus:border-cyan-500"
                  >
                    {TIMEZONES.map((tz) => (
                      <option key={tz.value} value={tz.value}>
                        {tz.label}
                      </option>
                    ))}
                  </select>
                  <p className="text-[11px] text-gray-500 mt-1 font-mono">
                    Controls event presentation in the Investigation Timeline. Forensic records remain stored in UTC.
                  </p>
                </div>

                {/* Date Format Preference */}
                <div>
                  <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5 flex items-center gap-1.5">
                    <Calendar className="w-3.5 h-3.5 text-cyan-400" />
                    Date Representation Format
                  </label>
                  <select
                    value={preferences.date_format}
                    onChange={(e) => setPreferences({ ...preferences, date_format: e.target.value })}
                    className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2.5 text-sm text-gray-100 font-mono focus:outline-none focus:border-cyan-500"
                  >
                    {DATE_FORMATS.map((df) => (
                      <option key={df.value} value={df.value}>
                        {df.label}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Table Page Size */}
                <div>
                  <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5 flex items-center gap-1.5">
                    <Layers className="w-3.5 h-3.5 text-cyan-400" />
                    Default Table Pagination Page Size
                  </label>
                  <select
                    value={preferences.page_size}
                    onChange={(e) => setPreferences({ ...preferences, page_size: parseInt(e.target.value, 10) })}
                    className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2.5 text-sm text-gray-100 font-mono focus:outline-none focus:border-cyan-500"
                  >
                    {PAGE_SIZES.map((sz) => (
                      <option key={sz} value={sz}>
                        {sz} records per page
                      </option>
                    ))}
                  </select>
                </div>

                {/* Theme Notice */}
                <div>
                  <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5 flex items-center gap-1.5">
                    <Sliders className="w-3.5 h-3.5 text-cyan-400" />
                    Visual Forensic Theme
                  </label>
                  <div className="flex items-center justify-between p-2.5 rounded-lg bg-navy-950 border border-gray-800">
                    <span className="text-sm font-mono text-gray-200">Cyber Dark (High-Contrast Navy)</span>
                    <Badge variant="info">ENFORCED</Badge>
                  </div>
                  <p className="text-[11px] text-gray-500 mt-1 font-mono">
                    Optimized to minimize eye fatigue during extended digital forensic artifact analysis.
                  </p>
                </div>
              </div>

              {/* Notification Toggles */}
              <div className="border-t border-gray-800 pt-4 space-y-3">
                <h4 className="text-xs font-mono uppercase text-gray-400 flex items-center gap-1.5">
                  <Bell className="w-3.5 h-3.5 text-cyan-400" />
                  Investigation Notification Preferences
                </h4>

                <div className="space-y-2">
                  <label className="flex items-center gap-3 p-3 rounded-lg bg-navy-950 border border-gray-800 cursor-pointer hover:border-gray-700">
                    <input
                      type="checkbox"
                      checked={preferences.notifications_enabled}
                      onChange={(e) => setPreferences({ ...preferences, notifications_enabled: e.target.checked })}
                      className="rounded bg-navy-900 border-gray-700 text-cyan-500 focus:ring-0 focus:ring-offset-0"
                    />
                    <div>
                      <span className="text-xs font-semibold text-gray-200 block">In-App Notification Banners</span>
                      <span className="text-[11px] text-gray-500">Show toast notifications when carving, extraction, or classification finishes.</span>
                    </div>
                  </label>

                  <label className="flex items-center gap-3 p-3 rounded-lg bg-navy-950 border border-gray-800 cursor-pointer hover:border-gray-700">
                    <input
                      type="checkbox"
                      checked={preferences.export_notifications}
                      onChange={(e) => setPreferences({ ...preferences, export_notifications: e.target.checked })}
                      className="rounded bg-navy-900 border-gray-700 text-cyan-500 focus:ring-0 focus:ring-offset-0"
                    />
                    <div>
                      <span className="text-xs font-semibold text-gray-200 block">Report Generation Confirmations</span>
                      <span className="text-[11px] text-gray-500">Notify upon successful compilation and download of PDF forensic reports.</span>
                    </div>
                  </label>
                </div>
              </div>

              <div className="pt-2 flex justify-end">
                <button
                  type="submit"
                  disabled={savingPrefs}
                  className="flex items-center gap-2 px-5 py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-mono text-xs font-semibold shadow-lg shadow-cyan-950/40 transition-colors disabled:opacity-50"
                >
                  <Save className="w-4 h-4" />
                  {savingPrefs ? 'Saving Preferences...' : 'Save Preferences'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB D: SESSION & ACCOUNT                                                  */}
      {/* ========================================================================= */}
      {activeTab === 'session' && (
        <div className="space-y-6">
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-gray-800 pb-4">
              <div>
                <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400 flex items-center gap-2">
                  <Clock className="w-4 h-4" />
                  Active Investigator Session Telemetry
                </h3>
                <p className="text-xs text-gray-400 mt-1">
                  Session credentials and cryptographic token lifetime managed securely by Flask and itsdangerous serializer.
                </p>
              </div>

              <button
                onClick={logout}
                className="flex items-center gap-2 px-4 py-2 rounded-lg bg-red-600/20 hover:bg-red-600/30 text-red-400 border border-red-800/80 font-mono text-xs font-semibold transition-colors"
              >
                <LogOut className="w-3.5 h-3.5" />
                Terminate Session (Logout)
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 font-mono text-xs">
              <div className="p-3.5 rounded-lg bg-navy-950 border border-gray-800 space-y-1">
                <span className="text-gray-500 uppercase block text-[10px]">Session Status:</span>
                <div className="flex items-center gap-2">
                  <Badge variant="success">AUTHENTICATED</Badge>
                  <span className="text-gray-300">Active Bearer Token</span>
                </div>
              </div>

              <div className="p-3.5 rounded-lg bg-navy-950 border border-gray-800 space-y-1">
                <span className="text-gray-500 uppercase block text-[10px]">Session Maximum Lifetime:</span>
                <span className="text-gray-200 font-semibold">{securityInfo?.session?.session_max_age_days || 7} Days</span>
                <span className="text-gray-500 text-[10px] block">Auto-expires after 7 days of issuance.</span>
              </div>

              <div className="p-3.5 rounded-lg bg-navy-950 border border-gray-800 space-y-1">
                <span className="text-gray-500 uppercase block text-[10px]">Connected Client IP:</span>
                <span className="text-gray-200 font-semibold">{securityInfo?.session?.client_ip || '127.0.0.1'}</span>
              </div>

              <div className="p-3.5 rounded-lg bg-navy-950 border border-gray-800 space-y-1">
                <span className="text-gray-500 uppercase block text-[10px]">Last Recognized Login:</span>
                <span className="text-gray-200">{securityInfo?.session?.last_login ? new Date(securityInfo.session.last_login).toLocaleString() : 'Current Session'}</span>
              </div>
            </div>

            <div className="p-3.5 rounded-lg bg-navy-950 border border-gray-800 font-mono text-xs space-y-1">
              <span className="text-gray-500 uppercase block text-[10px]">Client Browser / Operating Environment:</span>
              <p className="text-gray-300 text-[11px] truncate">{securityInfo?.session?.user_agent || navigator.userAgent}</p>
            </div>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB E: ADMINISTRATIVE CONTROLS                                            */}
      {/* ========================================================================= */}
      {activeTab === 'admin' && isAdmin && (
        <div className="space-y-6">
          {/* User Management Section */}
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-gray-800 pb-3">
              <div>
                <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-purple-400 flex items-center gap-2">
                  <UserCheck className="w-4 h-4" />
                  Investigator User Accounts Management
                </h3>
                <p className="text-xs text-gray-400 mt-0.5">
                  Authorize, suspend, or provision new forensic investigator vaults.
                </p>
              </div>

              <button
                onClick={() => setShowCreateModal(true)}
                className="flex items-center gap-2 px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-500 text-white font-mono text-xs font-semibold shadow-lg shadow-purple-950/40 transition-colors"
              >
                <UserPlus className="w-3.5 h-3.5" />
                Provision New Investigator
              </button>
            </div>

            {loadingUsers ? (
              <div className="p-6 text-center text-xs font-mono text-gray-500">
                Synchronizing investigator directory...
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left font-mono text-xs">
                  <thead className="bg-navy-950 text-gray-400 uppercase text-[10px] border-b border-gray-800">
                    <tr>
                      <th className="py-2.5 px-3">Username</th>
                      <th className="py-2.5 px-3">Full Name</th>
                      <th className="py-2.5 px-3">Badge #</th>
                      <th className="py-2.5 px-3">Role</th>
                      <th className="py-2.5 px-3">Status</th>
                      <th className="py-2.5 px-3">Created</th>
                      <th className="py-2.5 px-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800/60">
                    {adminUsers.map((u) => {
                      const isSelf = u.id === profile.id;
                      return (
                        <tr key={u.id} className="hover:bg-navy-900/40 transition-colors">
                          <td className="py-2.5 px-3 font-semibold text-gray-200">
                            {u.username} {isSelf && <span className="text-[10px] text-cyan-400">(You)</span>}
                          </td>
                          <td className="py-2.5 px-3 text-gray-300">{u.full_name || 'N/A'}</td>
                          <td className="py-2.5 px-3 text-gray-400">{u.badge_number || 'N/A'}</td>
                          <td className="py-2.5 px-3 text-purple-400 uppercase font-semibold">{u.role}</td>
                          <td className="py-2.5 px-3">
                            <Badge variant={u.status === 'active' ? 'success' : 'error'}>
                              {u.status.toUpperCase()}
                            </Badge>
                          </td>
                          <td className="py-2.5 px-3 text-gray-500 text-[11px]">
                            {u.created_at ? new Date(u.created_at).toLocaleDateString() : 'N/A'}
                          </td>
                          <td className="py-2.5 px-3 text-right">
                            {!isSelf ? (
                              <button
                                onClick={() => handleToggleUserStatus(u)}
                                className={`px-2.5 py-1 rounded text-[11px] font-semibold border transition-colors ${
                                  u.status === 'active'
                                    ? 'border-red-800/80 text-red-400 hover:bg-red-950/40'
                                    : 'border-emerald-800/80 text-emerald-400 hover:bg-emerald-950/40'
                                }`}
                              >
                                {u.status === 'active' ? 'Suspend' : 'Activate'}
                              </button>
                            ) : (
                              <span className="text-[10px] text-gray-600 italic">Self Account</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* System Subsystems & Diagnostics */}
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-gray-800 pb-3">
              <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-purple-400 flex items-center gap-2">
                <Server className="w-4 h-4" />
                Backend Subsystems & Storage Diagnostic Overview
              </h3>

              <button
                onClick={handleRefreshSystemStatus}
                disabled={loadingStatus}
                className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-navy-800 hover:bg-navy-700 text-gray-300 font-mono text-xs border border-gray-700 transition-colors disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loadingStatus ? 'animate-spin' : ''}`} />
                Probe Subsystems
              </button>
            </div>

            {systemStatus ? (
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 font-mono text-xs">
                {/* Database Status */}
                <div className="p-4 rounded-xl bg-navy-950 border border-gray-800 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-gray-400 uppercase text-[10px] flex items-center gap-1.5">
                      <Database className="w-3.5 h-3.5 text-cyan-400" />
                      Database Engine
                    </span>
                    <Badge variant={systemStatus.database?.connected ? 'success' : 'error'}>
                      {systemStatus.database?.connected ? 'CONNECTED' : 'DISCONNECTED'}
                    </Badge>
                  </div>
                  <p className="text-gray-200 font-bold">{systemStatus.database?.type}</p>
                  <p className="text-gray-500 text-[11px]">Database Size: {systemStatus.database?.file_size_kb} KB</p>
                  <div className="pt-1 text-[11px] text-gray-400 space-y-0.5">
                    <div>Investigations: {systemStatus.database?.counts?.investigations}</div>
                    <div>Evidence Files: {systemStatus.database?.counts?.evidence_files}</div>
                    <div>Audit Log Chain: {systemStatus.database?.counts?.audit_logs} entries</div>
                  </div>
                </div>

                {/* Backend Engine */}
                <div className="p-4 rounded-xl bg-navy-950 border border-gray-800 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-gray-400 uppercase text-[10px] flex items-center gap-1.5">
                      <Cpu className="w-3.5 h-3.5 text-purple-400" />
                      API Core Service
                    </span>
                    <Badge variant="success">ONLINE</Badge>
                  </div>
                  <p className="text-gray-200 font-bold">{systemStatus.service?.name}</p>
                  <p className="text-gray-500 text-[11px]">Python: {systemStatus.service?.python_version}</p>
                  <p className="text-gray-500 text-[11px] truncate">OS: {systemStatus.service?.platform}</p>
                  <div className="pt-1 text-[10px] text-gray-400">
                    Server UTC: {systemStatus.service?.server_time_utc ? new Date(systemStatus.service.server_time_utc).toUTCString() : 'N/A'}
                  </div>
                </div>

                {/* Storage Configuration */}
                <div className="p-4 rounded-xl bg-navy-950 border border-gray-800 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-gray-400 uppercase text-[10px] flex items-center gap-1.5">
                      <HardDrive className="w-3.5 h-3.5 text-emerald-400" />
                      Forensic Storage
                    </span>
                    <Badge variant="info">{systemStatus.storage?.max_upload_size_mb} MB MAX</Badge>
                  </div>
                  <p className="text-gray-200 font-bold">Local File Vaults</p>
                  <div className="text-[11px] text-gray-400 space-y-0.5">
                    <div>Uploads: {systemStatus.storage?.directories?.upload?.file_count || 0} files</div>
                    <div>Processed: {systemStatus.storage?.directories?.processed?.file_count || 0} files</div>
                    <div>Recovered: {systemStatus.storage?.directories?.recovered?.file_count || 0} files</div>
                  </div>
                  <div className="text-[10px] text-emerald-400 pt-1">
                    ✓ All directories initialized and writable
                  </div>
                </div>
              </div>
            ) : (
              <div className="p-4 rounded-lg bg-navy-950 border border-gray-800 text-xs font-mono text-gray-500 text-center">
                Click "Probe Subsystems" to query backend diagnostic telemetry.
              </div>
            )}
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* MODAL: PROVISION NEW INVESTIGATOR ACCOUNT                                 */}
      {/* ========================================================================= */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-2xl max-w-md w-full space-y-4">
            <div className="flex items-center justify-between border-b border-gray-800 pb-3">
              <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-purple-400 flex items-center gap-2">
                <UserPlus className="w-4 h-4" />
                Provision Investigator Vault
              </h3>
              <button
                onClick={() => setShowCreateModal(false)}
                className="text-gray-400 hover:text-gray-200"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleCreateUser} className="space-y-3 font-mono text-xs">
              <div>
                <label className="block text-gray-400 uppercase text-[10px] mb-1">
                  Username *
                </label>
                <input
                  type="text"
                  value={newUserData.username}
                  onChange={(e) => setNewUserData({ ...newUserData, username: e.target.value })}
                  required
                  placeholder="e.g. inv_miller"
                  className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3 py-2 text-gray-100 focus:outline-none focus:border-purple-500"
                />
              </div>

              <div>
                <label className="block text-gray-400 uppercase text-[10px] mb-1">
                  Temporary Passphrase * (Min 8 Chars)
                </label>
                <input
                  type="password"
                  value={newUserData.password}
                  onChange={(e) => setNewUserData({ ...newUserData, password: e.target.value })}
                  required
                  placeholder="Min 8 characters"
                  className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3 py-2 text-gray-100 focus:outline-none focus:border-purple-500"
                />
              </div>

              <div>
                <label className="block text-gray-400 uppercase text-[10px] mb-1">
                  Full Name
                </label>
                <input
                  type="text"
                  value={newUserData.full_name}
                  onChange={(e) => setNewUserData({ ...newUserData, full_name: e.target.value })}
                  placeholder="e.g. Alex Miller"
                  className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3 py-2 text-gray-100 focus:outline-none focus:border-purple-500"
                />
              </div>

              <div>
                <label className="block text-gray-400 uppercase text-[10px] mb-1">
                  Email
                </label>
                <input
                  type="email"
                  value={newUserData.email}
                  onChange={(e) => setNewUserData({ ...newUserData, email: e.target.value })}
                  placeholder="alex.miller@forensics.internal"
                  className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3 py-2 text-gray-100 focus:outline-none focus:border-purple-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-gray-400 uppercase text-[10px] mb-1">
                    Badge Number
                  </label>
                  <input
                    type="text"
                    value={newUserData.badge_number}
                    onChange={(e) => setNewUserData({ ...newUserData, badge_number: e.target.value })}
                    placeholder="DF-INV-004"
                    className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3 py-2 text-gray-100 focus:outline-none focus:border-purple-500"
                  />
                </div>

                <div>
                  <label className="block text-gray-400 uppercase text-[10px] mb-1">
                    Role
                  </label>
                  <select
                    value={newUserData.role}
                    onChange={(e) => setNewUserData({ ...newUserData, role: e.target.value })}
                    className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3 py-2 text-gray-100 focus:outline-none focus:border-purple-500"
                  >
                    <option value="investigator">Investigator</option>
                    <option value="admin">Administrator</option>
                    <option value="analyst">Analyst</option>
                  </select>
                </div>
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-3.5 py-1.5 rounded-lg border border-gray-800 text-gray-400 hover:bg-navy-900"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creatingUser}
                  className="px-4 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-500 text-white font-semibold shadow-lg shadow-purple-950/40 disabled:opacity-50"
                >
                  {creatingUser ? 'Provisioning...' : 'Provision Account'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
