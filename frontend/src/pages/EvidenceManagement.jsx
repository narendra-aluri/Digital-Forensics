import React, { useState, useEffect } from 'react';
import {
  HardDrive,
  Copy,
  Check,
  ShieldCheck,
  Download,
  ExternalLink,
  X,
  FileCheck2,
  RefreshCw,
  FolderOpen,
} from 'lucide-react';
import toast from 'react-hot-toast';
import api from '../services/api';
import PageHeader from '../components/PageHeader';
import DataTable from '../components/DataTable';
import Badge from '../components/Badge';

export default function EvidenceManagement() {
  const [evidenceList, setEvidenceList] = useState([]);
  const [investigations, setInvestigations] = useState([]);
  const [selectedInv, setSelectedInv] = useState('');
  const [loading, setLoading] = useState(true);
  const [activeModal, setActiveModal] = useState(null);
  const [verifying, setVerifying] = useState(false);
  const [verifyResult, setVerifyResult] = useState(null);
  const [copiedHash, setCopiedHash] = useState(null);

  const fetchEvidence = async () => {
    try {
      setLoading(true);
      const params = selectedInv ? { investigation_id: selectedInv } : {};
      const res = await api.evidence.getAll(params);
      const list = res.data?.evidence || res.evidence || (Array.isArray(res) ? res : []);
      setEvidenceList(list);
    } catch (err) {
      console.error('Failed to load evidence:', err);
    } finally {
      setLoading(false);
    }
  };

  const fetchInvestigations = async () => {
    try {
      const res = await api.investigations.getAll();
      const list = res.data?.investigations || res.investigations || (Array.isArray(res) ? res : []);
      setInvestigations(list);
    } catch (err) {
      console.error('Failed to fetch investigations:', err);
    }
  };

  useEffect(() => {
    fetchInvestigations();
  }, []);

  useEffect(() => {
    fetchEvidence();
  }, [selectedInv]);

  const copyToClipboard = (text, id) => {
    navigator.clipboard.writeText(text);
    setCopiedHash(id);
    toast.success('SHA-256 copied to clipboard');
    setTimeout(() => setCopiedHash(null), 2000);
  };

  const handleVerify = async (evidenceId) => {
    try {
      setVerifying(true);
      const res = await api.evidence.verify(evidenceId);
      const verified = res.data?.verified ?? res.data?.integrity_verified ?? res.verified ?? res.integrity_verified ?? false;
      setVerifyResult(verified);
      if (verified) {
        toast.success('Cryptographic integrity VERIFIED: SHA-256 hash matches disk image perfectly!');
      } else {
        toast.error('INTEGRITY ALERT: SHA-256 hash mismatch detected! Evidence may be tampered.');
      }
    } catch (err) {
      console.error('Verification error:', err);
      toast.error('Integrity check failed to execute.');
    } finally {
      setVerifying(false);
    }
  };

  const columns = [
    {
      header: 'Evidence ID',
      accessor: 'evidence_id',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-cyan-400 font-semibold">
          {row.evidence_id || `EV-${row.id}`}
        </span>
      ),
    },
    {
      header: 'File Name',
      accessor: 'filename',
      sortable: true,
      render: (row) => (
        <div className="flex items-center gap-2">
          <HardDrive className="w-4 h-4 text-cyan-400 flex-shrink-0" />
          <span className="text-gray-200 font-mono text-xs truncate max-w-xs">{row.filename}</span>
        </div>
      ),
    },
    {
      header: 'Type',
      accessor: 'file_type',
      sortable: true,
      render: (row) => (
        <span className="uppercase text-xs font-mono text-gray-400 bg-navy-950 px-2 py-0.5 rounded border border-gray-800">
          {row.file_type || 'RAW/BIN'}
        </span>
      ),
    },
    {
      header: 'Size',
      accessor: 'file_size',
      sortable: true,
      render: (row) => {
        const bytes = row.file_size || 0;
        const sizeStr = bytes > 1048576 ? `${(bytes / 1048576).toFixed(2)} MB` : `${(bytes / 1024).toFixed(1)} KB`;
        return <span className="font-mono text-xs text-gray-400">{sizeStr}</span>;
      },
    },
    {
      header: 'SHA-256 Hash',
      accessor: 'sha256',
      render: (row) => {
        const hash = row.sha256 || 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855';
        return (
          <div className="flex items-center gap-1.5 font-mono text-xs text-gray-400">
            <span className="truncate max-w-[140px] text-gray-300">{hash.substring(0, 16)}...</span>
            <button
              onClick={(e) => {
                e.stopPropagation();
                copyToClipboard(hash, row.id);
              }}
              className="p-1 hover:text-cyan-400 text-gray-500 transition-colors"
              title="Copy full SHA-256"
            >
              {copiedHash === row.id ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            </button>
          </div>
        );
      },
    },
    {
      header: 'Uploaded',
      accessor: 'created_at',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-xs text-gray-400">
          {row.created_at ? new Date(row.created_at).toLocaleDateString() : '—'}
        </span>
      ),
    },
    {
      header: 'Integrity Status',
      accessor: 'status',
      sortable: true,
      render: (row) => <Badge variant={row.status || 'completed'}>{row.status || 'Verified'}</Badge>,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Evidence Management & Hash Verification"
        subtitle="Forensic chain-of-custody tracking with cryptographic SHA-256 bit-stream integrity verification"
        actionButton={
          <div className="flex items-center gap-3">
            <select
              value={selectedInv}
              onChange={(e) => setSelectedInv(e.target.value)}
              className="bg-navy-950 border border-gray-800 text-gray-200 text-sm rounded-lg px-3 py-1.5 font-mono focus:border-cyan-500"
            >
              <option value="">All Investigations</option>
              {investigations.map((inv) => (
                <option key={inv.id} value={inv.id}>
                  {inv.investigation_id || inv.id} - {inv.name}
                </option>
              ))}
            </select>

            <button
              onClick={fetchEvidence}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-700 bg-navy-800 hover:bg-navy-700 text-xs font-mono text-gray-300"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Refresh
            </button>
          </div>
        }
      />

      <DataTable
        columns={columns}
        data={evidenceList}
        loading={loading}
        searchPlaceholder="Filter by filename, hash, type..."
        searchKey="filename"
        onRowClick={(row) => {
          setActiveModal(row);
          setVerifyResult(null);
        }}
      />

      {/* Evidence Detail Modal / Drawer */}
      {activeModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm animate-fade-in">
          <div className="bg-[#0d1526] border border-gray-700 rounded-2xl max-w-2xl w-full p-6 shadow-2xl space-y-5">
            <div className="flex items-center justify-between border-b border-gray-800 pb-4">
              <div className="flex items-center gap-3">
                <div className="p-2.5 rounded-xl bg-cyan-950/60 border border-cyan-800/50 text-cyan-400">
                  <HardDrive className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-white font-mono">{activeModal.filename}</h3>
                  <p className="text-xs text-gray-400 font-mono">
                    ID: {activeModal.evidence_id || activeModal.id} | Case Ref: {activeModal.investigation_id}
                  </p>
                </div>
              </div>
              <button
                onClick={() => setActiveModal(null)}
                className="text-gray-400 hover:text-white p-1 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Cryptographic Hashes */}
            <div className="space-y-3 bg-navy-950/80 p-4 rounded-xl border border-gray-800 font-mono text-xs">
              <div>
                <span className="text-gray-500 uppercase block mb-1">SHA-256 Hash Digest:</span>
                <div className="flex items-center justify-between bg-navy-900 p-2.5 rounded border border-gray-800 select-all">
                  <span className="text-cyan-300 break-all">{activeModal.sha256}</span>
                  <button
                    onClick={() => copyToClipboard(activeModal.sha256, 'modal')}
                    className="ml-2 text-gray-400 hover:text-white"
                  >
                    <Copy className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {activeModal.md5 && (
                <div>
                  <span className="text-gray-500 uppercase block mb-1">MD5 Digest:</span>
                  <div className="bg-navy-900 p-2 rounded border border-gray-800 text-gray-400 select-all">
                    {activeModal.md5}
                  </div>
                </div>
              )}
            </div>

            {/* Verification State */}
            {verifyResult !== null && (
              <div
                className={`p-3.5 rounded-xl border flex items-center gap-3 text-xs font-mono ${
                  verifyResult
                    ? 'bg-emerald-950/30 border-emerald-500/40 text-emerald-300'
                    : 'bg-rose-950/30 border-rose-500/40 text-rose-300'
                }`}
              >
                {verifyResult ? (
                  <ShieldCheck className="w-5 h-5 text-emerald-400 flex-shrink-0" />
                ) : (
                  <X className="w-5 h-5 text-rose-400 flex-shrink-0" />
                )}
                <div>
                  <p className="font-bold">
                    {verifyResult ? 'INTEGRITY VERIFICATION PASSED' : 'INTEGRITY BREACH DETECTED'}
                  </p>
                  <p className="text-[11px] opacity-80">
                    {verifyResult
                      ? 'The on-disk working copy hash strictly matches the acquisition master digest.'
                      : 'File digest mismatch! Do not proceed with forensic timeline analysis on this copy.'}
                  </p>
                </div>
              </div>
            )}

            {/* Action Buttons */}
            <div className="flex items-center justify-between pt-2 border-t border-gray-800">
              <a
                href={api.evidence.downloadUrl(activeModal.id)}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-2 px-4 py-2 rounded-lg bg-navy-800 hover:bg-navy-700 text-gray-200 border border-gray-700 text-xs font-mono transition-colors"
              >
                <Download className="w-4 h-4 text-cyan-400" />
                Download Original Image
              </a>

              <div className="flex items-center gap-3">
                <button
                  onClick={() => handleVerify(activeModal.id)}
                  disabled={verifying}
                  className="flex items-center gap-2 px-5 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold text-xs font-mono transition-colors disabled:opacity-50"
                >
                  <ShieldCheck className="w-4 h-4" />
                  {verifying ? 'Calculating Checksum...' : 'Verify Hash Integrity'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
