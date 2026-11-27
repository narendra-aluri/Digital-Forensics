import React, { useState, useEffect } from 'react';
import { FileSearch, Play, RefreshCw, CheckCircle2, AlertCircle, FileCode } from 'lucide-react';
import toast from 'react-hot-toast';
import api from '../services/api';
import PageHeader from '../components/PageHeader';
import DataTable from '../components/DataTable';
import Badge from '../components/Badge';
import ConfidenceBar from '../components/ConfidenceBar';
import EmptyState from '../components/EmptyState';

export default function FileRecovery() {
  const [investigations, setInvestigations] = useState([]);
  const [selectedInv, setSelectedInv] = useState('');
  const [evidenceList, setEvidenceList] = useState([]);
  const [selectedEvidence, setSelectedEvidence] = useState('');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [recovering, setRecovering] = useState(false);
  const [activeTab, setActiveTab] = useState('ALL');

  useEffect(() => {
    loadInvestigations();
  }, []);

  const loadInvestigations = async () => {
    try {
      const res = await api.investigations.getAll();
      const list = res.data?.investigations || res.investigations || (Array.isArray(res) ? res : []);
      setInvestigations(list);
      if (list.length > 0) {
        setSelectedInv(list[0].id);
      }
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    if (selectedInv) {
      loadEvidenceForInv(selectedInv);
      loadRecoveryResults(selectedInv);
    }
  }, [selectedInv]);

  const loadEvidenceForInv = async (invId) => {
    try {
      const res = await api.evidence.getAll({ investigation_id: invId });
      const list = res.data?.evidence || res.evidence || (Array.isArray(res) ? res : []);
      setEvidenceList(list);
      if (list.length > 0) {
        setSelectedEvidence(list[0].id);
      } else {
        setSelectedEvidence('');
      }
    } catch (err) {
      console.error('Failed to load evidence for investigation:', err);
      setEvidenceList([]);
      setSelectedEvidence('');
    }
  };

  const loadRecoveryResults = async (invId) => {
    if (!invId) {
      setResults([]);
      return;
    }
    try {
      setLoading(true);
      const res = await api.recovery.getResults(invId);
      const list = res.data?.recovered_artifacts || res.data?.artifacts || res.recovered_artifacts || res.artifacts || (Array.isArray(res.data) ? res.data : Array.isArray(res) ? res : []);
      setResults(list);
    } catch (err) {
      console.error('Failed to load recovery results:', err);
      setResults([]);
    } finally {
      setLoading(false);
    }
  };

  const handleStartRecovery = async () => {
    if (!selectedEvidence) {
      toast.error('Select an evidence file to perform file recovery carving');
      return;
    }
    try {
      setRecovering(true);
      const res = await api.recovery.start(selectedEvidence);
      const candidateCount = res.candidates_detected ?? res.data?.candidate_count ?? res.data?.artifacts_recovered ?? (res.data?.artifacts ? res.data.artifacts.length : 0);

      if (candidateCount > 0) {
        toast.success(`Recovery scan completed. ${candidateCount} candidate file(s) detected.`);
      } else {
        toast(
          res.message || 'Recovery scan completed. No supported file signatures were detected.',
          { icon: 'ℹ️' }
        );
      }

      await loadRecoveryResults(selectedInv);
    } catch (err) {
      console.error('Recovery carving failed:', err);
      const errMsg = err.response?.data?.message || err.response?.data?.error || err.message || 'Recovery failed. See the error details.';
      toast.error(`Recovery failed: ${errMsg}`);
    } finally {
      setRecovering(false);
    }
  };

  const filteredResults = results.filter((item) => {
    if (activeTab === 'ALL') return true;
    if (activeTab === 'RECOVERED') {
      const st = (item.recovery_status || item.validation_status || item.status || '').toLowerCase();
      return st.includes('recovered') || st.includes('validated');
    }
    if (activeTab === 'INCOMPLETE') {
      const st = (item.recovery_status || item.validation_status || '').toLowerCase();
      return st.includes('partial') || st.includes('incomplete');
    }
    if (activeTab === 'UNKNOWN') {
      const st = (item.recovery_status || item.validation_status || '').toLowerCase();
      return st.includes('unknown') || st.includes('not_validated');
    }
    return true;
  });

  const columns = [
    {
      header: 'Artifact / File Name',
      accessor: 'filename',
      sortable: true,
      render: (row) => (
        <div className="flex items-center gap-2">
          <FileCode className="w-4 h-4 text-purple-400 flex-shrink-0" />
          <span className="font-mono text-xs text-gray-200 font-semibold">
            {row.file_name || row.filename || row.artifact_name || (row.file_offset !== null && row.file_offset !== undefined ? `Carved_Offset_0x${Number(row.file_offset).toString(16).toUpperCase()}` : 'Artifact')}
          </span>
        </div>
      ),
    },
    {
      header: 'Detected Type',
      accessor: 'file_type',
      sortable: true,
      render: (row) => (
        <span className="uppercase text-xs font-mono text-purple-300 bg-purple-950/40 px-2 py-0.5 rounded border border-purple-800/40">
          {row.file_type || row.artifact_type || 'UNKNOWN'}
        </span>
      ),
    },
    {
      header: 'Offset',
      accessor: 'file_offset',
      sortable: true,
      render: (row) => {
        const off = row.file_offset ?? row.offset;
        return (
          <span className="font-mono text-xs text-cyan-400">
            {off !== null && off !== undefined ? `0x${Number(off).toString(16).toUpperCase()}` : '—'}
          </span>
        );
      },
    },
    {
      header: 'Status',
      accessor: 'recovery_status',
      sortable: true,
      render: (row) => {
        const st = row.recovery_status || row.validation_status || 'UNKNOWN';
        return <Badge variant={st}>{st}</Badge>;
      },
    },
    {
      header: 'Carved Size',
      accessor: 'file_size',
      sortable: true,
      render: (row) => {
        const bytes = row.file_size || row.size || 0;
        return <span className="font-mono text-xs text-gray-400">{(bytes / 1024).toFixed(1)} KB</span>;
      },
    },
    {
      header: 'Integrity Confidence',
      accessor: 'confidence',
      render: (row) => {
        const conf = row.confidence ?? row.confidence_score;
        return (
          <div className="w-28">
            {conf !== null && conf !== undefined ? (
              <ConfidenceBar value={conf} size="sm" />
            ) : (
              <span className="text-xs font-mono text-gray-500">Not Validated</span>
            )}
          </div>
        );
      },
    },
    {
      header: 'Carving Method',
      accessor: 'recovery_method',
      render: (row) => (
        <span className="text-xs font-mono text-gray-400">
          {row.recovery_method || 'Signature / Carving'}
        </span>
      ),
    },
    {
      header: 'SHA-256',
      accessor: 'sha256',
      render: (row) => (
        <span className="font-mono text-xs text-gray-500 truncate max-w-[120px] block" title={row.sha256}>
          {row.sha256 ? `${row.sha256.substring(0, 12)}...` : '—'}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Forensic File Recovery & Bitstream Carving"
        subtitle="Signature-based file carving, SQLite table reconstruction, and deleted block recovery"
        actionButton={
          <div className="flex items-center gap-3">
            <button
              onClick={() => loadRecoveryResults(selectedInv)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-700 bg-navy-800 hover:bg-navy-700 text-xs font-mono text-gray-300"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Sync
            </button>
          </div>
        }
      />

      {/* Target Selector & Action Bar */}
      <div className="p-5 rounded-xl border border-gray-800 bg-[#0d1526] shadow-xl flex flex-col md:flex-row items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-4 w-full md:w-auto">
          <div>
            <label className="block text-[11px] font-mono uppercase text-gray-400 mb-1">Investigation</label>
            <select
              value={selectedInv}
              onChange={(e) => setSelectedInv(e.target.value)}
              className="bg-navy-950 border border-gray-800 text-gray-200 text-sm rounded-lg px-3 py-1.5 font-mono focus:border-cyan-500"
            >
              <option value="">Select Investigation...</option>
              {investigations.map((inv) => (
                <option key={inv.id} value={inv.id}>
                  {inv.investigation_id || inv.id} - {inv.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-mono uppercase text-gray-400 mb-1">Target Evidence Image</label>
            <select
              value={selectedEvidence}
              onChange={(e) => setSelectedEvidence(e.target.value)}
              className="bg-navy-950 border border-gray-800 text-gray-200 text-sm rounded-lg px-3 py-1.5 font-mono focus:border-cyan-500 max-w-xs"
            >
              {evidenceList.length === 0 ? (
                <option value="">No evidence files available</option>
              ) : (
                evidenceList.map((ev) => (
                  <option key={ev.id} value={ev.id}>
                    {ev.filename} ({(ev.file_size / 1024).toFixed(0)} KB)
                  </option>
                ))
              )}
            </select>
          </div>
        </div>

        <button
          onClick={handleStartRecovery}
          disabled={recovering || !selectedEvidence}
          className="w-full md:w-auto flex items-center justify-center gap-2 px-6 py-2.5 rounded-lg bg-purple-600 hover:bg-purple-500 text-white font-semibold font-mono text-sm transition-all shadow-lg shadow-purple-950/50 disabled:opacity-50"
        >
          <Play className={`w-4 h-4 ${recovering ? 'animate-spin' : ''}`} />
          {recovering ? 'Carving Bitstream Sectors...' : 'Execute Recovery Carving'}
        </button>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-gray-800 pb-2">
        {['ALL', 'RECOVERED', 'INCOMPLETE', 'UNKNOWN'].map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`px-3 py-1.5 rounded-lg text-xs font-mono font-medium transition-colors ${
              activeTab === tab
                ? 'bg-purple-950/60 text-purple-400 border border-purple-800/60'
                : 'text-gray-400 hover:text-gray-200 hover:bg-navy-800'
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {!selectedInv ? (
        <EmptyState
          title="No Investigation Selected"
          description="Choose an active case from the dropdown above to view or trigger artifact carving."
        />
      ) : (
        <DataTable
          columns={columns}
          data={filteredResults}
          loading={loading}
          searchPlaceholder="Search carved artifacts by filename, type..."
          searchKey="filename"
        />
      )}
    </div>
  );
}
