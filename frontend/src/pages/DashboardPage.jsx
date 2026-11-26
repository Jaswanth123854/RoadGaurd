import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertOctagon,
  ArrowRight,
  BarChart3,
  Bot,
  CheckCircle2,
  ClipboardList,
  Download,
  Eye,
  Gauge,
  History,
  Layers,
  Loader2,
  MapPin,
  Route,
  ScanSearch,
  ShieldCheck,
  Upload,
  Video,
  Wrench,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import ConditionBadge from '../components/ConditionBadge';
import LeafletMap from '../components/LeafletMap';
import ModelStatusBanner from '../components/ModelStatusBanner';
import PriorityBadge from '../components/PriorityBadge';
import SeverityBadge from '../components/SeverityBadge';
import {
  downloadSummaryPdf,
  fetchAnalytics,
  fetchMapData,
  fetchPriorityRanking,
  resolveMediaUrl,
} from '../services/api';
import { formatDateTime } from '../utils/formatters';

export default function DashboardPage({ health }) {
  const [analytics, setAnalytics] = useState(null);
  const [mapData, setMapData] = useState(null);
  const [priorityData, setPriorityData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [downloadingSummary, setDownloadingSummary] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all([
      fetchAnalytics(),
      fetchMapData().catch(() => ({ markers: [], total_geotagged: 0 })),
      fetchPriorityRanking().catch(() => ({ items: [] })),
    ])
      .then(([analyticsRes, mapRes, prioRes]) => {
        if (!active) return;
        setAnalytics(analyticsRes);
        setMapData(mapRes);
        setPriorityData(prioRes);
        setError('');
      })
      .catch((err) => {
        if (active) setError(err?.response?.data?.detail || 'Failed to load dashboard metrics.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-slate-500">
        <Loader2 className="h-8 w-8 animate-spin text-blue-600 mb-3" />
        <p className="text-sm font-medium">Loading highway inspection command center...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-red-800">
        <p className="font-semibold">Unable to load dashboard</p>
        <p className="text-sm mt-1">{error}</p>
      </div>
    );
  }

  const hasData = analytics.total_inspections > 0;
  const condScore = analytics.avg_condition_score ?? 100;
  const condCategory =
    condScore >= 80 ? 'GOOD' : condScore >= 60 ? 'FAIR' : condScore >= 40 ? 'POOR' : 'CRITICAL';

  const primaryStats = [
    {
      label: 'Total Inspections',
      value: analytics.total_inspections,
      icon: ClipboardList,
      color: 'text-blue-600 bg-blue-50',
      sub: `${analytics.total_video_inspections} video • ${analytics.geotagged_inspections} GPS`,
    },
    {
      label: 'Total Detections',
      value: analytics.total_detections,
      icon: Layers,
      color: 'text-indigo-600 bg-indigo-50',
      sub: `Avg ${analytics.avg_detections_per_inspection} per image`,
    },
    {
      label: 'High Severity',
      value: analytics.high_severity_count,
      icon: AlertOctagon,
      color: 'text-red-600 bg-red-50',
      sub: `${analytics.high_severity_percentage}% of detections`,
    },
    {
      label: 'Est. Road Condition',
      value: `${condScore}/100`,
      icon: Gauge,
      color: 'text-emerald-600 bg-emerald-50',
      sub: `Network rating: ${condCategory}`,
    },
    {
      label: 'Repair Tasks',
      value: `${analytics.pending_tasks_count + analytics.in_progress_tasks_count}`,
      icon: Wrench,
      color: 'text-orange-600 bg-orange-50',
      sub: `${analytics.completed_tasks_count} completed • ${analytics.total_segments} segments`,
    },
  ];

  return (
    <div className="space-y-6">
      <ModelStatusBanner health={health} />

      {/* Action Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 card-surface p-4 sm:p-5">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Quick Highway Operations</h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Run image/video detections, view GPS damage map, manage repair tasks, or query AI Assistant.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            to="/detect"
            className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
          >
            <Upload className="h-3.5 w-3.5" /> Image Detect
          </Link>
          <Link
            to="/video"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Video className="h-3.5 w-3.5" /> Video Inspect
          </Link>
          <Link
            to="/map"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <MapPin className="h-3.5 w-3.5" /> GPS Map
          </Link>
          <Link
            to="/assistant"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Bot className="h-3.5 w-3.5" /> AI Assistant
          </Link>
          {hasData && (
            <button
              type="button"
              onClick={async () => {
                setDownloadingSummary(true);
                try {
                  await downloadSummaryPdf();
                } finally {
                  setDownloadingSummary(false);
                }
              }}
              disabled={downloadingSummary}
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <Download className="h-3.5 w-3.5" />
              {downloadingSummary ? 'Generating...' : 'Summary PDF'}
            </button>
          )}
        </div>
      </div>

      {/* Primary KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {primaryStats.map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.label} className="card-surface p-4 sm:p-5 flex flex-col justify-between">
              <div className="flex items-start justify-between gap-3">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  {item.label}
                </p>
                <div className={`rounded-xl p-2 ${item.color}`}>
                  <Icon className="h-4.5 w-4.5" />
                </div>
              </div>
              <div className="mt-3">
                <p className="text-2xl font-bold text-slate-900">{item.value}</p>
                <p className="text-[11px] text-slate-500 mt-1">{item.sub}</p>
              </div>
            </div>
          );
        })}
      </div>

      {/* Priority & Task Overview Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="card-surface p-3.5 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-600">Critical Priority</span>
          <span className="text-lg font-bold text-red-600">{analytics.critical_priority_count}</span>
        </div>
        <div className="card-surface p-3.5 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-600">High Priority</span>
          <span className="text-lg font-bold text-orange-600">{analytics.high_priority_count}</span>
        </div>
        <div className="card-surface p-3.5 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-600">Pending Tasks</span>
          <span className="text-lg font-bold text-amber-600">{analytics.pending_tasks_count}</span>
        </div>
        <div className="card-surface p-3.5 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-600">Completed Repairs</span>
          <span className="text-lg font-bold text-emerald-600">{analytics.completed_tasks_count}</span>
        </div>
      </div>

      {!hasData ? (
        <div className="card-surface p-10 text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
            <ScanSearch className="h-7 w-7" />
          </div>
          <h3 className="mt-4 text-lg font-bold text-slate-900">No Highway Inspections Yet</h3>
          <p className="mt-1.5 max-w-md mx-auto text-sm text-slate-500">
            Upload your first road image or inspection video to compute severity, Road Condition
            Index, repair priority, and map markers.
          </p>
          <Link
            to="/detect"
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
          >
            Start First Inspection <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      ) : (
        <>
          {/* Charts Row 1 */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="card-surface p-5 lg:col-span-2">
              <h3 className="text-sm font-bold text-slate-900">Road Damage Category Distribution</h3>
              <p className="text-xs text-slate-500 mb-4">Detected regions grouped by RDD class</p>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.category_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="damage_class" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip formatter={(val, _, p) => [val, p.payload.damage_name]} />
                    <Bar dataKey="count" radius={[8, 8, 0, 0]}>
                      {analytics.category_distribution.map((entry) => (
                        <Cell key={entry.damage_class} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card-surface p-5">
              <h3 className="text-sm font-bold text-slate-900">Severity Distribution</h3>
              <p className="text-xs text-slate-500 mb-3">LOW / MEDIUM / HIGH region share</p>
              <div className="h-48">
                {analytics.total_detections === 0 ? (
                  <div className="h-full flex items-center justify-center text-xs text-slate-400">
                    No detections recorded
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={analytics.severity_distribution.filter((s) => s.count > 0)}
                        dataKey="count"
                        nameKey="severity"
                        innerRadius={44}
                        outerRadius={70}
                        paddingAngle={4}
                      >
                        {analytics.severity_distribution
                          .filter((s) => s.count > 0)
                          .map((entry) => (
                            <Cell key={entry.severity} fill={entry.color} />
                          ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                )}
              </div>
              <div className="grid grid-cols-3 gap-2 mt-2 text-center">
                {analytics.severity_distribution.map((item) => (
                  <div key={item.severity} className="rounded-xl bg-slate-50 p-2">
                    <p className="text-[11px] font-semibold text-slate-500">{item.severity}</p>
                    <p className="text-sm font-bold text-slate-900">{item.count}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* GPS Map Preview & Top Repair Priorities */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="card-surface p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                    <MapPin className="h-4 w-4 text-blue-600" /> GPS Damage Map Preview
                  </h3>
                  <p className="text-xs text-slate-500">
                    {mapData?.total_geotagged ?? 0} geotagged inspection(s)
                  </p>
                </div>
                <Link to="/map" className="text-xs font-semibold text-blue-600 hover:underline">
                  Full Map →
                </Link>
              </div>
              <LeafletMap markers={mapData?.markers || []} heightClass="h-64" />
            </div>

            <div className="card-surface p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                    <Route className="h-4 w-4 text-blue-600" /> Top Repair Priorities
                  </h3>
                  <p className="text-xs text-slate-500">Traffic- &amp; severity-ranked inspections</p>
                </div>
                <Link to="/segments" className="text-xs font-semibold text-blue-600 hover:underline">
                  All Rankings →
                </Link>
              </div>
              <div className="space-y-2.5">
                {(priorityData?.items || []).slice(0, 4).map((p) => (
                  <Link
                    key={p.entity_id}
                    to={p.link_path}
                    className="flex items-center justify-between rounded-xl border border-slate-200 p-3 hover:bg-slate-50"
                  >
                    <div className="min-w-0 pr-3">
                      <p className="text-xs font-bold text-slate-900 truncate">
                        #{p.rank} {p.label}
                      </p>
                      <p className="text-[11px] text-slate-500 truncate">{p.traffic_impact_note}</p>
                    </div>
                    <PriorityBadge level={p.priority_level} score={p.priority_score} />
                  </Link>
                ))}
              </div>
            </div>
          </div>

          {/* Inspection Timeline */}
          <div className="card-surface p-5">
            <h3 className="text-sm font-bold text-slate-900 mb-3">Inspection Activity Over Time</h3>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={analytics.inspections_over_time}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="inspections"
                    name="Inspections"
                    stroke="#2563EB"
                    fill="#DBEAFE"
                    strokeWidth={2}
                  />
                  <Area
                    type="monotone"
                    dataKey="detections"
                    name="Detections"
                    stroke="#F97316"
                    fillOpacity={0}
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Recent Inspections */}
          <div className="card-surface overflow-hidden">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200">
              <div>
                <h3 className="text-sm font-bold text-slate-900">Recent Inspections</h3>
                <p className="text-xs text-slate-500">Latest road images analyzed and persisted</p>
              </div>
              <Link
                to="/history"
                className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700"
              >
                View All <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-5 py-3">Inspection</th>
                    <th className="px-4 py-3">Damage Classes</th>
                    <th className="px-4 py-3">Severity</th>
                    <th className="px-4 py-3">Est. Condition</th>
                    <th className="px-4 py-3">Priority</th>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-5 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {analytics.recent_inspections.map((item) => (
                    <tr key={item.id} className="hover:bg-slate-50/70">
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-3">
                          <img
                            src={resolveMediaUrl(item.annotated_image_url)}
                            alt={item.filename}
                            className="h-11 w-16 rounded-lg object-cover border border-slate-200 bg-slate-100 shrink-0"
                          />
                          <div className="min-w-0">
                            <p className="font-semibold text-slate-900 text-xs">{item.id}</p>
                            <p className="text-xs text-slate-500 truncate max-w-[160px]">
                              {item.filename}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        {item.damage_classes.length === 0 ? (
                          <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                            <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" /> None
                          </span>
                        ) : (
                          <div className="flex flex-wrap gap-1">
                            {item.damage_classes.map((cls) => (
                              <span
                                key={cls}
                                className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700"
                              >
                                {cls}
                              </span>
                            ))}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <SeverityBadge
                          severity={item.overall_severity}
                          score={item.overall_severity_score}
                        />
                      </td>
                      <td className="px-4 py-3">
                        <ConditionBadge
                          score={item.condition_score}
                          category={item.condition_category}
                        />
                      </td>
                      <td className="px-4 py-3">
                        <PriorityBadge level={item.priority_level} />
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                        {formatDateTime(item.created_at)}
                      </td>
                      <td className="px-5 py-3 text-right">
                        <Link
                          to={`/inspections/${item.id}`}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                        >
                          <Eye className="h-3.5 w-3.5" /> Details
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
