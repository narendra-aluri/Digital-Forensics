import React, { useState, useEffect } from 'react';
import {
  Clock,
  Filter,
  Calendar,
  MessageSquare,
  FileCheck,
  HardDrive,
  ShieldAlert,
  RefreshCw,
  Search,
  ArrowUpDown,
  PlusCircle,
  X,
  Cpu,
  Share2,
  CheckCircle,
  AlertTriangle,
  Info,
  Tag,
  User,
  Layers,
  ChevronRight,
  Database
} from 'lucide-react';
import toast from 'react-hot-toast';
import { api } from '../services/api';
import PageHeader from '../components/PageHeader';
import Badge from '../components/Badge';
import LoadingSpinner from '../components/LoadingSpinner';
import EmptyState from '../components/EmptyState';

const CATEGORIES = [
  { id: 'ALL', label: 'All Events', icon: Layers, color: 'text-gray-300', bg: 'bg-navy-800' },
  { id: 'evidence_management', label: 'Evidence Management', icon: HardDrive, color: 'text-purple-400', bg: 'bg-purple-950/40 border-purple-800/50' },
  { id: 'file_recovery', label: 'File Recovery', icon: FileCheck, color: 'text-emerald-400', bg: 'bg-emerald-950/40 border-emerald-800/50' },
  { id: 'artifact_extraction', label: 'Artifact Extraction', icon: MessageSquare, color: 'text-cyan-400', bg: 'bg-cyan-950/40 border-cyan-800/50' },
  { id: 'ai_classification', label: 'AI Classification', icon: Cpu, color: 'text-amber-400', bg: 'bg-amber-950/40 border-amber-800/50' },
  { id: 'evidence_correlation', label: 'Correlation Graph', icon: Share2, color: 'text-indigo-400', bg: 'bg-indigo-950/40 border-indigo-800/50' },
  { id: 'analyst_activity', label: 'Analyst Notes', icon: User, color: 'text-blue-400', bg: 'bg-blue-950/40 border-blue-800/50' },
];

