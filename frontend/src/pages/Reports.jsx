import React, { useState, useEffect } from 'react';
import {
  FileText,
  Download,
  ShieldCheck,
  ShieldAlert,
  FileDown,
  CheckCircle2,
  AlertCircle,
  Clock,
  Layers,
  Database,
  RefreshCw,
  HardDrive,
  MessageSquare,
  FileCheck,
  Cpu,
  Share2,
  Check,
  X,
  Search,
  ExternalLink,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { api } from '../services/api';
import PageHeader from '../components/PageHeader';
import Badge from '../components/Badge';
import LoadingSpinner from '../components/LoadingSpinner';

const REPORT_TYPES = [
  {
    id: 'complete',
    name: 'Complete Forensic Investigation Report',
    description: 'Comprehensive report synthesizing all evidentiary modules (Sections A through N).',
    badge: 'ALL MODULES',
  },
  {
    id: 'evidence_integrity',
    name: 'Evidence Acquisition & SHA-256 Integrity Report',
    description: 'Evidence item inventory, file sizes, SHA-256 digests, and chain-of-custody checks.',
    badge: 'EVIDENCE ONLY',
  },
  {
    id: 'communication_analysis',
    name: 'Communication Analysis Report',
    description: 'Extracted messaging transcripts, participant metadata, and multiclass AI threat classifications.',
    badge: 'COMMUNICATIONS',
  },
  {
    id: 'ai_explainability',
    name: 'AI Explainability (XAI) Attribution Report',
    description: 'Mathematical token weights, model coefficients, alternative class likelihoods, and XAI guidance.',
    badge: 'EXPLAINABILITY',
  },
  {
    id: 'evidence_correlation',
    name: 'Evidence Correlation Topology Report',
    description: 'Participant topologies, temporal co-occurrences, and cross-platform relationship matrices.',
    badge: 'CORRELATION',
  },
  {
    id: 'investigation_timeline',
    name: 'Investigation Timeline Reconstruction Report',
    description: 'Chronological event reconstruction with dual original/recorded timestamps in examiner timezone.',
    badge: 'TIMELINE',
  },
  {
    id: 'audit_trail',
    name: 'Tamper-Evident Audit Trail Report',
    description: 'Monotonically sequenced SHA-256 hash-chain logs, session telemetry, and verification certificate.',
    badge: 'AUDIT LOGS',
  },
];

export default function Reports() {
  const [investigations, setInvestigations] = useState([]);
  const [selectedInvId, setSelectedInvId] = useState('');
  const [selectedReportType, setSelectedReportType] = useState('complete');
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  // Preview & Readiness State
  const [previewData, setPreviewData] = useState(null);
  const [loadingPreview, setLoadingPreview] = useState(false);

  // Reports History State
  const [reportsHistory, setReportsHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  // Verification Modal State
  const [verifyingReportId, setVerifyingReportId] = useState(null);
  const [verificationResult, setVerificationResult] = useState(null);
  const [showVerifyModal, setShowVerifyModal] = useState(false);

  // Retrieve user preferred timezone
  const userPreferences = (() => {
    try {
      return JSON.parse(localStorage.getItem('forensic_preferences') || '{}');
    } catch {
      return {};
    }
  })();
  const userTimezone = userPreferences.timezone || 'UTC';

  useEffect(() => {
    loadInitialData();
  }, []);

  const loadInitialData = async () => {
    try {
      setLoading(true);
      const res = await api.reports.getInvestigations();
      const list = res.investigations || res.data || [];
      setInvestigations(list);

      if (list.length > 0) {
        const firstId = list[0].id;
        setSelectedInvId(firstId);
        loadPreviewAndHistory(firstId);
      }
    } catch (err) {
      console.error('Failed to load investigations for reporting:', err);
      toast.error('Unable to retrieve investigations directory.');
    } finally {
      setLoading(false);
    }
  };

  const loadPreviewAndHistory = async (invId) => {
    if (!invId) return;
    try {
      setLoadingPreview(true);
      setLoadingHistory(true);
      const [prevRes, histRes] = await Promise.all([
        api.reports.preview(invId, { report_type: selectedReportType }),
        api.reports.getHistory(invId),
      ]);

      if (prevRes.success) {
        setPreviewData(prevRes);
      }
      if (histRes.success) {
        setReportsHistory(histRes.reports || histRes.data || []);
      }
    } catch (err) {
      console.error('Failed to load preview/history:', err);
    } finally {
      setLoadingPreview(false);
      setLoadingHistory(false);
    }
  };

  const handleSelectInvestigation = (e) => {
    const invId = e.target.value;
    setSelectedInvId(invId);
    if (invId) {
      loadPreviewAndHistory(invId);
    } else {
      setPreviewData(null);
      setReportsHistory([]);
    }
  };

  // Generate Report
  const handleGenerateReport = async () => {
    if (!selectedInvId) {
      toast.error('Please select an investigation first.');
      return;
    }

    try {
      setGenerating(true);
      toast('Synthesizing forensic PDF with ReportLab & calculating SHA-256...', { icon: '⏳' });

      const res = await api.reports.generate({
        investigation_id: selectedInvId,
        report_type: selectedReportType,
        timezone: userTimezone,
      });

      if (res.success && res.report) {
        toast.success('Forensic PDF Report compiled and cryptographically registered!');
        // Refresh history
        const histRes = await api.reports.getHistory(selectedInvId);
        if (histRes.success) {
          setReportsHistory(histRes.reports || histRes.data || []);
        }
      }
    } catch (err) {
      const msg = err.response?.data?.message || 'Failed to compile forensic report.';
      toast.error(msg);
    } finally {
      setGenerating(false);
    }
  };

  // Direct Download
  const handleDownload = async (report) => {
    try {
      toast('Retrieving binary stream from storage vault...', { icon: '📥' });
      await api.reports.download(report.id, report.filename);
      toast.success(`Downloaded: ${report.filename}`);
    } catch (err) {
      toast.error('Failed to download report PDF.');
    }
  };

  // Verify Report Integrity
  const handleVerifyIntegrity = async (report) => {
    try {
      setVerifyingReportId(report.id);
      const res = await api.reports.verify(report.id);
      setVerificationResult(res);
      setShowVerifyModal(true);
      if (res.verified) {
        toast.success('Report cryptographic integrity verified!');
      } else {
        toast.error('Integrity check failed: File hash mismatch!');
      }
    } catch (err) {
      const data = err.response?.data;
      if (data) {
        setVerificationResult(data);
        setShowVerifyModal(true);
      } else {
        toast.error('Unable to execute report verification.');
      }
    } finally {
      setVerifyingReportId(null);
    }
  };

  const selectedInvObj = investigations.find((i) => i.id === selectedInvId);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[50vh] space-y-4">
        <LoadingSpinner size="lg" />
        <span className="font-mono text-sm text-gray-400">Loading forensic report subsystem...</span>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <PageHeader
        title="Forensic Report Generation & Verification"
        subtitle="Generate structured forensic PDF investigation reports supporting digital evidence preservation principles and independent SHA-256 integrity verification"
      />

      {/* Target Investigation Selector */}
      <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-gray-800 pb-4">
          <div>
            <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400 flex items-center gap-2">
              <Database className="w-4 h-4" />
              Target Case Investigation
            </h3>
            <p className="text-xs text-gray-400 mt-0.5">
              Select the active case file. Reports strictly retrieve records belonging to the selected case.
            </p>
          </div>

          <select
            value={selectedInvId}
            onChange={handleSelectInvestigation}
            className="bg-navy-950 border border-gray-800 text-gray-200 text-sm rounded-lg px-3.5 py-2 font-mono focus:border-cyan-500 max-w-md w-full"
          >
            <option value="">Select Investigation...</option>
            {investigations.map((inv) => (
              <option key={inv.id} value={inv.id}>
                {inv.case_number ? `[${inv.case_number}] ` : ''}{inv.name} ({inv.status.toUpperCase()})
              </option>
            ))}
          </select>
        </div>

        {/* Selected Case Details Banner */}
        {selectedInvObj && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 font-mono text-xs pt-1">
            <div className="p-3 rounded-lg bg-navy-950 border border-gray-800 space-y-0.5">
              <span className="text-gray-500 uppercase text-[10px]">Case Number:</span>
              <p className="text-cyan-400 font-bold">{selectedInvObj.case_number || 'N/A'}</p>
            </div>
            <div className="p-3 rounded-lg bg-navy-950 border border-gray-800 space-y-0.5">
              <span className="text-gray-500 uppercase text-[10px]">Status / Priority:</span>
              <p className="text-gray-200 font-semibold uppercase">{selectedInvObj.status} / {selectedInvObj.priority}</p>
            </div>
            <div className="p-3 rounded-lg bg-navy-950 border border-gray-800 space-y-0.5">
              <span className="text-gray-500 uppercase text-[10px]">Lead Examiner:</span>
              <p className="text-gray-300 truncate">{selectedInvObj.investigator || 'N/A'}</p>
            </div>
            <div className="p-3 rounded-lg bg-navy-950 border border-gray-800 space-y-0.5">
              <span className="text-gray-500 uppercase text-[10px]">Report Timezone:</span>
              <p className="text-purple-400 font-semibold">{userTimezone}</p>
            </div>
          </div>
        )}
      </div>

      {/* Report Configuration & Data Readiness (2 Columns) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Report Type Selector (2 cols) */}
        <div className="lg:col-span-2 rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-4">
          <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400 border-b border-gray-800 pb-3 flex items-center gap-2">
            <Layers className="w-4 h-4" />
            Select Evidentiary Report Scope
          </h3>

          <div className="space-y-2.5">
            {REPORT_TYPES.map((type) => {
              const isSelected = selectedReportType === type.id;
              return (
                <div
                  key={type.id}
                  onClick={() => setSelectedReportType(type.id)}
                  className={`p-3.5 rounded-xl border transition-all cursor-pointer flex items-start gap-3.5 ${
                    isSelected
                      ? 'bg-cyan-950/30 border-cyan-500/80 shadow-md shadow-cyan-950/40'
                      : 'bg-navy-950/70 border-gray-800/80 hover:border-gray-700 hover:bg-navy-900/40'
                  }`}
                >
                  <div className="pt-0.5">
                    <div
                      className={`w-4 h-4 rounded-full border flex items-center justify-center ${
                        isSelected
                          ? 'border-cyan-400 bg-cyan-500'
                          : 'border-gray-600 bg-navy-900'
                      }`}
                    >
                      {isSelected && <div className="w-1.5 h-1.5 rounded-full bg-white" />}
                    </div>
                  </div>

                  <div className="flex-1 space-y-0.5">
                    <div className="flex items-center justify-between">
                      <span className={`text-xs font-bold font-mono ${isSelected ? 'text-cyan-300' : 'text-gray-200'}`}>
                        {type.name}
                      </span>
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-navy-900 text-gray-400 border border-gray-800">
                        {type.badge}
                      </span>
                    </div>
                    <p className="text-[11px] text-gray-400 leading-relaxed">
                      {type.description}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="pt-4 border-t border-gray-800 flex items-center justify-between gap-4">
            <span className="text-xs font-mono text-gray-400">
              Target Timezone: <b className="text-cyan-400">{userTimezone}</b>
            </span>

            <button
              onClick={handleGenerateReport}
              disabled={generating || !selectedInvId}
              className="flex items-center gap-2 px-6 py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-mono text-xs font-semibold shadow-lg shadow-cyan-950/50 transition-colors disabled:opacity-50"
            >
              <FileDown className={`w-4 h-4 ${generating ? 'animate-bounce' : ''}`} />
              {generating ? 'Compiling Report...' : 'Generate Forensic PDF'}
            </button>
          </div>
        </div>

        {/* Right Column: Data Availability & Readiness (1 col) */}
        <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-4">
          <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400 border-b border-gray-800 pb-3 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4" />
            Evidentiary Data Readiness
          </h3>

          {loadingPreview ? (
            <div className="py-8 text-center text-xs font-mono text-gray-500">
              Probing case telemetry...
            </div>
          ) : previewData ? (
            <div className="space-y-3 font-mono text-xs">
              <div className="flex items-center justify-between p-2.5 rounded-lg bg-navy-950 border border-gray-800">
                <span className="text-gray-400 flex items-center gap-1.5">
                  <HardDrive className="w-3.5 h-3.5 text-purple-400" />
                  Evidence Files:
                </span>
                <span className="text-gray-100 font-bold">{previewData.readiness?.evidence_count || 0}</span>
              </div>

              <div className="flex items-center justify-between p-2.5 rounded-lg bg-navy-950 border border-gray-800">
                <span className="text-gray-400 flex items-center gap-1.5">
                  <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
                  SHA-256 Verified:
                </span>
                <span className="text-emerald-400 font-bold">{previewData.readiness?.verified_evidence_count || 0}</span>
              </div>

              <div className="flex items-center justify-between p-2.5 rounded-lg bg-navy-950 border border-gray-800">
                <span className="text-gray-400 flex items-center gap-1.5">
                  <MessageSquare className="w-3.5 h-3.5 text-cyan-400" />
                  Decoded Messages:
                </span>
                <span className="text-gray-100 font-bold">{previewData.readiness?.extracted_messages_count || 0}</span>
              </div>

              <div className="flex items-center justify-between p-2.5 rounded-lg bg-navy-950 border border-gray-800">
                <span className="text-gray-400 flex items-center gap-1.5">
                  <FileCheck className="w-3.5 h-3.5 text-amber-400" />
                  Carved Candidates:
                </span>
                <span className="text-gray-100 font-bold">{previewData.readiness?.recovered_candidates_count || 0}</span>
              </div>

              <div className="flex items-center justify-between p-2.5 rounded-lg bg-navy-950 border border-gray-800">
                <span className="text-gray-400 flex items-center gap-1.5">
                  <Cpu className="w-3.5 h-3.5 text-pink-400" />
                  AI Classifications:
                </span>
                <span className="text-gray-100 font-bold">{previewData.readiness?.classifications_count || 0}</span>
              </div>

              <div className="flex items-center justify-between p-2.5 rounded-lg bg-navy-950 border border-gray-800">
                <span className="text-gray-400 flex items-center gap-1.5">
                  <Share2 className="w-3.5 h-3.5 text-indigo-400" />
                  Correlations:
                </span>
                <span className="text-gray-100 font-bold">{previewData.readiness?.correlations_count || 0}</span>
              </div>

              <div className="flex items-center justify-between p-2.5 rounded-lg bg-navy-950 border border-gray-800">
                <span className="text-gray-400 flex items-center gap-1.5">
                  <Clock className="w-3.5 h-3.5 text-blue-400" />
                  Timeline Events:
                </span>
                <span className="text-gray-100 font-bold">{previewData.readiness?.timeline_events_count || 0}</span>
              </div>

              <div className="pt-2">
                <div className="p-3 rounded-lg bg-navy-950 border border-cyan-800/50 text-[11px] text-cyan-300/90 leading-relaxed font-sans">
                  💡 <b>Admissibility Rule:</b> Modules without data display clear <i>"No records available"</i> notices. No synthetic data is fabricated.
                </div>
              </div>
            </div>
          ) : (
            <div className="py-8 text-center text-xs font-mono text-gray-500">
              Select an investigation to inspect readiness.
            </div>
          )}
        </div>
      </div>

      {/* Generated Report History & Verification Table */}
      <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-gray-800 pb-3">
          <div>
            <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400 flex items-center gap-2">
              <FileText className="w-4 h-4" />
              Generated Report Vault & SHA-256 Verifications
            </h3>
            <p className="text-xs text-gray-400 mt-0.5">
              Historical PDF reports stored in vault with cryptographic hashes and on-demand verification.
            </p>
          </div>

          <button
            onClick={() => loadPreviewAndHistory(selectedInvId)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-800 hover:bg-navy-700 text-gray-300 font-mono text-xs border border-gray-700 transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh Vault
          </button>
        </div>

        {loadingHistory ? (
          <div className="py-8 text-center text-xs font-mono text-gray-500">
            Scanning report vault...
          </div>
        ) : reportsHistory.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left font-mono text-xs">
              <thead className="bg-navy-950 text-gray-400 uppercase text-[10px] border-b border-gray-800">
                <tr>
                  <th className="py-2.5 px-3">Report Scope</th>
                  <th className="py-2.5 px-3">Generated Filename</th>
                  <th className="py-2.5 px-3">Size</th>
                  <th className="py-2.5 px-3">SHA-256 Digest</th>
                  <th className="py-2.5 px-3">Generated Timestamp</th>
                  <th className="py-2.5 px-3">Examiner</th>
                  <th className="py-2.5 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/60">
                {reportsHistory.map((rep) => {
                  const shaTrunc = rep.sha256 ? `${rep.sha256.slice(0, 12)}...${rep.sha256.slice(-8)}` : 'Uncalculated';
                  return (
                    <tr key={rep.id} className="hover:bg-navy-900/40 transition-colors">
                      <td className="py-2.5 px-3 font-semibold text-gray-200">
                        {(rep.report_type || 'complete').replace(/_/g, ' ').toUpperCase()}
                      </td>
                      <td className="py-2.5 px-3 text-gray-300 truncate max-w-[220px]" title={rep.filename}>
                        {rep.filename || 'Forensic_Report.pdf'}
                      </td>
                      <td className="py-2.5 px-3 text-gray-400">
                        {rep.file_size ? `${(rep.file_size / 1024).toFixed(1)} KB` : 'N/A'}
                      </td>
                      <td className="py-2.5 px-3 text-cyan-400 font-mono text-[11px]" title={rep.sha256}>
                        {shaTrunc}
                      </td>
                      <td className="py-2.5 px-3 text-gray-400 text-[11px]">
                        {rep.generated_at ? new Date(rep.generated_at).toLocaleString() : 'N/A'}
                      </td>
                      <td className="py-2.5 px-3 text-gray-300">{rep.generated_by || 'system'}</td>
                      <td className="py-2.5 px-3 text-right">
                        <div className="flex items-center justify-end gap-2">
                          <button
                            onClick={() => handleVerifyIntegrity(rep)}
                            disabled={verifyingReportId === rep.id}
                            className="px-2.5 py-1 rounded text-[11px] font-semibold border border-purple-800/80 text-purple-400 hover:bg-purple-950/40 transition-colors flex items-center gap-1"
                            title="Recalculate SHA-256 from disk and verify against database record"
                          >
                            <ShieldCheck className={`w-3 h-3 ${verifyingReportId === rep.id ? 'animate-spin' : ''}`} />
                            Verify
                          </button>

                          <button
                            onClick={() => handleDownload(rep)}
                            className="px-2.5 py-1 rounded text-[11px] font-semibold bg-cyan-600 hover:bg-cyan-500 text-white transition-colors flex items-center gap-1 shadow-md shadow-cyan-950/40"
                            title="Download PDF report"
                          >
                            <Download className="w-3 h-3" />
                            PDF
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-8 rounded-lg bg-navy-950 border border-gray-800 text-center space-y-2">
            <FileText className="w-8 h-8 text-gray-600 mx-auto" />
            <p className="text-xs font-mono text-gray-400">No forensic reports compiled for this case yet.</p>
            <p className="text-[11px] text-gray-500">Select a report scope above and click "Generate Forensic PDF".</p>
          </div>
        )}
      </div>

      {/* ========================================================================= */}
      {/* MODAL: REPORT CRYPTOGRAPHIC INTEGRITY VERIFICATION                        */}
      {/* ========================================================================= */}
      {showVerifyModal && verificationResult && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-2xl max-w-lg w-full space-y-4">
            <div className="flex items-center justify-between border-b border-gray-800 pb-3">
              <div className="flex items-center gap-2">
                {verificationResult.verified ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                ) : (
                  <AlertCircle className="w-5 h-5 text-red-400" />
                )}
                <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-gray-100">
                  Report Cryptographic Verification
                </h3>
              </div>
              <button
                onClick={() => setShowVerifyModal(false)}
                className="text-gray-400 hover:text-gray-200"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-3 font-mono text-xs">
              <div className="p-3 rounded-lg bg-navy-950 border border-gray-800 flex items-center justify-between">
                <span className="text-gray-400 uppercase text-[10px]">Integrity Outcome:</span>
                <Badge variant={verificationResult.verified ? 'success' : 'error'}>
                  {verificationResult.status || (verificationResult.verified ? 'VALID' : 'INVALID')}
                </Badge>
              </div>

              <div className="p-3 rounded-lg bg-navy-950 border border-gray-800 space-y-1">
                <span className="text-gray-500 uppercase text-[10px]">Target Report Filename:</span>
                <p className="text-gray-200 font-semibold">{verificationResult.filename || 'Forensic_Report.pdf'}</p>
              </div>

              <div className="p-3 rounded-lg bg-navy-950 border border-gray-800 space-y-1.5">
                <span className="text-gray-500 uppercase text-[10px]">Database Stored SHA-256 Digest:</span>
                <p className="text-cyan-400 text-[10px] break-all bg-navy-900 p-1.5 rounded border border-gray-800">
                  {verificationResult.stored_hash || 'None'}
                </p>

                <span className="text-gray-500 uppercase text-[10px]">Disk Recalculated SHA-256 Digest:</span>
                <p className="text-purple-400 text-[10px] break-all bg-navy-900 p-1.5 rounded border border-gray-800">
                  {verificationResult.recalculated_hash || 'None'}
                </p>
              </div>

              <div className={`p-3 rounded-lg border text-[11px] leading-relaxed font-sans ${
                verificationResult.verified
                  ? 'bg-emerald-950/20 border-emerald-800/60 text-emerald-300'
                  : 'bg-red-950/20 border-red-800/60 text-red-300'
              }`}>
                {verificationResult.message}
              </div>
            </div>

            <div className="pt-2 flex justify-end">
              <button
                onClick={() => setShowVerifyModal(false)}
                className="px-4 py-2 rounded-lg bg-navy-800 hover:bg-navy-700 text-gray-200 font-mono text-xs transition-colors"
              >
                Close Verification
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
