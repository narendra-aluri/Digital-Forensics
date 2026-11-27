import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { UploadCloud, File, X, CheckCircle, AlertCircle, ArrowRight } from 'lucide-react';
import toast from 'react-hot-toast';
import api from '../services/api';
import PageHeader from '../components/PageHeader';

export default function NewInvestigation() {
  const navigate = useNavigate();
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    evidence_source: 'Mobile Device Extracted Archive',
    app_type: 'WhatsApp',
    device_info: 'Android 14 / SM-S918B',
  });
  const [invId, setInvId] = useState('');
  const [files, setFiles] = useState([]);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [dragActive, setDragActive] = useState(false);

  useEffect(() => {
    // Generate standard readable investigation ID INV-YYYYMMDD-XXXX
    const dateStr = new Date().toISOString().slice(0, 10).replace(/-/g, '');
    const randomHex = Math.floor(1000 + Math.random() * 9000).toString(16).toUpperCase();
    setInvId(`INV-${dateStr}-${randomHex}`);
  }, []);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const added = Array.from(e.dataTransfer.files);
      setFiles((prev) => [...prev, ...added]);
    }
  };

  const handleFileSelect = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      const added = Array.from(e.target.files);
      setFiles((prev) => [...prev, ...added]);
    }
  };

  const removeFile = (index) => {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.name.trim()) {
      toast.error('Investigation name is required');
      return;
    }

    try {
      setSubmitting(true);
      setUploadProgress(10);

      // 1. Create Investigation
      const invPayload = {
        investigation_id: invId,
        name: formData.name,
        description: formData.description,
        evidence_source: formData.evidence_source,
        app_type: formData.app_type,
        device_info: formData.device_info,
      };

      const res = await api.investigations.create(invPayload);
      const createdId = res.data?.id || res.id || res.data?.investigation_id || invId;

      setUploadProgress(30);

      // 2. Upload any selected files
      if (files.length > 0) {
        for (let i = 0; i < files.length; i++) {
          const file = files[i];
          const uploadData = new FormData();
          uploadData.append('file', file);
          uploadData.append('investigation_id', createdId);
          uploadData.append('source_type', formData.app_type);

          await api.evidence.upload(uploadData, (pct) => {
            const stepFraction = 70 / files.length;
            setUploadProgress(Math.round(30 + i * stepFraction + (pct * stepFraction) / 100));
          });
        }
      }

      setUploadProgress(100);
      toast.success(`Investigation ${invId} initialized with ${files.length} evidence file(s)!`);
      navigate('/evidence');
    } catch (err) {
      console.error('Submission failed:', err);
      toast.error(err.response?.data?.message || 'Failed to initialize investigation.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <PageHeader
        title="Initialize New Investigation"
        subtitle="Establish chain of custody and ingest digital evidence targets into the forensic vault"
      />

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Case Details Card */}
        <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-4">
          <h2 className="text-base font-semibold font-mono uppercase tracking-wider text-cyan-400 border-b border-gray-800 pb-3 flex items-center justify-between">
            <span>Case Identification & Metadata</span>
            <span className="text-xs bg-navy-950 px-2.5 py-1 rounded border border-gray-700 text-gray-400">
              ID: {invId}
            </span>
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5">
                Investigation Name <span className="text-rose-500">*</span>
              </label>
              <input
                type="text"
                required
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                placeholder="e.g. Operation PhishGuard - Suspect Alpha"
                className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2 text-sm text-gray-100 focus:outline-none focus:border-cyan-500 font-sans"
              />
            </div>

            <div>
              <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5">
                Primary Target Application
              </label>
              <select
                value={formData.app_type}
                onChange={(e) => setFormData({ ...formData, app_type: e.target.value })}
                className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2 text-sm text-gray-100 focus:outline-none focus:border-cyan-500 font-mono"
              >
                <option value="WhatsApp">WhatsApp Messenger (Android / iOS)</option>
                <option value="Telegram">Telegram Desktop / Mobile</option>
                <option value="Signal">Signal Private Messenger</option>
                <option value="Discord">Discord Communications</option>
                <option value="Instagram">Instagram Direct Messages</option>
                <option value="Multi-App">Multi-Platform Aggregate</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5">
                Evidence Source Type
              </label>
              <input
                type="text"
                value={formData.evidence_source}
                onChange={(e) => setFormData({ ...formData, evidence_source: e.target.value })}
                placeholder="e.g. Physical Dump, SQLite DB, Logical Extraction"
                className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2 text-sm text-gray-100 focus:outline-none focus:border-cyan-500 font-sans"
              />
            </div>

            <div>
              <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5">
                Hardware / OS Spec
              </label>
              <input
                type="text"
                value={formData.device_info}
                onChange={(e) => setFormData({ ...formData, device_info: e.target.value })}
                placeholder="e.g. Samsung Galaxy S23, Android 14"
                className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2 text-sm text-gray-100 focus:outline-none focus:border-cyan-500 font-sans"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-mono uppercase text-gray-400 mb-1.5">
              Case Brief & Objectives
            </label>
            <textarea
              rows={3}
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              placeholder="Provide context regarding the forensic inquiry, suspect handles, target timestamps..."
              className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3.5 py-2 text-sm text-gray-100 focus:outline-none focus:border-cyan-500 font-sans"
            />
          </div>
        </div>

        {/* Evidence File Upload Dropzone */}
        <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl space-y-4">
          <h2 className="text-base font-semibold font-mono uppercase tracking-wider text-cyan-400 border-b border-gray-800 pb-3 flex items-center justify-between">
            <span>Evidence Image / Database Ingestion</span>
            <span className="text-xs text-gray-400 font-mono">
              Accepted: .db, .sqlite, .json, .zip, .raw, .dd, .jpg, .png, .pdf
            </span>
          </h2>

          <div
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
            className={`border-2 border-dashed rounded-xl p-8 text-center transition-all flex flex-col items-center justify-center cursor-pointer ${
              dragActive
                ? 'border-cyan-400 bg-cyan-950/20'
                : 'border-gray-700/80 hover:border-gray-600 bg-navy-900/30'
            }`}
            onClick={() => document.getElementById('file-input').click()}
          >
            <input
              id="file-input"
              type="file"
              multiple
              onChange={handleFileSelect}
              className="hidden"
            />
            <div className="p-3 rounded-full bg-navy-900 border border-gray-700 text-cyan-400 mb-3">
              <UploadCloud className="w-8 h-8" />
            </div>
            <p className="text-sm font-semibold text-gray-200">
              Drag & drop forensic images, SQLite databases, or archives
            </p>
            <p className="text-xs text-gray-400 mt-1">or click to browse filesystem</p>
          </div>

          {/* Staged Files List */}
          {files.length > 0 && (
            <div className="space-y-2 mt-4">
              <span className="text-xs font-mono uppercase text-gray-400 tracking-wider">
                Staged Evidence Files ({files.length}):
              </span>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {files.map((f, idx) => (
                  <div
                    key={idx}
                    className="flex items-center justify-between p-2.5 rounded-lg bg-navy-950 border border-gray-800 text-xs font-mono text-gray-300"
                  >
                    <div className="flex items-center gap-2 truncate">
                      <File className="w-4 h-4 text-cyan-400 flex-shrink-0" />
                      <span className="truncate">{f.name}</span>
                      <span className="text-[10px] text-gray-500 flex-shrink-0">
                        ({(f.size / 1024).toFixed(1)} KB)
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => removeFile(idx)}
                      className="text-gray-500 hover:text-rose-400 transition-colors ml-2"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Progress bar during submit */}
          {submitting && (
            <div className="space-y-1.5 pt-2">
              <div className="flex justify-between text-xs font-mono text-gray-400">
                <span>Ingesting Evidence & Computing Cryptographic Hashes...</span>
                <span className="text-cyan-400 font-bold">{uploadProgress}%</span>
              </div>
              <div className="h-2 w-full bg-navy-950 rounded-full overflow-hidden border border-gray-800">
                <div
                  className="h-full bg-gradient-to-r from-cyan-500 to-blue-500 transition-all duration-300 rounded-full"
                  style={{ width: `${uploadProgress}%` }}
                />
              </div>
            </div>
          )}
        </div>

        {/* Submit Actions */}
        <div className="flex items-center justify-end gap-4 pt-2">
          <button
            type="button"
            onClick={() => navigate('/')}
            className="px-5 py-2.5 rounded-lg border border-gray-700 bg-navy-800 hover:bg-navy-700 text-gray-300 font-mono text-sm transition-colors"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="flex items-center gap-2 px-6 py-2.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-white font-semibold font-mono text-sm shadow-lg shadow-cyan-950/60 transition-all disabled:opacity-50"
          >
            {submitting ? 'Creating Case Vault...' : 'Create & Ingest Case'}
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      </form>
    </div>
  );
}
