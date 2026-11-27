import React, { useEffect, useState } from 'react';
import {
  FolderKanban,
  HardDrive,
  FileSearch,
  Cpu,
  MessageSquare,
  AlertTriangle,
  RefreshCw,
  PlusCircle,
  TrendingUp,
} from 'lucide-react';
import {
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  CartesianGrid,
  Legend,
} from 'recharts';
import { Link } from 'react-router-dom';
import api from '../services/api';
import StatCard from '../components/StatCard';
import PageHeader from '../components/PageHeader';
import LoadingSpinner from '../components/LoadingSpinner';
import EmptyState from '../components/EmptyState';

const COLORS = ['#00d4ff', '#3b82f6', '#8b5cf6', '#10b981', '#f59e0b', '#ef4444'];

export default function Dashboard() {
  const [loading, setLoading] = useState(true);
  const [data, setData] = useState(null);
  const [investigations, setInvestigations] = useState([]);
  const [selectedInv, setSelectedInv] = useState('');
  const [refreshing, setRefreshing] = useState(false);

  const fetchDashboardData = async (invId = selectedInv) => {
    try {
      setRefreshing(true);
      const res = await api.dashboard.getSummary(invId || undefined);
      setData(res.data || res);
    } catch (err) {
      console.error('Failed to fetch dashboard data:', err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  const fetchInvestigations = async () => {
    try {
      const res = await api.investigations.getAll();
      const list = res.data?.investigations || res.investigations || (Array.isArray(res) ? res : []);
      setInvestigations(list);
    } catch (err) {
      console.error('Failed to load investigations:', err);
    }
  };

  useEffect(() => {
    fetchInvestigations();
    fetchDashboardData();

    // Auto-refresh every 30 seconds
    const interval = setInterval(() => {
      fetchDashboardData(selectedInv);
    }, 30000);
    return () => clearInterval(interval);
  }, [selectedInv]);

  const summary = data?.summary || {};
  const stats = [
    {
      title: 'Total Investigations',
      value: summary.total_investigations ?? 0,
      icon: FolderKanban,
      color: 'blue',
      subtext: 'Active digital cases',
    },
    {
      title: 'Total Evidence Files',
      value: summary.total_evidence_files ?? 0,
      icon: HardDrive,
      color: 'cyan',
      subtext: 'Ingested raw forensic images',
    },
    {
      title: 'Recovered Files',
      value: summary.recovered_files ?? 0,
      icon: FileSearch,
      color: 'purple',
      subtext: 'Carved & reconstructed',
    },
    {
      title: 'Classified Artifacts',
      value: summary.classified_artifacts ?? 0,
      icon: Cpu,
      color: 'emerald',
      subtext: 'Categorized via ML models',
    },
    {
      title: 'Extracted Messages',
      value: summary.extracted_messages ?? 0,
      icon: MessageSquare,
      color: 'amber',
      subtext: 'Parsed communication logs',
    },
    {
      title: 'Relevant Findings',
      value: summary.activity_findings ?? 0,
      icon: AlertTriangle,
      color: 'rose',
      subtext: 'High-risk anomalies flagged',
    },
  ];

  // Distribution chart data
  const categoryData = (data?.category_distribution || []).filter((item) => (item.value || 0) > 0);
  const fileTypeData = (data?.file_type_distribution || []).filter((item) => (item.count || 0) > 0);
  const timelineActivityData = data?.timeline_trend || [];
  const priorityData = (data?.priority_distribution || []).filter((item) => (item.value || 0) > 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Forensic Operations Center"
        subtitle="Real-time multi-source digital evidence analysis, explainable classification & timeline correlation"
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
              onClick={() => fetchDashboardData(selectedInv)}
              disabled={refreshing}
              className="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-gray-700 bg-navy-800 hover:bg-navy-700 text-xs font-mono text-gray-300 transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              Sync
            </button>

            <Link
              to="/new-investigation"
              className="flex items-center gap-2 px-3.5 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold font-mono transition-colors shadow-lg shadow-cyan-950/40"
            >
              <PlusCircle className="w-4 h-4" />
              New Case
            </Link>
          </div>
        }
      />

      {/* Metric Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {stats.map((stat, i) => (
          <StatCard
            key={i}
            title={stat.title}
            value={stat.value}
            icon={stat.icon}
            color={stat.color}
            subtext={stat.subtext}
            loading={loading}
          />
        ))}
      </div>

      {loading ? (
        <LoadingSpinner message="Aggregating multi-source forensic metrics..." />
      ) : (
        <>
          {/* Charts Row 1 */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Artifact Categories Pie */}
            <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-5 shadow-lg">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-semibold font-mono tracking-wider uppercase text-gray-300 flex items-center gap-2">
                  <Cpu className="w-4 h-4 text-cyan-400" />
                  AI Classification Breakdown
                </h3>
                <span className="text-xs font-mono text-gray-500">Confidence Weighted</span>
              </div>
              <div className="h-64">
                {categoryData.length === 0 ? (
                  <EmptyState
                    icon={Cpu}
                    title="No Classification Data"
                    description="Run AI classification on extracted messages to view breakdown."
                    className="p-4 border-0 bg-transparent h-full"
                  />
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={categoryData}
                        cx="50%"
                        cy="50%"
                        innerRadius={60}
                        outerRadius={85}
                        paddingAngle={4}
                        dataKey="value"
                      >
                        {categoryData.map((_, index) => (
                          <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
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
                      <Legend
                        verticalAlign="bottom"
                        height={36}
                        formatter={(val) => <span className="text-xs font-mono text-gray-300">{val}</span>}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>

            {/* Recovered File Types Bar */}
            <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-5 shadow-lg">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-semibold font-mono tracking-wider uppercase text-gray-300 flex items-center gap-2">
                  <HardDrive className="w-4 h-4 text-purple-400" />
                  Evidence Carving Distribution
                </h3>
                <span className="text-xs font-mono text-gray-500">File Signature Detection</span>
              </div>
              <div className="h-64">
                {fileTypeData.length === 0 ? (
                  <EmptyState
                    icon={HardDrive}
                    title="No Evidence Files"
                    description="Upload evidence images or logs to display file type metrics."
                    className="p-4 border-0 bg-transparent h-full"
                  />
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={fileTypeData} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e2a3a" vertical={false} />
                      <XAxis
                        dataKey="name"
                        stroke="#6b7280"
                        fontSize={11}
                        tickLine={false}
                        angle={-15}
                        textAnchor="end"
                      />
                      <YAxis stroke="#6b7280" fontSize={11} tickLine={false} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#0a0f1e',
                          borderColor: '#1e2a3a',
                          borderRadius: '8px',
                          fontFamily: 'monospace',
                          fontSize: '12px',
                        }}
                      />
                      <Bar dataKey="count" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>
          </div>

          {/* Charts Row 2 */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Timeline Activity Trend */}
            <div className="lg:col-span-2 rounded-xl border border-gray-800 bg-[#0d1526] p-5 shadow-lg">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-semibold font-mono tracking-wider uppercase text-gray-300 flex items-center gap-2">
                  <TrendingUp className="w-4 h-4 text-emerald-400" />
                  Temporal Communication Frequency
                </h3>
                <span className="text-xs font-mono text-gray-500">Cross-Platform Activity</span>
              </div>
              <div className="h-64">
                {timelineActivityData.length === 0 ? (
                  <EmptyState
                    icon={TrendingUp}
                    title="No Timeline Events"
                    description="Temporal activity appears here as evidence and messages are ingested."
                    className="p-4 border-0 bg-transparent h-full"
                  />
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={timelineActivityData} margin={{ top: 10, right: 20, left: -20, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e2a3a" vertical={false} />
                      <XAxis dataKey="date" stroke="#6b7280" fontSize={11} tickLine={false} />
                      <YAxis stroke="#6b7280" fontSize={11} tickLine={false} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#0a0f1e',
                          borderColor: '#1e2a3a',
                          borderRadius: '8px',
                          fontFamily: 'monospace',
                          fontSize: '12px',
                        }}
                      />
                      <Line
                        type="monotone"
                        dataKey="events"
                        stroke="#00d4ff"
                        strokeWidth={2}
                        dot={{ r: 4, fill: '#00d4ff' }}
                        activeDot={{ r: 6, fill: '#fff' }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>

            {/* Finding Severity Priority */}
            <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-5 shadow-lg">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-semibold font-mono tracking-wider uppercase text-gray-300 flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-rose-400" />
                  Flagged Threat Severity
                </h3>
                <span className="text-xs font-mono text-gray-500">Rule & Heuristic Engine</span>
              </div>
              <div className="h-64">
                {priorityData.length === 0 ? (
                  <EmptyState
                    icon={AlertTriangle}
                    title="No Flagged Threats"
                    description="Run correlation or rule analysis to view threat severity findings."
                    className="p-4 border-0 bg-transparent h-full"
                  />
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={priorityData}
                        cx="50%"
                        cy="50%"
                        outerRadius={80}
                        dataKey="value"
                        label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}
                        labelLine={false}
                      >
                        <Cell fill="#ef4444" />
                        <Cell fill="#f97316" />
                        <Cell fill="#eab308" />
                        <Cell fill="#10b981" />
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
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