export default function InvestigationTimeline() {
  const [investigations, setInvestigations] = useState([]);
  const [selectedInv, setSelectedInv] = useState('');
  const [events, setEvents] = useState([]);
  const [summary, setSummary] = useState(null);
  const [categoryCounts, setCategoryCounts] = useState({});
  const [loading, setLoading] = useState(false);

  // Filters
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [platformFilter, setPlatformFilter] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [sortOrder, setSortOrder] = useState('asc'); // 'asc' or 'desc'

  // Inspector Modal
  const [inspectEvent, setInspectEvent] = useState(null);

  // Manual Event Creation Modal
  const [showAddModal, setShowAddModal] = useState(false);
  const [newEventDesc, setNewEventDesc] = useState('');
  const [newEventTitle, setNewEventTitle] = useState('');
  const [newEventCategory, setNewEventCategory] = useState('analyst_activity');
  const [newEventType, setNewEventType] = useState('analyst_note');
  const [newEventActor, setNewEventActor] = useState('Senior Investigator');
  const [submittingNote, setSubmittingNote] = useState(false);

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
      console.error('Error loading investigations:', err);
    }
  };

  useEffect(() => {
    if (selectedInv) {
      loadTimelineEvents(selectedInv);
    }
  }, [selectedInv, categoryFilter, platformFilter, sortOrder, startDate, endDate]);

  const loadTimelineEvents = async (invId) => {
    if (!invId) return;
    try {
      setLoading(true);
      const params = {
        investigation_id: invId,
        sort: sortOrder,
      };
      if (categoryFilter !== 'ALL') params.category = categoryFilter;
      if (platformFilter !== 'ALL') params.platform = platformFilter;
      if (startDate) params.start_date = startDate;
      if (endDate) params.end_date = endDate;

      const res = await api.timeline.getAll(params);
      const list = res.data?.events || res.data?.timeline_events || res.events || res.timeline_events || (Array.isArray(res.data) ? res.data : []);
      setEvents(list);
      setSummary(res.summary || null);
      setCategoryCounts(res.data?.categories || res.summary?.category_counts || {});
    } catch (err) {
      console.error('Error loading timeline events:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateAnalystEvent = async (e) => {
    e.preventDefault();
    if (!newEventDesc.trim()) {
      toast.error('Event description is required.');
      return;
    }
    try {
      setSubmittingNote(true);
      await api.timeline.createEvent({
        investigation_id: selectedInv,
        event_description: newEventDesc.trim(),
        title: newEventTitle.trim() || 'Analyst Activity Logged',
        category: newEventCategory,
        event_type: newEventType,
        actor: newEventActor.trim() || 'Investigator',
        platform: 'analyst_console',
        timestamp: new Date().toISOString(),
      });
      toast.success('Investigation timeline entry recorded.');
      setNewEventDesc('');
      setNewEventTitle('');
      setShowAddModal(false);
      loadTimelineEvents(selectedInv);
    } catch (err) {
      console.error(err);
      toast.error('Failed to create timeline event.');
    } finally {
      setSubmittingNote(false);
    }
  };

  const getEventIcon = (ev) => {
    const cat = ev.category || ev.event_category || '';
    const t = (ev.event_type || '').toLowerCase();
    switch (cat) {
      case 'evidence_management':
        return <HardDrive className="w-4 h-4 text-purple-400" />;
      case 'file_recovery':
        return <FileCheck className="w-4 h-4 text-emerald-400" />;
      case 'artifact_extraction':
        return <MessageSquare className="w-4 h-4 text-cyan-400" />;
      case 'ai_classification':
        return <Cpu className="w-4 h-4 text-amber-400" />;
      case 'evidence_correlation':
        return <Share2 className="w-4 h-4 text-indigo-400" />;
      case 'analyst_activity':
        return <User className="w-4 h-4 text-blue-400" />;
      default:
        if (t.includes('message')) return <MessageSquare className="w-4 h-4 text-cyan-400" />;
        if (t.includes('recovery') || t.includes('carv')) return <FileCheck className="w-4 h-4 text-emerald-400" />;
        return <Clock className="w-4 h-4 text-blue-400" />;
    }
  };

  const getCategoryBadgeClass = (cat) => {
    switch (cat) {
      case 'evidence_management':
        return 'bg-purple-900/50 text-purple-300 border-purple-700/60';
      case 'file_recovery':
        return 'bg-emerald-900/50 text-emerald-300 border-emerald-700/60';
      case 'artifact_extraction':
        return 'bg-cyan-900/50 text-cyan-300 border-cyan-700/60';
      case 'ai_classification':
        return 'bg-amber-900/50 text-amber-300 border-amber-700/60';
      case 'evidence_correlation':
        return 'bg-indigo-900/50 text-indigo-300 border-indigo-700/60';
      case 'analyst_activity':
        return 'bg-blue-900/50 text-blue-300 border-blue-700/60';
      default:
        return 'bg-gray-800 text-gray-300 border-gray-700';
    }
  };

  // Client-side text filter on description, actor, target, platform
  const filteredEvents = events.filter((ev) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    const desc = (ev.event_description || ev.description || '').toLowerCase();
    const actor = (ev.actor || '').toLowerCase();
    const target = (ev.target || '').toLowerCase();
    const platform = (ev.platform || '').toLowerCase();
    const title = (ev.title || '').toLowerCase();
    const evType = (ev.event_type || '').toLowerCase();
    return (
      desc.includes(q) ||
      actor.includes(q) ||
      target.includes(q) ||
      platform.includes(q) ||
      title.includes(q) ||
      evType.includes(q)
    );
  });

  // Retrieve user preferences for display timezone and date formatting
  const userPreferences = (() => {
    try {
      return JSON.parse(localStorage.getItem('forensic_preferences') || '{}');
    } catch {
      return {};
    }
  })();
  const displayTimezone = userPreferences.timezone || 'UTC';

  const formatEventDate = (ts) => {
    if (!ts) return 'Undated Events';
    try {
      const d = new Date(ts);
      return d.toLocaleDateString(undefined, {
        timeZone: displayTimezone === 'UTC' ? 'UTC' : displayTimezone,
        weekday: 'short',
        year: 'numeric',
        month: 'short',
        day: 'numeric',
      });
    } catch {
      return 'Unknown Date';
    }
  };

  const formatEventTime = (ts) => {
    if (!ts) return { local: 'Unknown', utc: 'N/A' };
    const d = new Date(ts);
    try {
      const local = d.toLocaleTimeString(undefined, {
        timeZone: displayTimezone === 'UTC' ? 'UTC' : displayTimezone,
      });
      const utc = d.toUTCString().slice(17, 25);
      return { local, utc };
    } catch {
      return { local: d.toLocaleTimeString(), utc: d.toUTCString().slice(17, 25) };
    }
  };

  // Group events by date using user's configured display timezone
  const groupedEvents = filteredEvents.reduce((acc, ev) => {
    const dateStr = formatEventDate(ev.timestamp);
    if (!acc[dateStr]) acc[dateStr] = [];
    acc[dateStr].push(ev);
    return acc;
  }, {});

  const selectedInvObj = investigations.find((i) => i.id === selectedInv);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Forensic Investigation Timeline"
        subtitle="Chronological, multi-source event reconstruction combining evidence ingestion, candidate file carving, communication artifacts, AI classifications, and correlation graph insights."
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
              onClick={() => setShowAddModal(true)}
              disabled={!selectedInv}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-cyan-800/80 bg-cyan-950/60 hover:bg-cyan-900/60 text-xs font-mono text-cyan-300 disabled:opacity-50 transition-colors"
            >
              <PlusCircle className="w-3.5 h-3.5" />
              Add Note
            </button>

            <button
              onClick={() => loadTimelineEvents(selectedInv)}
              disabled={!selectedInv || loading}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-gray-700 bg-navy-800 hover:bg-navy-700 text-xs font-mono text-gray-300 disabled:opacity-50 transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Sync
            </button>
          </div>
        }
      />

      {/* Case Header Details & KPI Metrics Bar */}
      {selectedInvObj && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="p-3 rounded-xl border border-gray-800 bg-[#0d1526] shadow-sm">
            <div className="text-gray-400 font-mono text-[10px] uppercase tracking-wider">Total Events</div>
            <div className="mt-1 text-xl font-bold font-mono text-cyan-400">{events.length}</div>
            <div className="text-[10px] text-gray-500 font-mono truncate">{selectedInvObj.case_number}</div>
          </div>

          <div className="p-3 rounded-xl border border-purple-900/40 bg-purple-950/20 shadow-sm">
            <div className="text-purple-300 font-mono text-[10px] uppercase tracking-wider">Evidence Ingested</div>
            <div className="mt-1 text-xl font-bold font-mono text-purple-400">
              {categoryCounts['evidence_management'] || 0}
            </div>
            <div className="text-[10px] text-gray-500 font-mono">SHA-256 Hashed</div>
          </div>

          <div className="p-3 rounded-xl border border-emerald-900/40 bg-emerald-950/20 shadow-sm">
            <div className="text-emerald-300 font-mono text-[10px] uppercase tracking-wider">File Carving</div>
            <div className="mt-1 text-xl font-bold font-mono text-emerald-400">
              {categoryCounts['file_recovery'] || 0}
            </div>
            <div className="text-[10px] text-gray-500 font-mono">Signatures Detected</div>
          </div>

          <div className="p-3 rounded-xl border border-cyan-900/40 bg-cyan-950/20 shadow-sm">
            <div className="text-cyan-300 font-mono text-[10px] uppercase tracking-wider">Chat Artifacts</div>
            <div className="mt-1 text-xl font-bold font-mono text-cyan-400">
              {categoryCounts['artifact_extraction'] || 0}
            </div>
            <div className="text-[10px] text-gray-500 font-mono">Messaging Logs</div>
          </div>

          <div className="p-3 rounded-xl border border-amber-900/40 bg-amber-950/20 shadow-sm">
            <div className="text-amber-300 font-mono text-[10px] uppercase tracking-wider">AI Classification</div>
            <div className="mt-1 text-xl font-bold font-mono text-amber-400">
              {categoryCounts['ai_classification'] || 0}
            </div>
            <div className="text-[10px] text-gray-500 font-mono">Inference Results</div>
          </div>

          <div className="p-3 rounded-xl border border-indigo-900/40 bg-indigo-950/20 shadow-sm">
            <div className="text-indigo-300 font-mono text-[10px] uppercase tracking-wider">Correlations</div>
            <div className="mt-1 text-xl font-bold font-mono text-indigo-400">
              {categoryCounts['evidence_correlation'] || 0}
            </div>
            <div className="text-[10px] text-gray-500 font-mono">Cross-Entity Links</div>
          </div>
        </div>
      )}

      {/* Category Filter Chips */}
      <div className="flex flex-wrap items-center gap-2 p-2 bg-[#0b1222] border border-gray-800 rounded-xl">
        <span className="text-xs font-mono text-gray-400 px-2 flex items-center gap-1">
          <Filter className="w-3 h-3 text-cyan-400" /> Filter Category:
        </span>
        {CATEGORIES.map((cat) => {
          const Icon = cat.icon;
          const isActive = categoryFilter === cat.id;
          const count = cat.id === 'ALL' ? events.length : categoryCounts[cat.id] || 0;
          return (
            <button
              key={cat.id}
              onClick={() => setCategoryFilter(cat.id)}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-mono transition-all border ${
                isActive
                  ? 'bg-cyan-950 border-cyan-500 text-cyan-200 shadow-sm'
                  : 'bg-navy-950/60 border-gray-800 text-gray-400 hover:text-gray-200 hover:border-gray-700'
              }`}
            >
              <Icon className={`w-3.5 h-3.5 ${isActive ? 'text-cyan-400' : cat.color}`} />
              <span>{cat.label}</span>
              <span className="ml-1 text-[10px] px-1.5 py-0.2 rounded-full bg-navy-900 border border-gray-800 text-gray-400">
                {count}
              </span>
            </button>
          );
        })}
      </div>

      {/* Filter and Control Toolbar */}
      <div className="p-4 rounded-xl border border-gray-800 bg-[#0d1526] shadow-xl flex flex-wrap items-center justify-between gap-4 font-mono text-xs">
        <div className="flex flex-wrap items-center gap-3">
          {/* Platform Filter */}
          <div className="flex items-center gap-2">
            <span className="text-gray-400">Source Platform:</span>
            <select
              value={platformFilter}
              onChange={(e) => setPlatformFilter(e.target.value)}
              className="bg-navy-950 border border-gray-800 rounded px-2.5 py-1 text-gray-200 focus:border-cyan-500 focus:outline-none"
            >
              <option value="ALL">All Platforms</option>
              <option value="telegram">Telegram</option>
              <option value="whatsapp">WhatsApp</option>
              <option value="signal">Signal</option>
              <option value="sqlite">SQLite Database</option>
              <option value="carver">Carver / Signature</option>
              <option value="ai_inference">AI Inference</option>
              <option value="forensic_engine">Correlation Engine</option>
              <option value="analyst_console">Analyst Console</option>
            </select>
          </div>

          {/* Date Range Filters */}
          <div className="flex items-center gap-2">
            <span className="text-gray-400">From:</span>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="bg-navy-950 border border-gray-800 rounded px-2 py-0.5 text-gray-200 text-xs focus:border-cyan-500 focus:outline-none"
            />
            <span className="text-gray-400">To:</span>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="bg-navy-950 border border-gray-800 rounded px-2 py-0.5 text-gray-200 text-xs focus:border-cyan-500 focus:outline-none"
            />
            {(startDate || endDate) && (
              <button
                onClick={() => {
                  setStartDate('');
                  setEndDate('');
                }}
                className="text-rose-400 hover:text-rose-300 ml-1"
                title="Clear date range"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}
          </div>

          {/* Chronological Sorting */}
          <button
            onClick={() => setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc')}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded border border-gray-800 bg-navy-950 text-gray-300 hover:border-gray-700"
            title="Toggle chronological sort order"
          >
            <ArrowUpDown className="w-3 h-3 text-cyan-400" />
            <span>{sortOrder === 'asc' ? 'Oldest First (Asc)' : 'Newest First (Desc)'}</span>
          </button>
        </div>

        {/* Real-time search query */}
        <div className="relative w-full sm:w-64">
          <Search className="w-3.5 h-3.5 text-gray-500 absolute left-2.5 top-2.5" />
          <input
            type="text"
            placeholder="Search events, actors, hashes..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="bg-navy-950 border border-gray-800 rounded pl-8 pr-3 py-1.5 text-gray-200 w-full focus:border-cyan-500 focus:outline-none placeholder-gray-600"
          />
          {searchQuery && (
            <button
              onClick={() => setSearchQuery('')}
              className="absolute right-2.5 top-2 text-gray-400 hover:text-gray-200"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Main Timeline View */}
      {loading ? (
        <LoadingSpinner message="Reconstructing forensic investigation timeline..." />
      ) : Object.keys(groupedEvents).length === 0 ? (
        <EmptyState
          icon={Clock}
          title="No timeline events located"
          description={
            selectedInv
              ? 'No events match the selected filters. Ingest evidence, run artifact extraction, or carve files to generate forensic timeline milestones.'
              : 'Please select an investigation from the header dropdown above.'
          }
        />
      ) : (
        <div className="space-y-8 relative before:absolute before:inset-0 before:left-5 sm:before:left-7 before:w-0.5 before:bg-gray-800">
          {Object.entries(groupedEvents).map(([dateLabel, dateEvents], dIdx) => (
            <div key={dIdx} className="space-y-4">
              {/* Date Header Badge */}
              <div className="relative flex items-center gap-3">
                <div className="w-10 sm:w-14 flex items-center justify-center flex-shrink-0 z-10">
                  <div className="p-2 rounded-full bg-cyan-950 border border-cyan-500/60 text-cyan-400 shadow-md">
                    <Calendar className="w-4 h-4" />
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs uppercase tracking-wider text-cyan-300 bg-navy-900 border border-cyan-900/60 px-3 py-1 rounded-full shadow">
                    {dateLabel}
                  </span>
                  <span className="text-[11px] font-mono text-gray-500">
                    ({dateEvents.length} {dateEvents.length === 1 ? 'event' : 'events'})
                  </span>
                </div>
              </div>

              {/* Event Cards under this date */}
              <div className="space-y-3 ml-10 sm:ml-14">
                {dateEvents.map((ev, eIdx) => {
                  const cat = ev.category || ev.event_category || 'evidence_management';
                  const title = ev.title || (ev.event_type || 'Forensic Event').replace(/_/g, ' ').toUpperCase();
                  const timeFormatted = formatEventTime(ev.timestamp);
                  const status = ev.status || 'success';

                  return (
                    <div
                      key={ev.id || eIdx}
                      className="rounded-xl border border-gray-800 bg-[#0d1526] hover:border-gray-700/80 transition-all shadow-md p-4 group cursor-pointer"
                      onClick={() => setInspectEvent(ev)}
                    >
                      {/* Top Header Row */}
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-gray-800/80 pb-2 mb-2 font-mono text-xs">
                        <div className="flex items-center gap-2">
                          {getEventIcon(ev)}
                          <span className="font-bold text-gray-200">{title}</span>
                          <span className="text-gray-600">|</span>
                          <span className={`text-[10px] px-2 py-0.5 rounded border ${getCategoryBadgeClass(cat)}`}>
                            {cat.replace(/_/g, ' ').toUpperCase()}
                          </span>
                          {ev.platform && (
                            <span className="text-gray-400 text-[11px]">[{ev.platform}]</span>
                          )}
                        </div>

                        <div className="flex items-center gap-2">
                          <span
                            className="text-gray-300 font-mono text-xs"
                            title={`Timezone (${displayTimezone}): ${timeFormatted.local}\nUTC: ${timeFormatted.utc}`}
                          >
                            {timeFormatted.local}
                          </span>
                          <span className="text-[10px] text-gray-500 font-mono">({displayTimezone})</span>
                          <span className="text-[10px] text-gray-500 font-mono">UTC: {timeFormatted.utc}</span>
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              setInspectEvent(ev);
                            }}
                            className="text-gray-400 hover:text-cyan-400 p-1 rounded hover:bg-navy-800"
                            title="Inspect forensic metadata"
                          >
                            <ChevronRight className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>

                      {/* Main Event Description */}
                      <p className="text-sm text-gray-300 font-sans leading-relaxed">
                        {ev.event_description || ev.description || 'Recorded forensic event milestone.'}
                      </p>

                      {/* Actors / Targets & Evidence Reference Bar */}
                      <div className="mt-3 pt-2 border-t border-gray-800/40 flex flex-wrap items-center justify-between gap-3 text-xs font-mono text-gray-400">
                        <div className="flex flex-wrap items-center gap-4">
                          {ev.actor && (
                            <span className="flex items-center gap-1 text-gray-400">
                              <span className="text-gray-500">Actor:</span>
                              <strong className="text-gray-200 font-semibold">{ev.actor}</strong>
                            </span>
                          )}
                          {ev.target && (
                            <span className="flex items-center gap-1 text-gray-400">
                              <span className="text-gray-500">Target:</span>
                              <strong className="text-gray-200 font-semibold">{ev.target}</strong>
                            </span>
                          )}
                          {ev.evidence_id && (
                            <span className="flex items-center gap-1 text-gray-500">
                              <HardDrive className="w-3 h-3 text-purple-400" />
                              <span>Evidence: {ev.evidence_id.slice(0, 8)}...</span>
                            </span>
                          )}
                        </div>

                        {ev.recorded_at && (
                          <span className="text-[10px] text-gray-500 font-mono">
                            Recorded: {new Date(ev.recorded_at).toLocaleTimeString()}
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Forensic Event Inspector Modal */}
      {inspectEvent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
          <div className="bg-[#0c1424] border border-gray-700 rounded-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto shadow-2xl p-6 font-mono">
            <div className="flex items-center justify-between pb-3 border-b border-gray-800">
              <div className="flex items-center gap-2">
                {getEventIcon(inspectEvent)}
                <h3 className="text-base font-bold text-gray-100">
                  {inspectEvent.title || 'Timeline Event Inspector'}
                </h3>
              </div>
              <button
                onClick={() => setInspectEvent(null)}
                className="text-gray-400 hover:text-gray-100 p-1 rounded-lg hover:bg-navy-800"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="mt-4 space-y-4 text-xs">
              {/* Primary Info Table */}
              <div className="grid grid-cols-2 gap-3 p-3 rounded-xl bg-navy-950 border border-gray-800">
                <div>
                  <span className="text-gray-500">Event ID:</span>
                  <div className="text-gray-200 font-mono truncate">{inspectEvent.id}</div>
                </div>
                <div>
                  <span className="text-gray-500">Category:</span>
                  <div className="text-cyan-400 font-bold">
                    {(inspectEvent.category || inspectEvent.event_category || 'N/A').toUpperCase()}
                  </div>
                </div>
                <div>
                  <span className="text-gray-500">Event Type:</span>
                  <div className="text-gray-200">{inspectEvent.event_type || 'N/A'}</div>
                </div>
                <div>
                  <span className="text-gray-500">Platform:</span>
                  <div className="text-gray-200">{inspectEvent.platform || 'N/A'}</div>
                </div>
                <div>
                  <span className="text-gray-500">Actor / Initiator:</span>
                  <div className="text-gray-200">{inspectEvent.actor || 'System'}</div>
                </div>
                <div>
                  <span className="text-gray-500">Target Entity:</span>
                  <div className="text-gray-200">{inspectEvent.target || 'N/A'}</div>
                </div>
              </div>

              {/* Timestamp Comparison */}
              <div className="p-3 rounded-xl bg-navy-950 border border-gray-800 space-y-2">
                <div className="font-semibold text-gray-300 flex items-center gap-1.5">
                  <Clock className="w-3.5 h-3.5 text-cyan-400" />
                  <span>Dual Timestamp Provenance</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
                  <div className="p-2 rounded bg-navy-900 border border-gray-800">
                    <span className="text-cyan-400 font-bold">Original Event Timestamp:</span>
                    <div className="text-gray-200 mt-0.5">
                      {inspectEvent.timestamp ? new Date(inspectEvent.timestamp).toUTCString() : 'N/A'}
                    </div>
                    <div className="text-gray-400 text-[10px]">
                      {displayTimezone}: {inspectEvent.timestamp ? new Date(inspectEvent.timestamp).toLocaleString(undefined, { timeZone: displayTimezone === 'UTC' ? 'UTC' : displayTimezone }) : 'N/A'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-navy-900 border border-gray-800">
                    <span className="text-purple-400 font-bold">System Recorded Timestamp:</span>
                    <div className="text-gray-200 mt-0.5">
                      {inspectEvent.recorded_at ? new Date(inspectEvent.recorded_at).toUTCString() : 'N/A'}
                    </div>
                    <div className="text-gray-400 text-[10px]">
                      {displayTimezone}: {inspectEvent.recorded_at ? new Date(inspectEvent.recorded_at).toLocaleString(undefined, { timeZone: displayTimezone === 'UTC' ? 'UTC' : displayTimezone }) : 'N/A'}
                    </div>
                  </div>
                </div>
              </div>

              {/* Event Description */}
              <div className="p-3 rounded-xl bg-navy-950 border border-gray-800">
                <span className="text-gray-500">Description:</span>
                <p className="mt-1 text-gray-200 font-sans text-sm leading-relaxed">
                  {inspectEvent.event_description || inspectEvent.description || 'No description recorded.'}
                </p>
              </div>

              {/* Complete Metadata JSON Tree */}
              <div className="p-3 rounded-xl bg-navy-950 border border-gray-800">
                <span className="text-gray-500 flex items-center gap-1">
                  <Database className="w-3 h-3 text-cyan-400" /> Parsed Metadata Payload:
                </span>
                <pre className="mt-2 p-3 rounded-lg bg-[#070c18] border border-gray-800/80 text-emerald-400 text-xs overflow-x-auto max-h-48 leading-relaxed font-mono">
                  {JSON.stringify(inspectEvent.metadata || {}, null, 2)}
                </pre>
              </div>
            </div>

            <div className="mt-5 flex justify-end">
              <button
                onClick={() => setInspectEvent(null)}
                className="px-4 py-1.5 rounded-lg border border-gray-700 bg-navy-800 hover:bg-navy-700 text-gray-200 text-xs font-mono"
              >
                Close Inspector
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Manual Analyst Event Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
          <div className="bg-[#0c1424] border border-gray-700 rounded-2xl w-full max-w-lg shadow-2xl p-6 font-mono">
            <div className="flex items-center justify-between pb-3 border-b border-gray-800">
              <div className="flex items-center gap-2">
                <PlusCircle className="w-5 h-5 text-cyan-400" />
                <h3 className="text-base font-bold text-gray-100">Log Manual Analyst Activity</h3>
              </div>
              <button
                onClick={() => setShowAddModal(false)}
                className="text-gray-400 hover:text-gray-100 p-1 rounded-lg hover:bg-navy-800"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleCreateAnalystEvent} className="mt-4 space-y-4 text-xs">
              <div>
                <label className="block text-gray-400 mb-1">Event Title:</label>
                <input
                  type="text"
                  placeholder="e.g., Preliminary Evidence Review Completed"
                  value={newEventTitle}
                  onChange={(e) => setNewEventTitle(e.target.value)}
                  className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3 py-2 text-gray-200 focus:border-cyan-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-gray-400 mb-1">Actor / Investigator:</label>
                <input
                  type="text"
                  placeholder="e.g., Senior Investigator"
                  value={newEventActor}
                  onChange={(e) => setNewEventActor(e.target.value)}
                  className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3 py-2 text-gray-200 focus:border-cyan-500 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-gray-400 mb-1">Category:</label>
                  <select
                    value={newEventCategory}
                    onChange={(e) => setNewEventCategory(e.target.value)}
                    className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3 py-2 text-gray-200 focus:border-cyan-500 focus:outline-none"
                  >
                    <option value="analyst_activity">Analyst Activities</option>
                    <option value="evidence_management">Evidence Management</option>
                    <option value="file_recovery">File Recovery</option>
                    <option value="artifact_extraction">Artifact Extraction</option>
                    <option value="ai_classification">AI Classification</option>
                    <option value="evidence_correlation">Evidence Correlation</option>
                  </select>
                </div>

                <div>
                  <label className="block text-gray-400 mb-1">Event Type Identifier:</label>
                  <input
                    type="text"
                    placeholder="e.g., analyst_note"
                    value={newEventType}
                    onChange={(e) => setNewEventType(e.target.value)}
                    className="w-full bg-navy-950 border border-gray-800 rounded-lg px-3 py-2 text-gray-200 focus:border-cyan-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-gray-400 mb-1">
                  Investigation Note / Finding Description <span className="text-rose-400">*</span>:
                </label>
                <textarea
                  rows={4}
                  required
                  placeholder="Document specific forensic observations, chain-of-custody transfer, interview findings, or cross-evidence correlation notes..."
                  value={newEventDesc}
                  onChange={(e) => setNewEventDesc(e.target.value)}
                  className="w-full bg-navy-950 border border-gray-800 rounded-lg p-3 text-gray-200 focus:border-cyan-500 focus:outline-none placeholder-gray-600 font-sans text-sm"
                />
              </div>

              <div className="flex justify-end gap-3 pt-3 border-t border-gray-800">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 rounded-lg border border-gray-700 bg-navy-900 text-gray-300 hover:bg-navy-800 font-mono text-xs"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingNote}
                  className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-mono text-xs font-bold disabled:opacity-50"
                >
                  {submittingNote ? 'Saving...' : 'Record to Timeline'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
