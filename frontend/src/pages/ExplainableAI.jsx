import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  Info,
  AlertCircle,
  BarChart3,
  CheckCircle,
  ExternalLink,
  ChevronRight,
  Shield,
  Lightbulb,
  FileText,
  User,
  ArrowRight,
  HardDrive,
  Hash,
  Cpu,
  Layers,
  AlertTriangle,
  Search,
  RefreshCw,
  X,
  TrendingUp,
  TrendingDown
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Cell,
  ReferenceLine
} from 'recharts';
import toast from 'react-hot-toast';
import { api } from '../services/api';
import PageHeader from '../components/PageHeader';
import Badge from '../components/Badge';
import ConfidenceBar from '../components/ConfidenceBar';
import LoadingSpinner from '../components/LoadingSpinner';
import EmptyState from '../components/EmptyState';

const CATEGORY_COLORS = {
  'Normal / Benign communication': '#10b981', // emerald
  'Suspicious communication': '#f59e0b', // amber
  'Potential data leakage indicators': '#ef4444', // rose
  'Policy violation indicators': '#ec4899', // pink
  'Unknown / Requires analyst review': '#8b5cf6', // purple
};

export default function ExplainableAI() {
  const [investigations, setInvestigations] = useState([]);
  const [selectedInv, setSelectedInv] = useState('');
  const [artifacts, setArtifacts] = useState([]);
  const [selectedItem, setSelectedItem] = useState(null);
  const [explanation, setExplanation] = useState(null);
  const [loading, setLoading] = useState(false);
  const [explaining, setExplaining] = useState(false);

  // Filters
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    loadInvestigations();
  }, []);

  const loadInvestigations = async () => {
    try {
      const res = await api.investigations.getAll();
      const list = res.data?.investigations || res.investigations || (Array.isArray(res.data) ? res.data : Array.isArray(res) ? res : []);
      setInvestigations(list);
      if (list.length > 0 && !selectedInv) {
        setSelectedInv(list[0].id);
      }
    } catch (err) {
      console.error('Failed to load investigations:', err);
    }
  };

  useEffect(() => {
    if (selectedInv) {
      loadArtifacts(selectedInv);
    }
  }, [selectedInv]);

  const loadArtifacts = async (invId) => {
    try {
      setLoading(true);
      // Try explainability list endpoint first, fallback to classification.getResults
      let list = [];
      try {
        const expRes = await api.explainability.getAll({ investigation_id: invId });
        list = expRes.data?.items || expRes.items || [];
      } catch {
        list = [];
      }

      if (list.length === 0) {
        const res = await api.classification.getResults(invId);
        list = res.data?.classifications || res.classifications || (Array.isArray(res.data) ? res.data : []);
      }

      setArtifacts(list);
      if (list.length > 0) {
        handleSelectItem(list[0]);
      } else {
        setSelectedItem(null);
        setExplanation(null);
      }
    } catch (err) {
      console.error('Failed to load explainable artifacts:', err);
      toast.error('Failed to query classification artifacts.');
    } finally {
      setLoading(false);
    }
  };

  const handleSelectItem = async (item) => {
    setSelectedItem(item);
    try {
      setExplaining(true);
      const targetId = item.message_id || item.custom_message_id || item.id;
      const res = await api.explainability.getOne(targetId);
      const payload = res.data?.data || res.data || res;
      setExplanation(payload);
    } catch (err) {
      console.error('Failed to load deep explanation:', err);
      setExplanation(null);
    } finally {
      setExplaining(false);
    }
  };

  // Filter classified artifacts list
  const filteredArtifacts = artifacts.filter((item) => {
    if (categoryFilter !== 'ALL' && item.predicted_category !== categoryFilter) return false;
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const text = (item.message_text || item.content || '').toLowerCase();
      const sender = (item.sender || '').toLowerCase();
      const receiver = (item.receiver || '').toLowerCase();
      const cId = (item.custom_message_id || item.message_id || '').toLowerCase();
      return text.includes(q) || sender.includes(q) || receiver.includes(q) || cId.includes(q);
    }
    return true;
  });

  // Chart data: combine top positive and negative features for visual attribution
  const positiveFeatures = explanation?.positive_features || [];
  const negativeFeatures = explanation?.negative_features || [];
  const combinedFeatures = [
    ...positiveFeatures.slice(0, 5),
    ...negativeFeatures.slice(0, 3),
  ].sort((a, b) => b.weight - a.weight);

  const alternativeCategories = explanation?.alternative_categories || [];
  const modelTransparency = explanation?.model_transparency || {};
  const sourceEvidence = explanation?.source_evidence || {};
  const isFallback = explanation?.is_fallback || selectedItem?.is_fallback || false;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Explainable AI (XAI) & Feature Attribution"
        subtitle="Auditable machine learning interpretability for corporate insider threat investigation. Verifies linear TF-IDF token contributions, model weights, and alternative category probabilities."
        actionButton={
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={selectedInv}
              onChange={(e) => setSelectedInv(e.target.value)}
              className="bg-navy-950 border border-gray-800 text-gray-200 text-sm rounded-lg px-3 py-1.5 font-mono focus:border-cyan-500 focus:outline-none"
            >
              <option value="">Select Case...</option>
              {investigations.map((inv) => (
                <option key={inv.id} value={inv.id}>
                  {inv.case_number || inv.id?.slice(0, 8)} — {inv.name}
                </option>
              ))}
            </select>

            <button
              onClick={() => selectedInv && loadArtifacts(selectedInv)}
              disabled={!selectedInv || loading}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-700 bg-navy-800 hover:bg-navy-700 text-xs font-mono text-gray-300 disabled:opacity-50 transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Sync
            </button>
          </div>
        }
      />

      {/* Forensic Examiner Legal & Scientific Guidance Banner */}
      <div className="p-4 rounded-xl border border-amber-500/30 bg-amber-950/20 text-amber-300 text-xs font-mono flex items-start gap-3 shadow-md">
        <AlertCircle className="w-5 h-5 text-amber-400 flex-shrink-0 mt-0.5" />
        <div>
          <p className="font-bold uppercase tracking-wider text-amber-200">Forensic Examiner Notice & Interpretability Standards</p>
          <p className="text-amber-300/80 mt-1 font-sans leading-relaxed text-xs">
            These automated explanations reflect exact linear mathematical attributions ($\text{Attribution} = \text{TF-IDF} \times \text{Weight}$) calculated over NLP lexical features. Under legal and evidentiary guidelines (e.g. Daubert / Frye), model attributions serve as triage indicators and correlation leads—they do <strong>not</strong> establish illicit intent or personal guilt. Examiners must cross-corroborate findings with primary bitstream evidence.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: Classified Artifacts Feed (4 cols) */}
        <div className="lg:col-span-4 rounded-xl border border-gray-800 bg-[#0d1526] p-4 shadow-xl flex flex-col h-[780px]">
          <div className="border-b border-gray-800 pb-3 mb-3 space-y-2.5">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold font-mono uppercase tracking-wider text-gray-300 flex items-center gap-1.5">
                <FileText className="w-4 h-4 text-cyan-400" />
                Classified Messages ({filteredArtifacts.length})
              </h3>
              <span className="text-[10px] font-mono text-gray-500">TF-IDF Evaluated</span>
            </div>

            {/* Category Filter */}
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="w-full bg-navy-950 border border-gray-800 text-gray-300 text-xs rounded-lg px-2.5 py-1.5 font-mono focus:border-cyan-500 focus:outline-none"
            >
              <option value="ALL">All Categories</option>
              <option value="Normal / Benign communication">Normal / Benign</option>
              <option value="Suspicious communication">Suspicious</option>
              <option value="Potential data leakage indicators">Data Leakage</option>
              <option value="Policy violation indicators">Policy Violation</option>
              <option value="Unknown / Requires analyst review">Requires Review</option>
            </select>

            {/* Search Filter */}
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-gray-500 absolute left-2.5 top-2.5" />
              <input
                type="text"
                placeholder="Search text, sender, ID..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full bg-navy-950 border border-gray-800 rounded-lg pl-8 pr-7 py-1.5 text-xs text-gray-200 placeholder-gray-600 focus:border-cyan-500 focus:outline-none font-mono"
              />
              {searchQuery && (
                <button
                  onClick={() => setSearchQuery('')}
                  className="absolute right-2 top-2 text-gray-400 hover:text-gray-200"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Artifacts Scrollable List */}
          <div className="flex-1 overflow-y-auto space-y-2 pr-1 font-mono">
            {loading ? (
              <LoadingSpinner message="Querying classified message registry..." />
            ) : filteredArtifacts.length === 0 ? (
              <EmptyState
                icon={FileText}
                title="No classified messages"
                description={
                  selectedInv
                    ? 'No messages match the current filters. Run AI Classification on this case first.'
                    : 'Select an investigation above.'
                }
                className="p-4 border-0 bg-transparent"
              />
            ) : (
              filteredArtifacts.map((item) => {
                const itemId = item.message_id || item.custom_message_id || item.id;
                const isSelected = (selectedItem?.message_id || selectedItem?.id) === (item.message_id || item.id);
                const customId = item.custom_message_id || (item.message_id?.length === 36 ? item.message_id.slice(0, 8) : item.message_id) || 'MSG';
                const confPercent = item.confidence ? Math.round(item.confidence * 100) : null;
                const catColor = CATEGORY_COLORS[item.predicted_category] || '#00d4ff';

                return (
                  <div
                    key={itemId}
                    onClick={() => handleSelectItem(item)}
                    className={`p-3 rounded-xl border cursor-pointer transition-all ${
                      isSelected
                        ? 'border-cyan-500 bg-cyan-950/40 shadow-lg shadow-cyan-950/40'
                        : 'border-gray-800 hover:border-gray-700 bg-navy-950/60'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-bold text-xs text-cyan-300 flex items-center gap-1.5">
                        <Hash className="w-3 h-3 text-cyan-500" />
                        {customId}
                      </span>
                      <div className="flex items-center gap-1.5">
                        {item.is_fallback ? (
                          <span className="text-[9px] px-1.5 py-0.2 rounded bg-amber-900/60 text-amber-300 border border-amber-700 font-bold">
                            FALLBACK
                          </span>
                        ) : (
                          <span className="text-[9px] px-1.5 py-0.2 rounded bg-cyan-900/40 text-cyan-300 border border-cyan-800">
                            ML v2.0
                          </span>
                        )}
                        <ChevronRight
                          className={`w-3.5 h-3.5 text-gray-500 transition-transform ${
                            isSelected ? 'transform translate-x-1 text-cyan-400' : ''
                          }`}
                        />
                      </div>
                    </div>

                    <div className="text-[11px] text-gray-400 flex items-center gap-1 truncate mb-1.5">
                      <span>{item.sender || 'unknown'}</span>
                      <ArrowRight className="w-2.5 h-2.5 text-gray-600 flex-shrink-0" />
                      <span>{item.receiver || 'unknown'}</span>
                    </div>

                    <p className="text-[11px] text-gray-300 font-sans line-clamp-2 leading-relaxed mb-2">
                      {item.message_text || item.content || 'Encrypted or binary payload'}
                    </p>

                    <div className="flex items-center justify-between pt-1 border-t border-gray-800/60 text-[10px]">
                      <span style={{ color: catColor }} className="font-semibold truncate max-w-[160px]">
                        {item.predicted_category}
                      </span>
                      <span className="text-gray-400 font-bold">
                        {confPercent !== null ? `${confPercent}% conf` : '—'}
                      </span>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Right Column: Deep Explainability & Mathematical Attribution Panel (8 cols) */}
        <div className="lg:col-span-8 rounded-xl border border-gray-800 bg-[#0d1526] p-6 shadow-xl flex flex-col justify-between overflow-y-auto max-h-[780px]">
          {explaining ? (
            <LoadingSpinner message="Evaluating TF-IDF weights and coefficient attributions..." className="my-auto py-24" />
          ) : selectedItem && explanation ? (
            <div className="space-y-6">
              {/* Header Overview Card */}
              <div className="p-4 rounded-xl border border-gray-800 bg-navy-950/80 shadow-md">
                <div className="flex flex-wrap items-center justify-between gap-4 border-b border-gray-800/80 pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono uppercase tracking-widest text-cyan-400 flex items-center gap-1 font-bold">
                        <Sparkles className="w-3.5 h-3.5 text-cyan-400" /> Message Attribution Dossier:
                      </span>
                      <span className="font-mono text-sm font-bold text-white bg-navy-900 border border-gray-700 px-2.5 py-0.5 rounded">
                        {explanation.custom_message_id || selectedItem.custom_message_id || 'MSG'}
                      </span>
                      {isFallback ? (
                        <span className="text-[10px] px-2 py-0.5 rounded font-mono font-bold bg-amber-950 border border-amber-600 text-amber-300 flex items-center gap-1">
                          <AlertTriangle className="w-3 h-3 text-amber-400" /> FALLBACK RULE CLASSIFIER
                        </span>
                      ) : (
                        <span className="text-[10px] px-2 py-0.5 rounded font-mono font-bold bg-emerald-950 border border-emerald-600 text-emerald-300 flex items-center gap-1">
                          <CheckCircle className="w-3 h-3 text-emerald-400" /> TRAINED LOGISTIC REGRESSION ML
                        </span>
                      )}
                    </div>
                    <div className="text-xs font-mono text-gray-400 mt-1.5 flex flex-wrap items-center gap-3">
                      <span>Sender: <strong className="text-gray-200">{explanation.sender || 'unknown'}</strong></span>
                      <span>Recipient: <strong className="text-gray-200">{explanation.receiver || 'unknown'}</strong></span>
                      {explanation.timestamp && (
                        <span>Timestamp: <strong className="text-gray-300">{new Date(explanation.timestamp).toUTCString()}</strong></span>
                      )}
                    </div>
                  </div>

                  <div className="text-right">
                    <Badge variant={explanation.predicted_category || selectedItem.predicted_category} size="md">
                      {explanation.predicted_category || selectedItem.predicted_category}
                    </Badge>
                    <div className="w-36 mt-2">
                      <ConfidenceBar value={explanation.confidence || selectedItem.confidence} />
                    </div>
                    <span className="text-[10px] font-mono text-gray-500">
                      Confidence: {Math.round((explanation.confidence || selectedItem.confidence || 0) * 100)}%
                    </span>
                  </div>
                </div>

                {/* Original Message Text Box */}
                <div className="mt-3.5">
                  <span className="text-[11px] font-mono text-gray-400 uppercase tracking-wider">
                    Original Primary Evidence Content:
                  </span>
                  <div className="mt-1 p-3 rounded-lg bg-[#070c18] border border-gray-800 text-sm font-sans text-gray-100 leading-relaxed select-all">
                    "{explanation.message_text || selectedItem.message_text || 'No message content available'}"
                  </div>
                </div>

                {/* Source Evidence Provenance Bar */}
                {sourceEvidence && (
                  <div className="mt-3 pt-2.5 border-t border-gray-800/60 flex flex-wrap items-center justify-between gap-2 text-xs font-mono text-gray-400">
                    <div className="flex items-center gap-2">
                      <HardDrive className="w-3.5 h-3.5 text-purple-400" />
                      <span>Source Evidence: <strong className="text-gray-200">{sourceEvidence.filename || 'Evidence File'}</strong></span>
                    </div>
                    {sourceEvidence.sha256 && (
                      <span className="text-[11px] text-gray-500 truncate max-w-xs" title={sourceEvidence.sha256}>
                        SHA-256: <strong className="text-cyan-400">{sourceEvidence.sha256.slice(0, 16)}...</strong>
                      </span>
                    )}
                  </div>
                )}
              </div>

              {/* Natural Language Decision Summary */}
              <div className="p-4 rounded-xl border border-cyan-800/40 bg-navy-950/70 shadow-inner">
                <h4 className="text-xs font-mono uppercase tracking-wider text-cyan-400 flex items-center gap-1.5 mb-2 font-bold">
                  <Lightbulb className="w-4 h-4 text-cyan-400" />
                  Forensic Decision Rationale & Explanation
                </h4>
                <p className="text-sm text-gray-200 font-sans leading-relaxed">
                  {explanation.text_explanation ||
                    explanation.decision_summary ||
                    'Model rationale determined based on contributing lexical n-grams and vocabulary distributions.'}
                </p>
                <div className="mt-2.5 text-[11px] font-mono text-gray-400 flex items-center gap-2">
                  <span className="text-cyan-500 font-bold">Mathematical Formulation:</span>
                  <code className="bg-navy-900 border border-gray-800 px-2 py-0.5 rounded text-cyan-300">
                    Attribution(token i, class c) = TF-IDF(i) × Coefficient(c, i)
                  </code>
                </div>
              </div>

              {/* Feature Attribution Horizontal Bar Chart */}
              <div className="p-4 rounded-xl border border-gray-800 bg-navy-950/60 shadow-md">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="text-xs font-mono uppercase tracking-wider text-gray-200 flex items-center gap-2 font-bold">
                    <BarChart3 className="w-4 h-4 text-purple-400" />
                    Local Feature Attribution Weights (Positive vs Negative Influence)
                  </h4>
                  <span className="text-[11px] font-mono text-gray-500">
                    Calculated TF-IDF Linear Contribution
                  </span>
                </div>

                <div className="h-64 bg-[#070c18] p-3 rounded-lg border border-gray-800/80">
                  {combinedFeatures.length === 0 ? (
                    <EmptyState
                      icon={BarChart3}
                      title="No Feature Weights"
                      description="No active TF-IDF keywords detected for this message."
                      className="p-4 border-0 bg-transparent h-full"
                    />
                  ) : (
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        layout="vertical"
                        data={combinedFeatures}
                        margin={{ top: 10, right: 30, left: 90, bottom: 0 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e2a3a" horizontal={false} />
                        <XAxis type="number" stroke="#6b7280" fontSize={11} domain={['auto', 'auto']} />
                        <YAxis
                          type="category"
                          dataKey="token"
                          stroke="#9ca3af"
                          fontSize={11}
                          tickLine={false}
                        />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: '#0a0f1e',
                            borderColor: '#1e2a3a',
                            borderRadius: '8px',
                            fontFamily: 'monospace',
                            fontSize: '12px',
                          }}
                          formatter={(value, name, props) => [
                            `Weight: ${value} (TF-IDF: ${props.payload.tfidf ?? '—'}, Coef: ${props.payload.coefficient ?? '—'})`,
                            'Contribution'
                          ]}
                        />
                        <ReferenceLine x={0} stroke="#4b5563" />
                        <Bar dataKey="weight" radius={[0, 4, 4, 0]}>
                          {combinedFeatures.map((entry, i) => (
                            <Cell
                              key={i}
                              fill={entry.weight >= 0 ? '#00d4ff' : '#f43f5e'}
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  )}
                </div>
              </div>

              {/* Detailed Breakdown Tables: Positive & Negative Contributing Features */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Positive Features Table */}
                <div className="p-4 rounded-xl border border-emerald-900/40 bg-emerald-950/10 shadow-md">
                  <div className="flex items-center justify-between pb-2 mb-2 border-b border-emerald-900/40">
                    <span className="text-xs font-mono font-bold text-emerald-400 flex items-center gap-1.5 uppercase">
                      <TrendingUp className="w-3.5 h-3.5" /> Positive Contributing Tokens
                    </span>
                    <span className="text-[10px] font-mono text-emerald-500">Supports Predicted Class</span>
                  </div>

                  {positiveFeatures.length === 0 ? (
                    <div className="text-xs font-mono text-gray-500 py-4 text-center">
                      No positive token attributions.
                    </div>
                  ) : (
                    <div className="space-y-2 font-mono text-xs">
                      {positiveFeatures.map((f, idx) => (
                        <div key={idx} className="flex items-center justify-between p-2 rounded bg-navy-950 border border-emerald-900/40">
                          <span className="font-bold text-emerald-300">"{f.token || f.feature}"</span>
                          <div className="flex items-center gap-3 text-right">
                            {f.tfidf !== null && f.tfidf !== undefined && (
                              <span className="text-[10px] text-gray-500">
                                tfidf: {f.tfidf} | coef: {f.coefficient}
                              </span>
                            )}
                            <span className="text-emerald-400 font-bold bg-emerald-950 px-1.5 py-0.5 rounded border border-emerald-800">
                              +{f.weight}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Negative Features Table */}
                <div className="p-4 rounded-xl border border-rose-900/40 bg-rose-950/10 shadow-md">
                  <div className="flex items-center justify-between pb-2 mb-2 border-b border-rose-900/40">
                    <span className="text-xs font-mono font-bold text-rose-400 flex items-center gap-1.5 uppercase">
                      <TrendingDown className="w-3.5 h-3.5" /> Negative Contributing Tokens
                    </span>
                    <span className="text-[10px] font-mono text-rose-500">Penalizes Predicted Class</span>
                  </div>

                  {negativeFeatures.length === 0 ? (
                    <div className="text-xs font-mono text-gray-500 py-4 text-center">
                      No negative features (no tokens penalized this class).
                    </div>
                  ) : (
                    <div className="space-y-2 font-mono text-xs">
                      {negativeFeatures.map((f, idx) => (
                        <div key={idx} className="flex items-center justify-between p-2 rounded bg-navy-950 border border-rose-900/40">
                          <span className="font-bold text-rose-300">"{f.token || f.feature}"</span>
                          <div className="flex items-center gap-3 text-right">
                            {f.tfidf !== null && f.tfidf !== undefined && (
                              <span className="text-[10px] text-gray-500">
                                tfidf: {f.tfidf} | coef: {f.coefficient}
                              </span>
                            )}
                            <span className="text-rose-400 font-bold bg-rose-950 px-1.5 py-0.5 rounded border border-rose-800">
                              {f.weight}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Alternative Categories Influence */}
              {alternativeCategories.length > 0 && (
                <div className="p-4 rounded-xl border border-gray-800 bg-navy-950/60 shadow-md">
                  <h4 className="text-xs font-mono uppercase tracking-wider text-gray-300 flex items-center gap-2 mb-3 font-bold">
                    <Layers className="w-4 h-4 text-indigo-400" />
                    Alternative Category Competitors & Influencing Tokens
                  </h4>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 font-mono text-xs">
                    {alternativeCategories.map((alt, idx) => {
                      const probPercent = Math.round((alt.probability || 0) * 100);
                      return (
                        <div key={idx} className="p-3 rounded-lg bg-[#070c18] border border-gray-800 space-y-2">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-gray-200 text-xs truncate max-w-[200px]">
                              {alt.category}
                            </span>
                            <span className="text-indigo-400 font-bold">{probPercent}%</span>
                          </div>

                          <div className="w-full bg-navy-950 rounded-full h-1.5 border border-gray-800 overflow-hidden">
                            <div
                              className="bg-indigo-500 h-1.5 rounded-full transition-all duration-500"
                              style={{ width: `${Math.min(100, probPercent)}%` }}
                            />
                          </div>

                          {alt.top_contributing_features && alt.top_contributing_features.length > 0 && (
                            <div className="text-[10px] text-gray-400 pt-1">
                              <span>Tokens supporting this alternative: </span>
                              <span className="text-cyan-300">
                                {alt.top_contributing_features.map((f) => `"${f.token}" (+${f.weight})`).join(', ')}
                              </span>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Model Transparency & Technical Integrity Card */}
              <div className="p-4 rounded-xl border border-gray-800 bg-[#070c18] shadow-md font-mono text-xs space-y-3">
                <div className="flex items-center justify-between border-b border-gray-800 pb-2">
                  <span className="font-bold text-gray-200 flex items-center gap-1.5">
                    <Cpu className="w-4 h-4 text-cyan-400" /> Model Transparency Architecture
                  </span>
                  <span className="text-[10px] text-gray-500">ForensicAI v2.0 Engine</span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-[11px]">
                  <div className="p-2 rounded bg-navy-950 border border-gray-800">
                    <span className="text-gray-500">Algorithm:</span>
                    <div className="text-gray-200 font-bold mt-0.5 truncate">
                      {modelTransparency.algorithm || 'TF-IDF + Logistic Regression'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-navy-950 border border-gray-800">
                    <span className="text-gray-500">Feature Extractor:</span>
                    <div className="text-gray-200 font-bold mt-0.5 truncate">
                      {modelTransparency.feature_extraction || 'TF-IDF (1,000 features)'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-navy-950 border border-gray-800">
                    <span className="text-gray-500">N-gram Range:</span>
                    <div className="text-gray-200 font-bold mt-0.5">
                      (1, 2) [Unigram + Bigram]
                    </div>
                  </div>
                  <div className="p-2 rounded bg-navy-950 border border-gray-800">
                    <span className="text-gray-500">Classifier State:</span>
                    <div className={`font-bold mt-0.5 ${isFallback ? 'text-amber-400' : 'text-emerald-400'}`}>
                      {isFallback ? 'Rule Heuristic' : 'Trained ML Model'}
                    </div>
                  </div>
                </div>

                <div className="text-[11px] text-gray-400 pt-1 border-t border-gray-800/60 leading-relaxed font-sans">
                  <strong>Known Model Limitations:</strong> {explanation.limitations || 'Lexical models do not account for zero-day obfuscation, steganographic payloads, or ciphertexts without manual analyst inspection.'}
                </div>
              </div>
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center h-full text-center py-28 text-gray-500">
              <Sparkles className="w-12 h-12 text-cyan-500/40 mb-3 animate-pulse" />
              <h3 className="font-mono text-base font-bold text-gray-300">Select a Classified Communication</h3>
              <p className="font-mono text-xs text-gray-500 mt-1 max-w-sm">
                Choose any record from the left feed to inspect its mathematical TF-IDF token attribution, positive/negative feature contributions, and model transparency metrics.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
