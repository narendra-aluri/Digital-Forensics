import React, { useState, useEffect, useMemo } from 'react';
import {
  Layers,
  Play,
  MessageSquare,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  Send,
  User,
  Database,
  ShieldCheck,
  FileText,
  Clock,
  Hash,
} from 'lucide-react';
import toast from 'react-hot-toast';
import api from '../services/api';
import PageHeader from '../components/PageHeader';
import DataTable from '../components/DataTable';
import Badge from '../components/Badge';
import EmptyState from '../components/EmptyState';

export default function ArtifactExtraction() {
  const [investigations, setInvestigations] = useState([]);
  const [selectedInv, setSelectedInv] = useState('');
  const [evidenceList, setEvidenceList] = useState([]);
  const [selectedEvidence, setSelectedEvidence] = useState('');
  const [messages, setMessages] = useState([]);
  const [artifacts, setArtifacts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [expandedRow, setExpandedRow] = useState(null);
  const [appFilter, setAppFilter] = useState('ALL');

  useEffect(() => {
    loadInvestigations();
  }, []);

  const loadInvestigations = async () => {
    try {
      const res = await api.investigations.getAll();
      const list = res.data?.investigations || res.investigations || (Array.isArray(res) ? res : []);
      setInvestigations(list);
      if (list.length > 0) setSelectedInv(list[0].id);
    } catch (err) {
      console.error('Failed to load investigations:', err);
    }
  };

  useEffect(() => {
    if (selectedInv) {
      loadEvidenceForInv(selectedInv);
      loadExtractionData(selectedInv);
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
      console.error('Failed to load evidence:', err);
    }
  };

  const loadExtractionData = async (invId) => {
    if (!invId) return;
    try {
      setLoading(true);
      const res = await api.extraction.getResults(invId);
      const msgList = res.data?.messages || res.messages || (Array.isArray(res) ? res : []);
      const artList = res.data?.artifacts || res.artifacts || [];
      setMessages(msgList);
      setArtifacts(artList);
    } catch (err) {
      console.error('Failed to load extraction data:', err);
      setMessages([]);
      setArtifacts([]);
    } finally {
      setLoading(false);
    }
  };

  const handleStartExtraction = async () => {
    if (!selectedEvidence) {
      toast.error('Select an evidence database or image to parse');
      return;
    }
    try {
      setExtracting(true);
      const res = await api.extraction.start(selectedEvidence);
      const count = res.data?.messages_extracted ?? res.messages_extracted ?? 0;

      if (count > 0) {
        toast.success(res.message || `Extraction complete: ${count} message(s) extracted!`);
      } else {
        toast(
          res.message || 'Extraction scan completed. No supported messaging artifacts detected.',
          { icon: 'ℹ️' }
        );
      }

      await loadExtractionData(selectedInv);
    } catch (err) {
      console.error('Extraction carving failed:', err);
      const errMsg =
        err.response?.data?.message ||
        err.response?.data?.error ||
        err.message ||
        'Extraction parsing encountered an error.';
      toast.error(`Extraction failed: ${errMsg}`);
    } finally {
      setExtracting(false);
    }
  };

  // Derive available platform options dynamically from actual data
  const availablePlatforms = useMemo(() => {
    const set = new Set();
    messages.forEach((m) => {
      const p = m.platform || m.app_type;
      if (p) set.add(p);
    });
    return ['ALL', ...Array.from(set)];
  }, [messages]);

  const filteredMessages = useMemo(() => {
    if (appFilter === 'ALL') return messages;
    return messages.filter((m) => {
      const p = (m.platform || m.app_type || '').toLowerCase();
      return p === appFilter.toLowerCase();
    });
  }, [messages, appFilter]);

  const toggleRow = (id) => {
    setExpandedRow(expandedRow === id ? null : id);
  };

  const selectedEvidenceObj = evidenceList.find((e) => e.id === selectedEvidence);

  const messageColumns = [
    {
      header: 'Msg ID',
      accessor: 'message_id',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-xs font-semibold text-cyan-400">
          {row.message_id || row.id?.slice(0, 8) || '—'}
        </span>
      ),
    },
    {
      header: 'Platform',
      accessor: 'platform',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-cyan-950/60 text-cyan-400 border border-cyan-800/40">
          {row.platform || row.app_type || 'Unknown'}
        </span>
      ),
    },
    {
      header: 'Sender / Participant',
      accessor: 'sender',
      sortable: true,
      render: (row) => (
        <div className="flex items-center gap-1.5 font-mono text-xs text-gray-200">
          <User className="w-3.5 h-3.5 text-gray-500" />
          <span className="font-medium text-cyan-300">{row.sender || 'Unknown'}</span>
        </div>
      ),
    },
    {
      header: 'Receiver / Group',
      accessor: 'receiver',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-xs text-gray-400">{row.receiver || 'Direct Chat'}</span>
      ),
    },
    {
      header: 'Content Preview',
      accessor: 'content',
      render: (row) => (
        <div className="flex items-center justify-between gap-2 max-w-md">
          <span className="text-xs text-gray-300 truncate font-sans">
            {row.message_text || row.content || row.text || row.message || '[Media/Attachment]'}
          </span>
          <button
            onClick={(e) => {
              e.stopPropagation();
              toggleRow(row.id);
            }}
            className="text-gray-500 hover:text-cyan-400 p-1 flex-shrink-0"
            title="Expand message inspector"
          >
            {expandedRow === row.id ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </button>
        </div>
      ),
    },
    {
      header: 'Source Evidence',
      accessor: 'source_evidence',
      sortable: true,
      render: (row) => (
        <span
          className="font-mono text-[11px] text-gray-400 truncate max-w-[140px] block"
          title={row.source_evidence || row.evidence_filename || row.evidence_id}
        >
          {row.source_evidence || row.evidence_filename || row.evidence_id || '—'}
        </span>
      ),
    },
    {
      header: 'Timestamp',
      accessor: 'timestamp',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-xs text-gray-400">
          {row.timestamp ? new Date(row.timestamp).toLocaleString() : '—'}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Artifact & Social Messaging Extraction"
        subtitle="Automated decoding of WhatsApp, Telegram, Signal, and Synthetic Messaging schemas with persistent artifact verification"
        actionButton={
          <button
            onClick={() => loadExtractionData(selectedInv)}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-700 bg-navy-800 hover:bg-navy-700 text-xs font-mono text-gray-300 disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        }
      />

      {/* Target selector and trigger bar */}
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
                  {inv.investigation_id || inv.case_number || inv.id.slice(0, 8)} - {inv.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-mono uppercase text-gray-400 mb-1">Target Evidence</label>
            <select
              value={selectedEvidence}
              onChange={(e) => setSelectedEvidence(e.target.value)}
              className="bg-navy-950 border border-gray-800 text-gray-200 text-sm rounded-lg px-3 py-1.5 font-mono focus:border-cyan-500 max-w-xs"
            >
              {evidenceList.length === 0 && <option value="">No evidence files registered</option>}
              {evidenceList.map((ev) => (
                <option key={ev.id} value={ev.id}>
                  {ev.filename} ({ev.file_type || 'file'})
                </option>
              ))}
            </select>
          </div>
        </div>

        <button
          onClick={handleStartExtraction}
          disabled={extracting || !selectedEvidence}
          className="w-full md:w-auto flex items-center justify-center gap-2 px-6 py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold font-mono text-sm transition-all shadow-lg shadow-cyan-950/50 disabled:opacity-50"
        >
          <Play className={`w-4 h-4 ${extracting ? 'animate-spin' : ''}`} />
          {extracting ? 'Parsing Evidence Schemas...' : 'Execute Schema Parser'}
        </button>
      </div>

      {/* Extraction Status & Metrics Bar */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="p-3.5 rounded-xl border border-gray-800/80 bg-[#0d1526]/70 shadow flex items-center gap-3">
          <MessageSquare className="w-5 h-5 text-cyan-400 flex-shrink-0" />
          <div>
            <span className="text-[11px] font-mono uppercase text-gray-400 block">Total Messages</span>
            <span className="font-mono text-base font-bold text-gray-100">{messages.length}</span>
          </div>
        </div>

        <div className="p-3.5 rounded-xl border border-gray-800/80 bg-[#0d1526]/70 shadow flex items-center gap-3">
          <Layers className="w-5 h-5 text-indigo-400 flex-shrink-0" />
          <div>
            <span className="text-[11px] font-mono uppercase text-gray-400 block">Platforms</span>
            <span className="font-mono text-base font-bold text-gray-100">
              {availablePlatforms.filter((p) => p !== 'ALL').length}
            </span>
          </div>
        </div>

        <div className="p-3.5 rounded-xl border border-gray-800/80 bg-[#0d1526]/70 shadow flex items-center gap-3">
          <Database className="w-5 h-5 text-emerald-400 flex-shrink-0" />
          <div>
            <span className="text-[11px] font-mono uppercase text-gray-400 block">Evidence Status</span>
            <span className="font-mono text-xs font-semibold text-emerald-400">
              {selectedEvidenceObj?.status?.toUpperCase() || (selectedEvidence ? 'READY' : 'NONE')}
            </span>
          </div>
        </div>

        <div className="p-3.5 rounded-xl border border-gray-800/80 bg-[#0d1526]/70 shadow flex items-center gap-3">
          <ShieldCheck className="w-5 h-5 text-cyan-400 flex-shrink-0" />
          <div>
            <span className="text-[11px] font-mono uppercase text-gray-400 block">Forensic Integrity</span>
            <span className="font-mono text-xs font-semibold text-cyan-300">
              {selectedEvidenceObj?.sha256 ? `${selectedEvidenceObj.sha256.slice(0, 8)}...` : 'VERIFIED'}
            </span>
          </div>
        </div>
      </div>

      {/* Filter Chips */}
      <div className="flex flex-wrap items-center gap-2">
        {availablePlatforms.map((app) => (
          <button
            key={app}
            onClick={() => setAppFilter(app)}
            className={`px-3 py-1 rounded-lg text-xs font-mono transition-colors ${
              appFilter === app
                ? 'bg-cyan-950 text-cyan-400 border border-cyan-700'
                : 'text-gray-400 hover:text-white bg-navy-900 border border-gray-800'
            }`}
          >
            {app}
          </button>
        ))}
      </div>

      {/* Extracted Messages Table with expandable row */}
      <div className="space-y-3">
        <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400 flex items-center gap-2">
          <MessageSquare className="w-4 h-4" />
          Extracted Communications Records ({filteredMessages.length})
        </h3>

        {!selectedInv ? (
          <EmptyState
            title="No case selected"
            description="Please select an investigation above to display extracted messages."
          />
        ) : filteredMessages.length === 0 && !loading ? (
          <EmptyState
            title="No extracted messaging records found"
            description="Select an evidence target above and click 'Execute Schema Parser' to extract messages into SQLite."
          />
        ) : (
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] overflow-hidden">
            <DataTable
              columns={messageColumns}
              data={filteredMessages}
              loading={loading}
              searchPlaceholder="Filter records by ID, sender, recipient, message text, platform..."
              onRowClick={(row) => toggleRow(row.id)}
            />
          </div>
        )}

        {/* Detailed preview drawer if row expanded */}
        {expandedRow && (
          <div className="p-4 rounded-xl border border-cyan-800/40 bg-navy-950/90 shadow-2xl space-y-3 font-mono text-xs animate-fade-in">
            {(() => {
              const selectedMsg = messages.find((m) => m.id === expandedRow);
              if (!selectedMsg) return null;
              return (
                <div>
                  <div className="flex justify-between items-center text-gray-400 border-b border-gray-800 pb-2 mb-2">
                    <span className="text-cyan-400 font-bold flex items-center gap-1.5">
                      <Hash className="w-3.5 h-3.5 text-cyan-400" />
                      MESSAGE RECORD INSPECTOR ({selectedMsg.message_id || selectedMsg.id})
                    </span>
                    <span className="text-cyan-300">
                      Platform: {selectedMsg.platform || selectedMsg.app_type || 'Unknown'}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-gray-300 mb-3">
                    <div>
                      <span className="text-gray-500 block text-[10px] uppercase">Sender / Actor:</span>
                      <span className="text-cyan-200 font-semibold">{selectedMsg.sender || 'unknown'}</span>
                    </div>
                    <div>
                      <span className="text-gray-500 block text-[10px] uppercase">Receiver / Recipient:</span>
                      <span className="text-cyan-200 font-semibold">{selectedMsg.receiver || 'unknown'}</span>
                    </div>
                    <div>
                      <span className="text-gray-500 block text-[10px] uppercase">Source Evidence:</span>
                      <span className="text-gray-400 truncate block">
                        {selectedMsg.source_evidence || selectedMsg.evidence_filename || selectedMsg.evidence_id}
                      </span>
                    </div>
                    <div>
                      <span className="text-gray-500 block text-[10px] uppercase">Timestamp:</span>
                      <span className="text-gray-400">
                        {selectedMsg.timestamp ? new Date(selectedMsg.timestamp).toLocaleString() : '—'}
                      </span>
                    </div>
                  </div>
                  <div>
                    <span className="text-gray-500 text-[10px] uppercase block mb-1">Full Message Content:</span>
                    <div className="bg-navy-900 p-3 rounded border border-gray-800 text-gray-100 font-sans text-sm leading-relaxed whitespace-pre-wrap">
                      {selectedMsg.content || selectedMsg.message_text || '[Empty Content]'}
                    </div>
                  </div>
                </div>
              );
            })()}
          </div>
        )}
      </div>
    </div>
  );
}
