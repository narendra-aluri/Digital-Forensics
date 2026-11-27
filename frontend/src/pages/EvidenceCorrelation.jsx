import React, { useState, useEffect, useMemo } from 'react';
import {
  Share2, Play, RefreshCw, Info, Link2, X, ZoomIn, ZoomOut,
  Users, Clock, Database, BrainCircuit, ShieldCheck, Eye,
  ArrowRight, CheckCircle2, AlertCircle, FileText
} from 'lucide-react';
import toast from 'react-hot-toast';
import api from '../services/api';
import PageHeader from '../components/PageHeader';
import DataTable from '../components/DataTable';
import Badge from '../components/Badge';
import EmptyState from '../components/EmptyState';

export default function EvidenceCorrelation() {
  const [investigations, setInvestigations] = useState([]);
  const [selectedInv, setSelectedInv] = useState('');
  const [graphData, setGraphData] = useState({ nodes: [], edges: [] });
  const [correlations, setCorrelations] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);
  const [correlating, setCorrelating] = useState(false);
  const [selectedNode, setSelectedNode] = useState(null);
  const [selectedCorrelation, setSelectedCorrelation] = useState(null);
  const [activeCategoryFilter, setActiveCategoryFilter] = useState('ALL');
  const [zoom, setZoom] = useState(1);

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
      loadCorrelationData(selectedInv);
    }
  }, [selectedInv]);

  const loadCorrelationData = async (invId) => {
    try {
      setLoading(true);
      const [resResults, resSummary] = await Promise.allSettled([
        api.correlation.getResults(invId),
        api.correlation.getSummary(invId)
      ]);

      let resData = null;
      if (resResults.status === 'fulfilled') {
        resData = resResults.value.data || resResults.value;
      }

      if (resSummary.status === 'fulfilled' && resSummary.value.data?.data) {
        setSummary(resSummary.value.data.data);
      } else if (resData?.category_summary) {
        setSummary({ category_distribution: resData.category_summary, total_correlations: resData.correlation_count });
      }

      const rawCorrs = resData?.correlations || resData?.items || [];
      const rawNodes = resData?.nodes || [];

      // Normalize correlations
      const normalizedCorrs = rawCorrs.map((c, idx) => ({
        ...c,
        id: c.id || c.correlation_id || `corr-${idx}`,
        source: c.source || c.source_entity,
        target: c.target || c.target_entity,
        category: c.category || c.correlation_type || 'participant_correlation',
        relationship_type: c.relationship_type || 'correlated',
        confidence: c.confidence ?? c.strength ?? 1.0,
        strength: c.strength ?? c.confidence ?? 1.0,
        explanation: c.relationship_explanation || c.explanation || c.reason || 'Forensic association',
        observations: c.supporting_observations || c.observations || [],
        message_ids: c.related_message_ids || c.message_ids || [],
        evidence_ids: c.related_evidence_ids || c.evidence_ids || [],
        participants: c.participants || [],
        is_direct: c.is_direct_evidence ?? (c.nature === 'direct_evidence')
      }));

      // Normalize and layout nodes
      let nodes = rawNodes;
      if (nodes.length === 0 && normalizedCorrs.length > 0) {
        const nodeMap = new Map();
        normalizedCorrs.forEach((e) => {
          if (e.source && !nodeMap.has(e.source)) {
            nodeMap.set(e.source, {
              id: e.source,
              label: e.source,
              type: e.source.startsWith('MSG') ? 'message' : (e.source.includes('person') || e.source.startsWith('employee')) ? 'person' : 'evidence'
            });
          }
          if (e.target && !nodeMap.has(e.target)) {
            nodeMap.set(e.target, {
              id: e.target,
              label: e.target,
              type: e.target.startsWith('MSG') ? 'message' : (e.target.includes('person') || e.target.startsWith('employee')) ? 'person' : 'evidence'
            });
          }
        });
        nodes = Array.from(nodeMap.values());
      }

      if (nodes.length > 0) {
        const centerX = 400;
        const centerY = 220;
        const radius = Math.min(centerX, centerY) - 70;
        nodes = nodes.map((node, i) => {
          if (node.x !== undefined && node.y !== undefined) return node;
          const angle = (i / nodes.length) * 2 * Math.PI;
          return {
            ...node,
            x: Math.round(centerX + radius * Math.cos(angle)),
            y: Math.round(centerY + radius * Math.sin(angle)),
          };
        });
      }

      // Edges for visualization
      const edges = normalizedCorrs.map((c) => ({
        source: c.source,
        target: c.target,
        relationship_type: c.relationship_type,
        category: c.category,
        confidence: c.confidence,
        strength: c.strength,
        reason: c.explanation
      }));

      setGraphData({ nodes, edges });
      setCorrelations(normalizedCorrs);

    } catch (err) {
      console.error('Error loading correlation data:', err);
      toast.error('Failed to load correlation data.');
    } finally {
      setLoading(false);
    }
  };

  const handleRunCorrelation = async () => {
    if (!selectedInv) {
      toast.error('Select an investigation to run correlation engine');
      return;
    }
    try {
      setCorrelating(true);
      const res = await api.correlation.start(selectedInv);
      const count = res.data?.data?.correlation_count ?? res.data?.correlations?.length ?? 'Multiple';
      toast.success(`Cross-evidence correlation completed: ${count} relationships identified!`);
      await loadCorrelationData(selectedInv);
    } catch (err) {
      console.error(err);
      const msg = err.response?.data?.message || err.message || 'Correlation execution failed.';
      toast.error(msg);
    } finally {
      setCorrelating(false);
    }
  };

  const getNodeColor = (type) => {
    switch (type) {
      case 'person':
        return '#06b6d4'; // Cyan
      case 'message':
        return '#3b82f6'; // Blue
      case 'evidence':
        return '#a855f7'; // Purple
      case 'recovered_file':
      case 'file':
        return '#10b981'; // Emerald
      case 'classification':
        return '#f59e0b'; // Amber
      default:
        return '#64748b'; // Slate
    }
  };

  const getCategoryBadgeVariant = (category) => {
    switch (category) {
      case 'participant_correlation':
        return 'cyan';
      case 'temporal_correlation':
        return 'blue';
      case 'evidence_correlation':
        return 'purple';
      case 'classification_correlation':
        return 'amber';
      default:
        return 'default';
    }
  };

  const filteredCorrelations = useMemo(() => {
    if (activeCategoryFilter === 'ALL') return correlations;
    return correlations.filter((c) => c.category === activeCategoryFilter);
  }, [correlations, activeCategoryFilter]);

  const relationshipColumns = [
    {
      header: 'Source Entity',
      accessor: 'source',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-xs text-cyan-400 font-semibold truncate max-w-[140px] block" title={row.source}>
          {row.source}
        </span>
      ),
    },
    {
      header: 'Target Entity',
      accessor: 'target',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-xs text-purple-400 font-semibold truncate max-w-[160px] block" title={row.target}>
          {row.target}
        </span>
      ),
    },
    {
      header: 'Correlation Category',
      accessor: 'category',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-[10px] uppercase tracking-wider px-2 py-0.5 rounded bg-navy-950 border border-gray-700 text-gray-300">
          {(row.category || '').replace('_correlation', '')}
        </span>
      ),
    },
    {
      header: 'Relationship Type',
      accessor: 'relationship_type',
      sortable: true,
      render: (row) => (
        <span className="font-mono text-[11px] text-gray-200">
          {(row.relationship_type || '').replace(/_/g, ' ')}
        </span>
      ),
    },
    {
      header: 'Strength / Conf',
      accessor: 'strength',
      sortable: true,
      render: (row) => {
        const val = row.strength ?? row.confidence;
        return (
          <span className="font-mono text-xs text-emerald-400 font-bold">
            {val !== null && val !== undefined ? `${Math.round(val * 100)}%` : '—'}
          </span>
        );
      },
    },
    {
      header: 'Evidentiary Nature',
      accessor: 'nature',
      render: (row) => (
        <span className={`font-mono text-[10px] px-2 py-0.5 rounded border ${
          row.is_direct
            ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800'
            : 'bg-blue-950/40 text-blue-300 border-blue-800'
        }`}>
          {row.is_direct ? 'DIRECT RECORD' : 'INFERRED PATTERN'}
        </span>
      ),
    },
    {
      header: 'Actions',
      accessor: 'actions',
      render: (row) => (
        <button
          onClick={() => setSelectedCorrelation(row)}
          className="flex items-center gap-1 px-2.5 py-1 text-xs font-mono rounded bg-cyan-950/60 hover:bg-cyan-900 border border-cyan-800/60 text-cyan-300 transition-colors"
        >
          <Eye className="w-3 h-3" />
          Inspect
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Cross-Evidence Graph Correlation"
        subtitle="Graph-theoretic analysis linking messages, participants, temporal sequences, cryptographic hashes, and ML classifications"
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
                  {inv.case_number || inv.investigation_id || inv.id?.slice(0, 8)} - {inv.name}
                </option>
              ))}
            </select>

            <button
              onClick={() => loadCorrelationData(selectedInv)}
              disabled={loading || !selectedInv}
              className="p-1.5 rounded-lg bg-navy-950 hover:bg-navy-850 text-gray-300 border border-gray-800 disabled:opacity-50"
              title="Refresh correlation data"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            </button>

            <button
              onClick={handleRunCorrelation}
              disabled={correlating || !selectedInv}
              className="flex items-center gap-2 px-4 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold font-mono text-xs transition-colors shadow-lg shadow-cyan-950/40 disabled:opacity-50"
            >
              <Play className={`w-3.5 h-3.5 ${correlating ? 'animate-spin' : ''}`} />
              {correlating ? 'Correlating Graph...' : 'Generate Correlations'}
            </button>
          </div>
        }
      />

      {/* Summary KPI Metrics Bar */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl border border-gray-800 bg-[#0d1526] shadow-lg">
          <div className="flex items-center justify-between text-gray-400 text-xs font-mono uppercase tracking-wider mb-1">
            <span>Total Correlations</span>
            <Link2 className="w-4 h-4 text-cyan-400" />
          </div>
          <p className="text-2xl font-bold font-mono text-white">{correlations.length}</p>
          <span className="text-[11px] text-gray-500 font-mono mt-0.5 block">Graph relationships persisted</span>
        </div>

        <div className="p-4 rounded-xl border border-gray-800 bg-[#0d1526] shadow-lg">
          <div className="flex items-center justify-between text-gray-400 text-xs font-mono uppercase tracking-wider mb-1">
            <span>Participant Links</span>
            <Users className="w-4 h-4 text-blue-400" />
          </div>
          <p className="text-2xl font-bold font-mono text-blue-400">
            {correlations.filter((c) => c.category === 'participant_correlation').length}
          </p>
          <span className="text-[11px] text-gray-500 font-mono mt-0.5 block">Bilateral & hub ties</span>
        </div>

        <div className="p-4 rounded-xl border border-gray-800 bg-[#0d1526] shadow-lg">
          <div className="flex items-center justify-between text-gray-400 text-xs font-mono uppercase tracking-wider mb-1">
            <span>Temporal Sequences</span>
            <Clock className="w-4 h-4 text-emerald-400" />
          </div>
          <p className="text-2xl font-bold font-mono text-emerald-400">
            {correlations.filter((c) => c.category === 'temporal_correlation').length}
          </p>
          <span className="text-[11px] text-gray-500 font-mono mt-0.5 block">Response turnarounds</span>
        </div>

        <div className="p-4 rounded-xl border border-gray-800 bg-[#0d1526] shadow-lg">
          <div className="flex items-center justify-between text-gray-400 text-xs font-mono uppercase tracking-wider mb-1">
            <span>Classification Ties</span>
            <BrainCircuit className="w-4 h-4 text-amber-400" />
          </div>
          <p className="text-2xl font-bold font-mono text-amber-400">
            {correlations.filter((c) => c.category === 'classification_correlation').length}
          </p>
          <span className="text-[11px] text-gray-500 font-mono mt-0.5 block">Behavioral baseline & alerts</span>
        </div>
      </div>

      {/* Graph Visualizer Container */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <div className="lg:col-span-3 rounded-xl border border-gray-800 bg-[#0d1526] p-4 shadow-xl relative overflow-hidden">
          {/* Legend & Controls Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-gray-800 pb-3 mb-2 font-mono text-xs">
            <div className="flex items-center gap-4 flex-wrap">
              <span className="text-gray-400 flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-cyan-500"></span> Participants
              </span>
              <span className="text-gray-400 flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-blue-500"></span> Messages
              </span>
              <span className="text-gray-400 flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-purple-500"></span> Evidence
              </span>
              <span className="text-gray-400 flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500"></span> Carved Files
              </span>
              <span className="text-gray-400 flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-amber-500"></span> Classification
              </span>
            </div>

            <div className="flex items-center gap-1">
              <button
                onClick={() => setZoom((z) => Math.min(1.6, z + 0.1))}
                className="p-1 rounded bg-navy-950 hover:bg-navy-800 text-gray-300 border border-gray-800"
                title="Zoom in"
              >
                <ZoomIn className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => setZoom((z) => Math.max(0.6, z - 0.1))}
                className="p-1 rounded bg-navy-950 hover:bg-navy-800 text-gray-300 border border-gray-800"
                title="Zoom out"
              >
                <ZoomOut className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => setZoom(1.0)}
                className="px-2 py-0.5 rounded bg-navy-950 hover:bg-navy-800 text-gray-300 border border-gray-800 text-[10px]"
                title="Reset zoom"
              >
                1:1
              </button>
            </div>
          </div>

          {/* SVG Force-Directed Graphic Display */}
          <div className="w-full h-96 bg-navy-950/60 rounded-lg border border-gray-900 overflow-hidden flex items-center justify-center">
            {graphData.nodes.length === 0 ? (
              <EmptyState
                icon={Share2}
                title="No Correlation Graph Data"
                description="Click 'Generate Correlations' to construct the multi-source graph from SQLite extracted records."
                className="p-6 border-0 bg-transparent"
              />
            ) : (
              <svg
                viewBox="0 0 800 450"
                className="w-full h-full cursor-grab active:cursor-grabbing transition-transform duration-200"
                style={{ transform: `scale(${zoom})` }}
              >
                <defs>
                  <marker
                    id="arrowhead"
                    markerWidth="7"
                    markerHeight="5"
                    refX="14"
                    refY="2.5"
                    orient="auto"
                  >
                    <polygon points="0 0, 7 2.5, 0 5" fill="#4b5563" />
                  </marker>
                </defs>

                {/* Render Graph Edges */}
                {graphData.edges.map((edge, i) => {
                  const sNode = graphData.nodes.find((n) => n.id === edge.source || n.label === edge.source);
                  const tNode = graphData.nodes.find((n) => n.id === edge.target || n.label === edge.target);
                  if (!sNode || !tNode) return null;

                  const midX = (sNode.x + tNode.x) / 2;
                  const midY = (sNode.y + tNode.y) / 2;

                  return (
                    <g key={`edge-${i}`}>
                      <line
                        x1={sNode.x}
                        y1={sNode.y}
                        x2={tNode.x}
                        y2={tNode.y}
                        stroke="#374151"
                        strokeWidth="1.5"
                        strokeDasharray="4 2"
                        markerEnd="url(#arrowhead)"
                      />
                      <text
                        x={midX}
                        y={midY - 4}
                        fill="#9ca3af"
                        fontSize="8"
                        fontFamily="monospace"
                        textAnchor="middle"
                        className="select-none bg-black"
                      >
                        {(edge.relationship_type || '').replace(/_/g, ' ')}
                      </text>
                    </g>
                  );
                })}

                {/* Render Graph Nodes */}
                {graphData.nodes.map((node) => {
                  const isSelected = selectedNode?.id === node.id;
                  const nodeColor = getNodeColor(node.type || node.entity_type);

                  return (
                    <g
                      key={`node-${node.id}`}
                      className="cursor-pointer transition-all"
                      onClick={() => setSelectedNode(node)}
                    >
                      {isSelected && (
                        <circle
                          cx={node.x}
                          cy={node.y}
                          r="22"
                          fill="none"
                          stroke={nodeColor}
                          strokeWidth="2"
                          className="animate-ping opacity-50"
                        />
                      )}
                      <circle
                        cx={node.x}
                        cy={node.y}
                        r="14"
                        fill="#0d1526"
                        stroke={nodeColor}
                        strokeWidth={isSelected ? '3' : '2'}
                      />
                      <circle cx={node.x} cy={node.y} r="4" fill={nodeColor} />
                      <text
                        x={node.x}
                        y={node.y + 24}
                        fill="#e5e7eb"
                        fontSize="9"
                        fontWeight="bold"
                        fontFamily="monospace"
                        textAnchor="middle"
                        className="select-none pointer-events-none"
                      >
                        {node.label || node.display_name || node.id}
                      </text>
                    </g>
                  );
                })}
              </svg>
            )}
          </div>
        </div>

        {/* Selected Node Sidebar Inspector */}
        <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-5 shadow-xl flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-gray-800 pb-3 mb-4">
              <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400">
                Entity Inspector
              </h3>
              {selectedNode && (
                <button
                  onClick={() => setSelectedNode(null)}
                  className="text-gray-500 hover:text-white"
                >
                  <X className="w-4 h-4" />
                </button>
              )}
            </div>

            {selectedNode ? (
              <div className="space-y-4 font-mono text-xs">
                <div>
                  <span className="text-gray-500 uppercase block mb-1">Entity ID:</span>
                  <span className="text-white font-bold text-sm break-all">{selectedNode.id}</span>
                </div>
                <div>
                  <span className="text-gray-500 uppercase block mb-1">Entity Type:</span>
                  <Badge variant={selectedNode.type || selectedNode.entity_type || 'default'}>
                    {selectedNode.type || selectedNode.entity_type || 'Entity'}
                  </Badge>
                </div>
                <div>
                  <span className="text-gray-500 uppercase block mb-1">Label:</span>
                  <p className="text-gray-200 bg-navy-950 p-2.5 rounded border border-gray-800 break-all">
                    {selectedNode.label || selectedNode.display_name}
                  </p>
                </div>
                <div>
                  <span className="text-gray-500 uppercase block mb-1">Correlated Edges:</span>
                  <p className="text-cyan-400">
                    {
                      graphData.edges.filter(
                        (e) => e.source === selectedNode.id || e.target === selectedNode.id ||
                               e.source === selectedNode.label || e.target === selectedNode.label
                      ).length
                    }{' '}
                    Active Link(s)
                  </p>
                </div>
              </div>
            ) : (
              <div className="text-center py-16 text-gray-500 font-mono text-xs">
                <Info className="w-8 h-8 mx-auto mb-2 opacity-50" />
                Click on any node in the interactive graph to view evidentiary properties and links.
              </div>
            )}
          </div>

          <div className="pt-4 border-t border-gray-800 text-[11px] font-mono text-gray-500">
            Graph: Multi-Source DiGraph Engine
          </div>
        </div>
      </div>

      {/* Filter Chips & Matrix Table */}
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-sm font-semibold font-mono uppercase tracking-wider text-cyan-400 flex items-center gap-2">
            <Link2 className="w-4 h-4" />
            Correlated Evidence Matrix ({filteredCorrelations.length})
          </h3>

          {/* Category Filter Chips */}
          <div className="flex items-center gap-2 flex-wrap">
            {[
              { id: 'ALL', label: 'All Categories' },
              { id: 'participant_correlation', label: 'Participant' },
              { id: 'temporal_correlation', label: 'Temporal' },
              { id: 'evidence_correlation', label: 'Evidence' },
              { id: 'classification_correlation', label: 'Classification' }
            ].map((chip) => (
              <button
                key={chip.id}
                onClick={() => setActiveCategoryFilter(chip.id)}
                className={`px-3 py-1 rounded-full text-xs font-mono transition-colors ${
                  activeCategoryFilter === chip.id
                    ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500'
                    : 'bg-navy-950 text-gray-400 border border-gray-800 hover:border-gray-700'
                }`}
              >
                {chip.label}
              </button>
            ))}
          </div>
        </div>

        <DataTable
          columns={relationshipColumns}
          data={filteredCorrelations}
          loading={loading}
          searchPlaceholder="Search correlations by entity, reason, or type..."
          searchKey="explanation"
        />
      </div>

      {/* Detailed Forensic Correlation Inspector Modal */}
      {selectedCorrelation && (
        <div className="fixed inset-0 bg-black/75 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-[#0d1526] border border-cyan-500/40 rounded-xl max-w-2xl w-full p-6 shadow-2xl relative max-h-[85vh] overflow-y-auto space-y-5">
            {/* Modal Header */}
            <div className="flex items-center justify-between border-b border-gray-800 pb-3">
              <div className="flex items-center gap-2">
                <Link2 className="w-5 h-5 text-cyan-400" />
                <h3 className="text-base font-bold font-mono text-white">
                  Forensic Correlation Rationale Inspector
                </h3>
              </div>
              <button
                onClick={() => setSelectedCorrelation(null)}
                className="p-1 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Nature & Type Banner */}
            <div className="flex flex-wrap items-center justify-between gap-3 p-3 rounded-lg bg-navy-950 border border-gray-800">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs text-gray-400 uppercase">Category:</span>
                <span className="font-mono text-xs font-bold text-cyan-300 uppercase">
                  {(selectedCorrelation.category || '').replace(/_/g, ' ')}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs text-gray-400 uppercase">Confidence:</span>
                <span className="font-mono text-xs font-bold text-emerald-400">
                  {Math.round((selectedCorrelation.strength ?? selectedCorrelation.confidence) * 100)}%
                </span>
                <span className={`font-mono text-[10px] px-2 py-0.5 rounded border ${
                  selectedCorrelation.is_direct
                    ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800'
                    : 'bg-blue-950/40 text-blue-300 border-blue-800'
                }`}>
                  {selectedCorrelation.is_direct ? 'DIRECT EVIDENCE' : 'INFERRED RELATIONSHIP'}
                </span>
              </div>
            </div>

            {/* Source & Target Relationship Box */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="p-3 rounded-lg bg-navy-950/80 border border-gray-800">
                <span className="text-[11px] font-mono text-gray-500 uppercase block mb-1">Source Entity</span>
                <p className="font-mono text-sm text-cyan-300 font-bold break-all">
                  {selectedCorrelation.source}
                </p>
              </div>
              <div className="p-3 rounded-lg bg-navy-950/80 border border-gray-800">
                <span className="text-[11px] font-mono text-gray-500 uppercase block mb-1">Target Entity</span>
                <p className="font-mono text-sm text-purple-300 font-bold break-all">
                  {selectedCorrelation.target}
                </p>
              </div>
            </div>

            {/* Detailed Explanation */}
            <div className="space-y-1.5">
              <span className="text-xs font-mono uppercase tracking-wider text-cyan-400 flex items-center gap-1.5">
                <FileText className="w-3.5 h-3.5" />
                Relationship Explanation
              </span>
              <p className="p-3.5 rounded-lg bg-navy-950 text-gray-200 text-xs font-sans leading-relaxed border border-gray-800">
                {selectedCorrelation.explanation}
              </p>
            </div>

            {/* Supporting Observations List */}
            {selectedCorrelation.observations && selectedCorrelation.observations.length > 0 && (
              <div className="space-y-2">
                <span className="text-xs font-mono uppercase tracking-wider text-cyan-400 flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                  Supporting Forensic Observations
                </span>
                <ul className="space-y-1.5 p-3 rounded-lg bg-navy-950 border border-gray-800 text-xs font-mono text-gray-300">
                  {selectedCorrelation.observations.map((obs, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="text-cyan-400 font-bold">•</span>
                      <span>{obs}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Related Artifact References */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs font-mono text-gray-400">
              <div>
                <span className="uppercase text-[11px] text-gray-500 block mb-1">Related Message IDs:</span>
                <p className="text-gray-200 bg-navy-950 p-2 rounded border border-gray-800 break-all">
                  {selectedCorrelation.message_ids?.length > 0
                    ? selectedCorrelation.message_ids.join(', ')
                    : 'N/A (Cross-Evidence Node)'}
                </p>
              </div>
              <div>
                <span className="uppercase text-[11px] text-gray-500 block mb-1">Participants Involved:</span>
                <p className="text-gray-200 bg-navy-950 p-2 rounded border border-gray-800 break-all">
                  {selectedCorrelation.participants?.length > 0
                    ? selectedCorrelation.participants.join(', ')
                    : 'N/A'}
                </p>
              </div>
            </div>

            {/* Evidentiary Notice Banner */}
            <div className="p-3 rounded-lg border border-amber-500/30 bg-amber-950/20 text-amber-300 text-xs font-mono flex items-start gap-2">
              <AlertCircle className="w-4 h-4 text-amber-400 flex-shrink-0 mt-0.5" />
              <p className="text-amber-300/80 font-sans text-[11px] leading-relaxed">
                <strong>Forensic Standard Notice:</strong> Structural graph correlations and temporal proximity metrics serve
                as corroborative indicators to guide investigative priority. Under Daubert/Frye standards, correlations
                do not establish intent and must be contextualized by a qualified analyst.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
