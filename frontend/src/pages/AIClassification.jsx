import React, { useState, useEffect, useMemo } from 'react';
import {
  Cpu,
  Play,
  RefreshCw,
  BarChart2,
  CheckCircle,
  Target,
  Zap,
  ChevronDown,
  ChevronUp,
  ShieldAlert,
  ShieldCheck,
  User,
  Hash,
  Info,
  Sparkles,
} from 'lucide-react';
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from 'recharts';
import toast from 'react-hot-toast';
import api from '../services/api';
import PageHeader from '../components/PageHeader';
import DataTable from '../components/DataTable';
import Badge from '../components/Badge';
import ConfidenceBar from '../components/ConfidenceBar';
import EmptyState from '../components/EmptyState';

const CATEGORY_COLORS = {
  'Normal / Benign communication': '#10b981',
  'Suspicious communication': '#f59e0b',
  'Potential data leakage indicators': '#ef4444',
  'Policy violation indicators': '#a855f7',
  'Unknown / Requires analyst review': '#64748b',
};

const DEFAULT_COLORS = ['#10b981', '#f59e0b', '#ef4444', '#a855f7', '#00d4ff', '#3b82f6', '#ec4899', '#64748b'];

export default function AIClassification() {
  const [investigations, setInvestigations] = useState([]);
  const [selectedInv, setSelectedInv] = useState('');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [classifying, setClassifying] = useState(false);
  const [expandedRow, setExpandedRow] = useState(null);
  const [categoryFilter, setCategoryFilter] = useState('ALL');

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
      loadClassificationResults(selectedInv);
    }
  }, [selectedInv]);

  const loadClassificationResults = async (invId) => {
    if (!invId) return;
    try {
      setLoading(true);
      const res = await api.classification.getResults(invId);
      const list = res.data?.classifications || res.classifications || (Array.isArray(res) ? res : []);
      setResults(list);
    } catch (err) {
      console.error('Failed to load classification results:', err);
      setResults([]);
    } finally {
      setLoading(false);
    }
  };

  const handleRunClassification = async () => {
    if (!selectedInv) {
      toast.error('Select an active case investigation to classify');
      return;
    }
    try {
      setClassifying(true);
      const res = await api.classification.start(selectedInv);
      const count = res.data?.messages_classified ?? res.messages_classified ?? 0;
      const newCount = res.data?.new_classifications ?? count;

      if (count > 0) {
        toast.success(res.message || `Inference complete: ${count} message(s) classified!`);
      } else {
        toast(
          res.message || 'Classification completed. No messages were found in this investigation.',
          { icon: 'ℹ️' }
        );
      }
      await loadClassificationResults(selectedInv);
    } catch (err) {
      console.error('Classification failed:', err);
      const errMsg =
        err.response?.data?.message ||
        err.response?.data?.error ||
        err.message ||
        'Classification failed. Ensure messages are extracted first.';
      toast.error(`Classification failed: ${errMsg}`);
    } finally {
      setClassifying(false);
    }
  };

  // Aggregation for category chart and metrics
  const categoryCounts = useMemo(() => {
    return results.reduce((acc, curr) => {
      const cat = curr.predicted_category || curr.label || 'Unknown / Requires analyst review';
      acc[cat] = (acc[cat] || 0) + 1;
      return acc;
    }, {});
  }, [results]);

  const pieData = useMemo(() => {
    return Object.entries(categoryCounts).map(([name, value]) => ({
      name,
      value,
    }));
  }, [categoryCounts]);

  const avgConfidence = useMemo(() => {
    if (results.length === 0) return null;
    const sum = results.reduce((acc, r) => acc + (r.confidence ?? r.confidence_score ?? 0), 0);
    return sum / results.length;
  }, [results]);

  const threatCount = useMemo(() => {
    return results.filter((r) => {
      const cat = (r.predicted_category || r.label || '').toLowerCase();
      return (
        cat.includes('suspicious') ||
        cat.includes('leakage') ||
        cat.includes('policy') ||
        cat.includes('threat')
      );
    }).length;
  }, [results]);

  const benignCount = useMemo(() => {
    return results.filter((r) => {
      const cat = (r.predicted_category || r.label || '').toLowerCase();
      return cat.includes('benign') || cat.includes('normal');
    }).length;
  }, [results]);

  const availableCategories = useMemo(() => {
    const set = new Set();
    results.forEach((r) => {
      const cat = r.predicted_category || r.label;
      if (cat) set.add(cat);
    });
    return ['ALL', ...Array.from(set)];
  }, [results]);

  const filteredResults = useMemo(() => {
    if (categoryFilter === 'ALL') return results;
    return results.filter((r) => {
      const cat = (r.predicted_category || r.label || '').toLowerCase();
      return cat === categoryFilter.toLowerCase();
    });
  }, [results, categoryFilter]);

  const toggleRow = (id) => {
    setExpandedRow(expandedRow === id ? null : id);
  };

  const getCategoryBadgeClass = (category) => {
    const cat = (category || '').toLowerCase();
    if (cat.includes('benign') || cat.includes('normal')) {
      return 'bg-emerald-950/60 text-emerald-400 border-emerald-800/60';
    }
    if (cat.includes('leakage')) {
      return 'bg-rose-950/60 text-rose-400 border-rose-800/60 font-semibold';
    }
    if (cat.includes('policy')) {
      return 'bg-purple-950/60 text-purple-400 border-purple-800/60 font-semibold';
    }
    if (cat.includes('suspicious')) {
      return 'bg-amber-950/60 text-amber-400 border-amber-800/60 font-semibold';
    }
    return 'bg-slate-900 text-slate-300 border-slate-700';
  };

  const columns = [
    {
      header: 'Msg ID',
      accessor: 'custom_message_id',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-xs font-semibold text-cyan-400">
          {row.custom_message_id || row.message_id?.substring(0, 8) || '—'}
        </span>
      ),
    },
    {
      header: 'Predicted Category',
      accessor: 'predicted_category',
      sortable: true,
      render: (row) => {
        const cat = row.predicted_category || row.label || 'Unknown';
        return (
          <span className={`font-mono text-[11px] px-2.5 py-1 rounded-full border ${getCategoryBadgeClass(cat)}`}>
            {cat}
          </span>
        );
      },
    },
    {
      header: 'Model Confidence',
      accessor: 'confidence',
      sortable: true,
      render: (row) => {
        const conf = row.confidence ?? row.confidence_score;
        return (
          <div className="w-28">
            {conf !== null && conf !== undefined ? (
              <ConfidenceBar value={conf} size="sm" />
            ) : (
              <span className="font-mono text-xs text-gray-500">N/A</span>
            )}
          </div>
        );
      },
    },
    {
      header: 'Sender / Recipient',
      accessor: 'sender',
      sortable: true,
      render: (row) => (
        <div className="font-mono text-xs">
          <span className="text-cyan-300 font-medium">{row.sender || 'unknown'}</span>
          <span className="text-gray-500 mx-1">→</span>
          <span className="text-gray-400">{row.receiver || 'unknown'}</span>
        </div>
      ),
    },
    {
      header: 'Message Content Preview',
      accessor: 'content',
      render: (row) => (
        <div className="flex items-center justify-between gap-2 max-w-sm">
          <span className="text-xs text-gray-300 truncate font-sans">
            {row.content || row.message_text || '[Empty Content]'}
          </span>
          <button
            onClick={(e) => {
              e.stopPropagation();
              toggleRow(row.id);
            }}
            className="text-gray-500 hover:text-cyan-400 p-1 flex-shrink-0"
            title="Inspect explainability breakdown"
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
          className="font-mono text-[11px] text-gray-400 truncate max-w-[130px] block"
          title={row.source_evidence || row.source_evidence_filename || row.evidence_id}
        >
          {row.source_evidence || row.source_evidence_filename || row.evidence_id || '—'}
        </span>
      ),
    },
    {
      header: 'Timestamp',
      accessor: 'timestamp',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-xs text-gray-500">
          {row.timestamp ? new Date(row.timestamp).toLocaleString() : '—'}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Evidence Classification & Model Analytics"
        subtitle="Supervised NLP multi-class inference identifying threat indicators, data leakage, and policy violations with Explainable AI (XAI)"
        actionButton={
          <div className="flex items-center gap-3">
            <select
              value={selectedInv}
              onChange={(e) => setSelectedInv(e.target.value)}
              className="bg-navy-950 border border-gray-800 text-gray-200 text-sm rounded-lg px-3 py-1.5 font-mono focus:border-cyan-500"
            >
              <option value="">Select Case...</option>
              {investigations.map((inv) => (
                <option key={inv.id} value={inv.id}>
                  {inv.investigation_id || inv.case_number || inv.id.substring(0, 8)} - {inv.name}
                </option>
              ))}
            </select>

            <button
              onClick={() => loadClassificationResults(selectedInv)}
              disabled={loading}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-700 bg-navy-800 hover:bg-navy-700 text-xs font-mono text-gray-300 disabled:opacity-50"
              title="Refresh results"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>

            <button
              onClick={handleRunClassification}
              disabled={classifying || !selectedInv}
              className="flex items-center gap-2 px-4 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold font-mono text-xs transition-colors shadow-lg shadow-cyan-950/40 disabled:opacity-50"
            >
              <Play className={`w-3.5 h-3.5 ${classifying ? 'animate-spin' : ''}`} />
              {classifying ? 'Inference Running...' : 'Classify All Messages'}
            </button>
          </div>
        }
      />

      {/* Model Performance Metric Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          {
            label: 'Total Classified',
            val: `${results.length}`,
            icon: Target,
            color: 'text-cyan-400',
            sub: 'Extracted messages inferred in SQLite',
          },
          {
            label: 'Mean Confidence',
            val: avgConfidence !== null ? `${(avgConfidence * 100).toFixed(1)}%` : '—',
            icon: CheckCircle,
            color: 'text-emerald-400',
            sub: 'Linear TF-IDF probability mean',
          },
          {
            label: 'Potential Threat Indicators',
            val: `${threatCount}`,
            icon: ShieldAlert,
            color: 'text-rose-400',
            sub: 'Suspicious, leak, or policy flags',
          },
          {
            label: 'Benign Communications',
            val: `${benignCount}`,
            icon: ShieldCheck,
            color: 'text-emerald-400',
            sub: 'Standard workplace collaboration',
          },
        ].map((m, i) => {
          const Icon = m.icon;
          return (
            <div key={i} className="rounded-xl border border-gray-800 bg-[#0d1526] p-4 shadow-lg">
              <div className="flex items-center justify-between text-gray-400">
                <span className="text-xs font-mono uppercase tracking-wider">{m.label}</span>
                <Icon className={`w-4 h-4 ${m.color}`} />
              </div>
              <p className="text-2xl font-bold font-mono mt-2 text-white">{m.val}</p>
              <span className="text-[10px] text-gray-500 font-mono">{m.sub}</span>
            </div>
          );
        })}
      </div>

      {/* Analytics: Class Breakdown + Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Class Frequency Table */}
        <div className="lg:col-span-2 rounded-xl border border-gray-800 bg-[#0d1526] p-5 shadow-lg">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-gray-200 flex items-center gap-2">
              <BarChart2 className="w-4 h-4 text-cyan-400" />
              Categorization Distribution Breakdown
            </h3>
            <span className="text-xs font-mono text-gray-500">Forensic Category Proportions</span>
          </div>

          {pieData.length === 0 ? (
            <EmptyState
              icon={Cpu}
              title="No Predictions Available"
              description="Run machine learning classification on this investigation's extracted messages."
              className="p-6 border-0 bg-transparent"
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left font-mono text-xs border-collapse">
                <thead>
                  <tr className="border-b border-gray-800 text-gray-400">
                    <th className="p-2.5 uppercase">Category / Threat Type</th>
                    <th className="p-2.5 uppercase text-center">Identified Messages</th>
                    <th className="p-2.5 uppercase text-right">Percentage Share</th>
                  </tr>
                </thead>
                <tbody>
                  {pieData.map((item, idx) => {
                    const pct = results.length > 0 ? ((item.value / results.length) * 100).toFixed(1) : '0';
                    const color = CATEGORY_COLORS[item.name] || DEFAULT_COLORS[idx % DEFAULT_COLORS.length];
                    const isThreat =
                      item.name.includes('Suspicious') ||
                      item.name.includes('leakage') ||
                      item.name.includes('Policy');
                    return (
                      <tr key={idx} className="border-b border-gray-800/50 hover:bg-navy-950/40">
                        <td className="p-2.5 flex items-center gap-2">
                          <span className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ backgroundColor: color }} />
                          <span className={`font-semibold ${isThreat ? 'text-rose-400' : 'text-gray-200'}`}>
                            {item.name}
                          </span>
                        </td>
                        <td className="p-2.5 text-center text-cyan-300 font-bold">{item.value}</td>
                        <td className="p-2.5 text-right text-gray-400">{pct}%</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Classification Distribution Chart */}
        <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-5 shadow-lg">
          <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-gray-200 mb-2">
            Class Proportions
          </h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={pieData.length > 0 ? pieData : [{ name: 'Pending Inference', value: 1 }]}
                  cx="50%"
                  cy="50%"
                  outerRadius={75}
                  dataKey="value"
                >
                  {pieData.map((entry, i) => (
                    <Cell
                      key={i}
                      fill={CATEGORY_COLORS[entry.name] || DEFAULT_COLORS[i % DEFAULT_COLORS.length]}
                    />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0a0f1e',
                    borderColor: '#1e2a3a',
                    borderRadius: '8px',
                    fontFamily: 'monospace',
                    fontSize: '12px',
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Category Filter Chips */}
      <div className="flex flex-wrap items-center gap-2">
        {availableCategories.map((cat) => (
          <button
            key={cat}
            onClick={() => setCategoryFilter(cat)}
            className={`px-3 py-1 rounded-lg text-xs font-mono transition-colors ${
              categoryFilter === cat
                ? 'bg-cyan-950 text-cyan-400 border border-cyan-700'
                : 'text-gray-400 hover:text-white bg-navy-900 border border-gray-800'
            }`}
          >
            {cat}
          </button>
        ))}
      </div>

      {/* Inferred Artifacts Table */}
      {!selectedInv ? (
        <EmptyState title="No investigation selected" description="Select a case above to inspect inference logs." />
      ) : filteredResults.length === 0 && !loading ? (
        <EmptyState
          title="No classification records found"
          description="Click 'Classify All Messages' above to run NLP inference on this investigation's communications."
        />
      ) : (
        <div className="space-y-3">
          <div className="rounded-xl border border-gray-800 bg-[#0d1526] overflow-hidden">
            <DataTable
              columns={columns}
              data={filteredResults}
              loading={loading}
              searchPlaceholder="Search classifications by ID, category, content, sender, receiver..."
              onRowClick={(row) => toggleRow(row.id)}
            />
          </div>

          {/* Detailed Explainable AI (XAI) Drawer */}
          {expandedRow && (
            <div className="p-5 rounded-xl border border-cyan-800/40 bg-navy-950/95 shadow-2xl space-y-4 font-mono text-xs animate-fade-in">
              {(() => {
                const selectedClf = results.find((r) => r.id === expandedRow);
                if (!selectedClf) return null;
                const explanationObj = selectedClf.explanation_data || selectedClf.explanation || {};
                const featList =
                  explanationObj.feature_importance ||
                  selectedClf.feature_importance ||
                  [];
                const explanationText =
                  explanationObj.explanation ||
                  selectedClf.explanation ||
                  selectedClf.text_explanation ||
                  'No detailed explanation recorded.';

                return (
                  <div>
                    <div className="flex flex-wrap justify-between items-center text-gray-400 border-b border-gray-800 pb-2 mb-3 gap-2">
                      <span className="text-cyan-400 font-bold flex items-center gap-1.5 text-sm">
                        <Sparkles className="w-4 h-4 text-cyan-400" />
                        EXPLAINABLE AI (XAI) FORENSIC INSPECTOR
                      </span>
                      <span className="text-gray-400 text-[11px]">
                        Model: {selectedClf.model_name || 'TFIDF_LogisticRegression_InsiderThreat'} (v{selectedClf.model_version || '2.0'})
                      </span>
                    </div>

                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-gray-300 mb-3 bg-navy-900/60 p-3 rounded-lg border border-gray-800">
                      <div>
                        <span className="text-gray-500 block text-[10px] uppercase">Message ID:</span>
                        <span className="text-cyan-300 font-semibold">{selectedClf.custom_message_id || selectedClf.message_id}</span>
                      </div>
                      <div>
                        <span className="text-gray-500 block text-[10px] uppercase">Participants:</span>
                        <span className="text-gray-200">{selectedClf.sender || 'unknown'} → {selectedClf.receiver || 'unknown'}</span>
                      </div>
                      <div>
                        <span className="text-gray-500 block text-[10px] uppercase">Source Evidence:</span>
                        <span className="text-gray-400 truncate block">{selectedClf.source_evidence || selectedClf.evidence_id}</span>
                      </div>
                      <div>
                        <span className="text-gray-500 block text-[10px] uppercase">Classification Timestamp:</span>
                        <span className="text-gray-400">
                          {selectedClf.classified_at ? new Date(selectedClf.classified_at).toLocaleString() : '—'}
                        </span>
                      </div>
                    </div>

                    {/* Message Text */}
                    <div className="mb-3">
                      <span className="text-gray-400 text-[11px] uppercase block mb-1">Original Extracted Text:</span>
                      <div className="bg-navy-900 p-3 rounded border border-gray-800 text-gray-100 font-sans text-sm leading-relaxed whitespace-pre-wrap">
                        {selectedClf.content || selectedClf.message_text || '[No Text]'}
                      </div>
                    </div>

                    {/* Explainability Feature Breakdown */}
                    <div className="space-y-2">
                      <span className="text-cyan-400 text-[11px] uppercase font-bold flex items-center gap-1.5">
                        <Info className="w-3.5 h-3.5" />
                        Mathematical Feature Attribution (TF-IDF Linguistic Weights)
                      </span>

                      {featList.length > 0 ? (
                        <div className="flex flex-wrap gap-2">
                          {featList.map((feat, i) => (
                            <span
                              key={i}
                              className="px-2.5 py-1 rounded bg-navy-900 border border-cyan-800/50 text-cyan-300 text-xs font-mono flex items-center gap-1.5"
                            >
                              <span className="font-semibold">{feat.feature || feat.name}</span>
                              <span className="text-emerald-400 text-[10px]">
                                +{(feat.weight ?? feat.score ?? 0).toFixed(4)}
                              </span>
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span className="text-gray-500 text-xs italic">
                          Baseline linguistic features evaluated across vocabulary.
                        </span>
                      )}
                    </div>

                    {/* Decision Text & Legal Disclaimer */}
                    <div className="mt-3 p-3 rounded-lg bg-navy-900/80 border border-gray-800 text-xs text-gray-300 space-y-1.5">
                      <span className="text-gray-400 font-semibold block text-[11px] uppercase">Examiner Guidance:</span>
                      <p className="leading-relaxed font-sans text-gray-200">
                        {typeof explanationText === 'string' ? explanationText : JSON.stringify(explanationText)}
                      </p>
                      <p className="text-[11px] text-amber-400/80 italic font-sans border-t border-gray-800 pt-1.5">
                        * Notice: Machine learning classifications represent automated linguistic indicators for forensic contextual correlation. They do not constitute legal determinations of employee culpability or intent.
                      </p>
                    </div>
                  </div>
                );
              })()}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
