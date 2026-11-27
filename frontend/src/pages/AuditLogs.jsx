import React, { useState, useEffect } from 'react';
import {
  ShieldCheck,
  ShieldAlert,
  Shield,
  RefreshCw,
  FileSpreadsheet,
  Search,
  CheckCircle2,
  AlertTriangle,
  UserCheck,
  Cpu,
  Hash,
  Link as LinkIcon,
  Copy,
  Check,
  Eye,
  X,
  Clock,
  Globe,
  Terminal,
  ChevronLeft,
  ChevronRight
} from 'lucide-react';
import toast from 'react-hot-toast';
import api from '../services/api';
import PageHeader from '../components/PageHeader';
import Badge from '../components/Badge';

export default function AuditLogs() {
  const [logs, setLogs] = useState([]);
  const [summary, setSummary] = useState(null);
  const [verification, setVerification] = useState(null);
  const [loading, setLoading] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [investigations, setInvestigations] = useState([]);

  // Filters
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedInvestigation, setSelectedInvestigation] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalRecords, setTotalRecords] = useState(0);

  // Inspector modal
  const [selectedRecord, setSelectedRecord] = useState(null);
  const [copiedHash, setCopiedHash] = useState(null);

  useEffect(() => {
    loadInvestigations();
    loadSummary();
    loadLogs(1);
  }, []);

  const loadInvestigations = async () => {
    try {
      const res = await api.investigations.getAll();
      const list = res.data?.investigations || res.data || [];
      setInvestigations(list);
    } catch (err) {
      console.error('Failed to load investigations for filter:', err);
    }
  };

  const loadSummary = async () => {
    try {
      const res = await api.auditLogs.getSummary(
        selectedInvestigation ? { investigation_id: selectedInvestigation } : {}
      );
      if (res.data) {
        setSummary(res.data);
        if (res.data.chain_verification) {
          setVerification(res.data.chain_verification);
        }
      }
    } catch (err) {
      console.error('Failed to load audit summary:', err);
    }
  };

  const loadLogs = async (pageNum = page) => {
    try {
      setLoading(true);
      const params = {
        page: pageNum,
        per_page: 25,
      };
      if (selectedInvestigation) params.investigation_id = selectedInvestigation;
      if (categoryFilter !== 'ALL') params.category = categoryFilter;
      if (statusFilter !== 'ALL') params.status = statusFilter;
      if (searchQuery.trim()) params.search = searchQuery.trim();

      const res = await api.auditLogs.getAll(params);
      const data = res.data || res;
      const list = data.logs || data.audit_logs || data.data?.logs || [];
      const total = data.total || data.data?.total || list.length;
      const pages = data.pages || data.data?.pages || 1;

      setLogs(list);
      setTotalRecords(total);
      setTotalPages(pages);
      setPage(pageNum);
    } catch (err) {
      console.error('Failed to load audit logs:', err);
      toast.error('Failed to retrieve audit records.');
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyChain = async () => {
    try {
      setVerifying(true);
      const res = await api.auditLogs.verify(
        selectedInvestigation ? { investigation_id: selectedInvestigation } : {}
      );
      const verData = res.data || res;
      setVerification(verData);
      loadSummary();

      if (verData.status === 'VALID') {
        toast.success(`Audit chain verified: All ${verData.total_records} records tamper-free!`, {
          icon: '🛡️',
        });
      } else if (verData.status === 'EMPTY') {
        toast('Audit trail is empty. No records to verify.', { icon: 'ℹ️' });
      } else if (verData.status === 'INCOMPLETE') {
        toast.error(`Chain gap detected at record #${verData.first_broken_link?.sequence_number || '?'}`);
      } else {
        toast.error(`TAMPER ALERT: Hash mismatch at record #${verData.first_broken_link?.sequence_number || '?'}`);
      }
    } catch (err) {
      console.error('Verification request failed:', err);
      const errorData = err.response?.data;
      if (errorData?.first_broken_link) {
        setVerification(errorData);
        toast.error(`Tampering detected: ${errorData.details || 'Hash link broken'}`);
      } else {
        toast.error('Cryptographic verification failed to execute.');
      }
    } finally {
      setVerifying(false);
    }
  };

  const handleCopy = (text, key) => {
    navigator.clipboard.writeText(text);
    setCopiedHash(key);
    setTimeout(() => setCopiedHash(null), 2000);
    toast.success('Hash copied to clipboard!');
  };

  const handleExportCSV = () => {
    if (logs.length === 0) {
      toast.error('No logs available to export.');
      return;
    }
    const headers = [
      'Seq',
      'ID',
      'Timestamp (UTC)',
      'Actor ID',
      'Actor Username',
      'Action',
      'Category',
      'Target Type',
      'Target ID',
      'Case ID',
      'Status',
      'Current Hash (SHA-256)',
      'Previous Hash',
      'Details'
    ];
    const rows = logs.map((l) => [
      l.sequence_number || '',
      l.id,
      l.timestamp || '',
      l.actor_id || 'system',
      l.actor_username || l.actor || 'system',
      l.action || '',
      l.event_category || 'system',
      l.target_type || '',
      l.target_id || '',
      l.investigation_id || '',
      l.status || 'SUCCESS',
      l.record_hash || '',
      l.prev_hash || '',
      `"${JSON.stringify(l.details || '').replace(/"/g, '""')}"`
    ]);

    const csvContent = [headers.join(','), ...rows.map((r) => r.join(','))].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.setAttribute('download', `ForensicAI_Audit_Trail_${new Date().toISOString().slice(0, 10)}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    toast.success('Audit trail exported successfully!');
  };

  const handleFilterSubmit = (e) => {
    e.preventDefault();
    loadLogs(1);
    loadSummary();
  };

  const getStatusBadge = (status) => {
    const s = (status || 'SUCCESS').toUpperCase();
    if (s === 'SUCCESS') {
      return <Badge variant="success">SUCCESS</Badge>;
    }
    if (s === 'FAILURE' || s === 'FAILED' || s === 'ERROR') {
      return <Badge variant="danger">FAILED</Badge>;
    }
    return <Badge variant="warning">{s}</Badge>;
  };

  const getVerificationStatusColor = (status) => {
    switch (status) {
      case 'VALID':
        return 'border-emerald-500/50 bg-emerald-950/20 text-emerald-400';
      case 'INVALID':
        return 'border-rose-500/50 bg-rose-950/20 text-rose-400';
      case 'INCOMPLETE':
        return 'border-amber-500/50 bg-amber-950/20 text-amber-400';
      default:
        return 'border-slate-700 bg-slate-900/40 text-slate-400';
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto px-2 sm:px-4 py-4">
      {/* Header */}
      <PageHeader
        title="Forensic Audit Trail & Chain of Action"
        subtitle="Immutable append-only cryptographic execution log satisfying examiner accountability & cross-validation standards"
        actionButton={
          <div className="flex items-center gap-3">
            <button
              onClick={handleExportCSV}
              className="flex items-center gap-2 px-3.5 py-1.5 rounded-lg border border-gray-700 bg-navy-800 hover:bg-navy-700 text-xs font-mono text-gray-200 transition-colors shadow-sm"
            >
              <FileSpreadsheet className="w-4 h-4 text-emerald-400" />
              Export CSV
            </button>

            <button
              onClick={() => {
                loadLogs(page);
                loadSummary();
              }}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-700 bg-navy-800 hover:bg-navy-700 text-xs font-mono text-gray-300 transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
              Sync
            </button>
          </div>
        }
      />

      {/* KPI Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl border border-gray-800 bg-[#0d1526] shadow-lg flex items-center gap-4">
          <div className="p-3 rounded-lg bg-cyan-950/40 border border-cyan-700/30 text-cyan-400">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <div className="text-[11px] font-mono uppercase tracking-wider text-gray-400">Total Audit Events</div>
            <div className="text-2xl font-bold font-mono text-gray-100">
              {summary ? summary.total_events : totalRecords}
            </div>
          </div>
        </div>

        <div className="p-4 rounded-xl border border-gray-800 bg-[#0d1526] shadow-lg flex items-center gap-4">
          <div className="p-3 rounded-lg bg-indigo-950/40 border border-indigo-700/30 text-indigo-400">
            <UserCheck className="w-5 h-5" />
          </div>
          <div>
            <div className="text-[11px] font-mono uppercase tracking-wider text-gray-400">Investigator Actions</div>
            <div className="text-2xl font-bold font-mono text-indigo-200">
              {summary ? summary.investigator_actions : 0}
            </div>
          </div>
        </div>

        <div className="p-4 rounded-xl border border-gray-800 bg-[#0d1526] shadow-lg flex items-center gap-4">
          <div className="p-3 rounded-lg bg-slate-800/40 border border-slate-700/30 text-slate-300">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <div className="text-[11px] font-mono uppercase tracking-wider text-gray-400">System Operations</div>
            <div className="text-2xl font-bold font-mono text-slate-200">
              {summary ? summary.system_actions : 0}
            </div>
          </div>
        </div>

        <div className="p-4 rounded-xl border border-gray-800 bg-[#0d1526] shadow-lg flex items-center gap-4">
          <div className="p-3 rounded-lg bg-rose-950/40 border border-rose-700/30 text-rose-400">
            <AlertTriangle className="w-5 h-5" />
          </div>
          <div>
            <div className="text-[11px] font-mono uppercase tracking-wider text-gray-400">Failed Operations</div>
            <div className="text-2xl font-bold font-mono text-rose-300">
              {summary ? summary.failed_operations : 0}
            </div>
          </div>
        </div>
      </div>

      {/* Cryptographic Hash Chain Verification Banner */}
      <div className={`p-4 rounded-xl border transition-all duration-200 shadow-xl ${getVerificationStatusColor(verification?.status || summary?.chain_status)}`}>
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="mt-0.5">
              {verification?.status === 'VALID' ? (
                <ShieldCheck className="w-6 h-6 text-emerald-400" />
              ) : verification?.status === 'INVALID' ? (
                <ShieldAlert className="w-6 h-6 text-rose-400" />
              ) : verification?.status === 'INCOMPLETE' ? (
                <AlertTriangle className="w-6 h-6 text-amber-400" />
              ) : (
                <Shield className="w-6 h-6 text-slate-400" />
              )}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-mono font-bold text-sm tracking-wide">
                  CRYPTOGRAPHIC CHAIN INTEGRITY:
                </span>
                <span className="px-2 py-0.5 rounded text-xs font-mono font-bold uppercase tracking-wider border border-current">
                  {verification?.status || summary?.chain_status || 'UNVERIFIED'}
                </span>
              </div>
              <p className="text-xs text-gray-300 font-sans mt-1">
                {verification?.details ||
                  'Each audit entry is bound to its predecessor via SHA-256 canonical hash chaining.'}
              </p>
              {summary?.latest_hash && (
                <div className="flex items-center gap-2 mt-2 text-[11px] font-mono text-gray-400">
                  <span className="text-gray-500">Latest Checkpoint:</span>
                  <span className="text-cyan-400 bg-navy-950 px-2 py-0.5 rounded border border-gray-800">
                    {summary.latest_hash.slice(0, 24)}...
                  </span>
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-3 self-end md:self-center">
            <button
              onClick={handleVerifyChain}
              disabled={verifying}
              className="flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-mono text-xs font-semibold shadow-md transition-all disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${verifying ? 'animate-spin' : ''}`} />
              {verifying ? 'Verifying Hashes...' : 'Verify Audit Integrity'}
            </button>
          </div>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <form onSubmit={handleFilterSubmit} className="p-4 rounded-xl border border-gray-800 bg-[#0d1526] shadow-xl space-y-3 font-mono text-xs">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          {/* Search text */}
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-gray-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search action, actor, details, hash..."
              className="w-full bg-navy-950 border border-gray-800 rounded pl-8 pr-3 py-1.5 text-gray-200 placeholder-gray-500 focus:outline-none focus:border-cyan-500"
            />
          </div>

          {/* Investigation filter */}
          <div>
            <select
              value={selectedInvestigation}
              onChange={(e) => setSelectedInvestigation(e.target.value)}
              className="w-full bg-navy-950 border border-gray-800 rounded px-2.5 py-1.5 text-gray-200 focus:outline-none focus:border-cyan-500"
            >
              <option value="">All Investigations (Global)</option>
              {investigations.map((inv) => (
                <option key={inv.id} value={inv.id}>
                  {inv.case_number} — {inv.name}
                </option>
              ))}
            </select>
          </div>

          {/* Event Category filter */}
          <div>
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="w-full bg-navy-950 border border-gray-800 rounded px-2.5 py-1.5 text-gray-200 focus:outline-none focus:border-cyan-500"
            >
              <option value="ALL">All Event Categories</option>
              <option value="authentication">Authentication</option>
              <option value="investigation">Investigation Management</option>
              <option value="evidence">Evidence Management</option>
              <option value="file_recovery">File Recovery</option>
              <option value="artifact_extraction">Artifact Extraction</option>
              <option value="ai_classification">AI Classification</option>
              <option value="explainability">Explainable AI</option>
              <option value="evidence_correlation">Evidence Correlation</option>
              <option value="investigation_timeline">Investigation Timeline</option>
              <option value="report_generation">Report Generation</option>
              <option value="user_management">User & Security</option>
              <option value="system">System / Background</option>
            </select>
          </div>

          {/* Status filter */}
          <div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full bg-navy-950 border border-gray-800 rounded px-2.5 py-1.5 text-gray-200 focus:outline-none focus:border-cyan-500"
            >
              <option value="ALL">All Statuses</option>
              <option value="SUCCESS">Success Only</option>
              <option value="FAILURE">Failures / Errors Only</option>
            </select>
          </div>
        </div>

        <div className="flex justify-end gap-2 pt-1">
          <button
            type="button"
            onClick={() => {
              setSearchQuery('');
              setSelectedInvestigation('');
              setCategoryFilter('ALL');
              setStatusFilter('ALL');
              loadLogs(1);
            }}
            className="px-3 py-1 rounded border border-gray-800 bg-navy-950 hover:bg-navy-900 text-gray-400 hover:text-gray-200"
          >
            Reset Filters
          </button>
          <button
            type="submit"
            className="px-4 py-1 rounded bg-cyan-700 hover:bg-cyan-600 text-white font-semibold"
          >
            Apply Filters
          </button>
        </div>
      </form>

      {/* Main Audit Trail Records Table */}
      <div className="rounded-xl border border-gray-800 bg-[#0d1526] shadow-xl overflow-hidden font-mono text-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-gray-800 bg-navy-950/80 text-gray-400 text-[11px] uppercase tracking-wider">
                <th className="py-3 px-3"># Seq</th>
                <th className="py-3 px-3">Timestamp (UTC)</th>
                <th className="py-3 px-3">Actor Identity</th>
                <th className="py-3 px-3">Category & Action</th>
                <th className="py-3 px-3">Target / Scope</th>
                <th className="py-3 px-3">Status</th>
                <th className="py-3 px-3">Hash Link (SHA-256)</th>
                <th className="py-3 px-3 text-right">Inspector</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/60">
              {loading ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-gray-400">
                    <div className="flex flex-col items-center justify-center gap-2">
                      <RefreshCw className="w-5 h-5 animate-spin text-cyan-400" />
                      <span>Reading tamper-evident forensic audit ledger...</span>
                    </div>
                  </td>
                </tr>
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-gray-400">
                    <div className="flex flex-col items-center justify-center gap-2">
                      <Shield className="w-8 h-8 text-gray-600" />
                      <span className="text-gray-300 font-semibold">No audit records found</span>
                      <span className="text-xs text-gray-500">Try broadening your search query or filter selection.</span>
                    </div>
                  </td>
                </tr>
              ) : (
                logs.map((row) => (
                  <tr key={row.id} className="hover:bg-navy-900/50 transition-colors group">
                    {/* Seq */}
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      <span className="font-bold text-cyan-400">
                        #{row.sequence_number || row.id.slice(0, 6)}
                      </span>
                    </td>

                    {/* Timestamp */}
                    <td className="py-2.5 px-3 whitespace-nowrap text-gray-400">
                      {row.timestamp ? (
                        <div className="flex items-center gap-1.5">
                          <Clock className="w-3 h-3 text-gray-500" />
                          <span>{new Date(row.timestamp).toISOString().replace('T', ' ').slice(0, 19)}</span>
                        </div>
                      ) : (
                        '—'
                      )}
                    </td>

                    {/* Actor Identity */}
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      {row.actor_id ? (
                        <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-indigo-950/60 border border-indigo-700/40 text-indigo-300 text-[11px]">
                          <UserCheck className="w-3 h-3 text-indigo-400" />
                          {row.actor_username || row.actor}
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-slate-900 border border-slate-700 text-slate-400 text-[11px]">
                          <Cpu className="w-3 h-3 text-slate-500" />
                          {row.actor || 'system'}
                        </span>
                      )}
                    </td>

                    {/* Category & Action */}
                    <td className="py-2.5 px-3">
                      <div className="flex flex-col">
                        <span className="text-gray-200 font-semibold text-xs">
                          {row.action}
                        </span>
                        <span className="text-[10px] text-gray-500 uppercase">
                          {row.event_category || 'system'}
                        </span>
                      </div>
                    </td>

                    {/* Target / Scope */}
                    <td className="py-2.5 px-3 max-w-[180px] truncate">
                      <div className="text-xs text-gray-300 truncate" title={row.target_id || ''}>
                        {row.target_type ? `${row.target_type}: ` : ''}
                        <span className="text-gray-400">{row.target_id || row.investigation_id || 'Global'}</span>
                      </div>
                    </td>

                    {/* Status */}
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      {getStatusBadge(row.status)}
                    </td>

                    {/* Hash Link */}
                    <td className="py-2.5 px-3 whitespace-nowrap">
                      {row.record_hash ? (
                        <div className="flex items-center gap-1">
                          <span
                            className="font-mono text-[11px] text-cyan-400/90 hover:underline cursor-pointer"
                            title={`Current Hash: ${row.record_hash}\nPrevious Hash: ${row.prev_hash || 'GENESIS'}`}
                            onClick={() => setSelectedRecord(row)}
                          >
                            {row.record_hash.slice(0, 10)}...
                          </span>
                          <button
                            onClick={() => handleCopy(row.record_hash, row.id)}
                            className="text-gray-500 hover:text-gray-300 p-1"
                            title="Copy SHA-256 Hash"
                          >
                            {copiedHash === row.id ? (
                              <Check className="w-3 h-3 text-emerald-400" />
                            ) : (
                              <Copy className="w-3 h-3" />
                            )}
                          </button>
                        </div>
                      ) : (
                        <span className="text-gray-600 text-xs">Legacy / Unchained</span>
                      )}
                    </td>

                    {/* Inspector Action */}
                    <td className="py-2.5 px-3 text-right whitespace-nowrap">
                      <button
                        onClick={() => setSelectedRecord(row)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-gray-700 bg-navy-800 hover:bg-navy-700 text-gray-300 text-[11px] transition-colors"
                      >
                        <Eye className="w-3 h-3 text-cyan-400" />
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination controls */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between p-3 border-t border-gray-800 bg-navy-950/60 text-xs text-gray-400">
            <div>
              Showing page <span className="text-gray-200 font-bold">{page}</span> of{' '}
              <span className="text-gray-200 font-bold">{totalPages}</span> ({totalRecords} records)
            </div>
            <div className="flex items-center gap-2">
              <button
                disabled={page <= 1}
                onClick={() => loadLogs(page - 1)}
                className="px-2.5 py-1 rounded border border-gray-800 bg-navy-900 hover:bg-navy-800 disabled:opacity-40 text-gray-300 flex items-center gap-1"
              >
                <ChevronLeft className="w-3.5 h-3.5" /> Prev
              </button>
              <button
                disabled={page >= totalPages}
                onClick={() => loadLogs(page + 1)}
                className="px-2.5 py-1 rounded border border-gray-800 bg-navy-900 hover:bg-navy-800 disabled:opacity-40 text-gray-300 flex items-center gap-1"
              >
                Next <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Record Inspector Modal */}
      {selectedRecord && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
          <div className="relative w-full max-w-3xl rounded-xl border border-gray-700 bg-[#0b1324] shadow-2xl p-6 font-mono max-h-[90vh] overflow-y-auto space-y-5">
            {/* Modal Header */}
            <div className="flex items-center justify-between border-b border-gray-800 pb-3">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-5 h-5 text-cyan-400" />
                <h3 className="text-sm font-bold text-gray-100">
                  Audit Record Inspector — #{selectedRecord.sequence_number || selectedRecord.id.slice(0, 8)}
                </h3>
              </div>
              <button
                onClick={() => setSelectedRecord(null)}
                className="text-gray-400 hover:text-gray-100 p-1 rounded-lg hover:bg-navy-900"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Core Identification */}
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-navy-950 border border-gray-800">
                <div className="text-[10px] uppercase text-gray-500">Record UUID</div>
                <div className="text-gray-200 truncate mt-1">{selectedRecord.id}</div>
              </div>

              <div className="p-3 rounded-lg bg-navy-950 border border-gray-800">
                <div className="text-[10px] uppercase text-gray-500">Action</div>
                <div className="text-cyan-400 font-bold mt-1">{selectedRecord.action}</div>
              </div>

              <div className="p-3 rounded-lg bg-navy-950 border border-gray-800">
                <div className="text-[10px] uppercase text-gray-500">Category</div>
                <div className="text-gray-200 uppercase mt-1">{selectedRecord.event_category || 'system'}</div>
              </div>

              <div className="p-3 rounded-lg bg-navy-950 border border-gray-800">
                <div className="text-[10px] uppercase text-gray-500">Actor Identity</div>
                <div className="text-indigo-300 font-bold mt-1">
                  {selectedRecord.actor_username || selectedRecord.actor}
                  {selectedRecord.actor_id && (
                    <span className="text-[10px] text-gray-500 block truncate">({selectedRecord.actor_id})</span>
                  )}
                </div>
              </div>

              <div className="p-3 rounded-lg bg-navy-950 border border-gray-800">
                <div className="text-[10px] uppercase text-gray-500">Timestamp (UTC)</div>
                <div className="text-gray-300 mt-1">{selectedRecord.timestamp || '—'}</div>
              </div>

              <div className="p-3 rounded-lg bg-navy-950 border border-gray-800">
                <div className="text-[10px] uppercase text-gray-500">Operation Status</div>
                <div className="mt-1">{getStatusBadge(selectedRecord.status)}</div>
              </div>
            </div>

            {/* Target and Network Context */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-navy-950 border border-gray-800 space-y-1">
                <div className="text-[10px] uppercase text-gray-500">Target & Case Ref</div>
                <div className="text-gray-300">
                  Target: <span className="text-gray-200">{selectedRecord.target_type || 'N/A'}</span> / {selectedRecord.target_id || 'N/A'}
                </div>
                <div className="text-gray-300">
                  Investigation: <span className="text-gray-200">{selectedRecord.investigation_id || 'System-Wide'}</span>
                </div>
              </div>

              <div className="p-3 rounded-lg bg-navy-950 border border-gray-800 space-y-1">
                <div className="text-[10px] uppercase text-gray-500">Network & Client Context</div>
                <div className="text-gray-300 flex items-center gap-1.5">
                  <Globe className="w-3 h-3 text-gray-500" />
                  IP: <span className="text-gray-200">{selectedRecord.ip_address || '127.0.0.1 (Local)'}</span>
                </div>
                <div className="text-gray-300 truncate">
                  User Agent: <span className="text-gray-400">{selectedRecord.user_agent || 'ForensicAI Web Console'}</span>
                </div>
              </div>
            </div>

            {/* Cryptographic Hash Chain Inspector */}
            <div className="p-4 rounded-lg bg-navy-950 border border-cyan-800/40 space-y-3">
              <div className="flex items-center gap-2 text-cyan-400 text-xs font-bold uppercase tracking-wider">
                <Hash className="w-4 h-4" />
                <span>Cryptographic SHA-256 Hash Chain Proof</span>
              </div>

              <div className="space-y-2 text-xs">
                <div>
                  <div className="text-[10px] text-gray-500 uppercase flex items-center gap-1">
                    <LinkIcon className="w-3 h-3" />
                    Previous Block Hash (H_k-1):
                  </div>
                  <div className="bg-[#060a12] p-2 rounded border border-gray-800 text-gray-400 text-[11px] break-all select-all">
                    {selectedRecord.prev_hash || '0'.repeat(64) + ' (GENESIS HASH)'}
                  </div>
                </div>

                <div>
                  <div className="text-[10px] text-cyan-400 uppercase flex items-center gap-1">
                    <Hash className="w-3 h-3" />
                    Current Record Hash (H_k = SHA256(Canonical Payload + Prev Hash)):
                  </div>
                  <div className="bg-[#060a12] p-2 rounded border border-cyan-700/50 text-cyan-300 font-bold text-[11px] break-all select-all flex items-center justify-between">
                    <span>{selectedRecord.record_hash}</span>
                    <button
                      onClick={() => handleCopy(selectedRecord.record_hash, 'modal-hash')}
                      className="ml-2 text-gray-400 hover:text-white"
                      title="Copy Hash"
                    >
                      {copiedHash === 'modal-hash' ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Structured Details JSON */}
            <div className="space-y-1.5 text-xs">
              <div className="text-[10px] uppercase text-gray-500">Operation Details Payload</div>
              <pre className="p-3 rounded-lg bg-[#060a12] border border-gray-800 text-emerald-400 text-[11px] overflow-x-auto max-h-48 font-mono">
                {JSON.stringify(selectedRecord.details || {}, null, 2)}
              </pre>
            </div>

            {/* Footer */}
            <div className="flex justify-end pt-2 border-t border-gray-800">
              <button
                onClick={() => setSelectedRecord(null)}
                className="px-4 py-1.5 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-200 text-xs font-semibold"
              >
                Close Inspector
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
