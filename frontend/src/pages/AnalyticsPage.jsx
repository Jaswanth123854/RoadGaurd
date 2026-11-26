import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  BarChart3,
  Download,
  Loader2,
  ScanSearch,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { downloadSummaryPdf, fetchAnalytics } from '../services/api';

export default function AnalyticsPage() {
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetchAnalytics()
      .then((data) => {
        if (active) {
          setAnalytics(data);
          setError('');
        }
      })
      .catch((err) => {
        if (active) setError(err?.response?.data?.detail || 'Failed to load analytics.');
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
        <p className="text-sm font-medium">Calculating database analytics...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-red-800">{error}</div>
    );
  }

  const hasData = analytics.total_inspections > 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-bold text-slate-900">
            Highway Pavement Damage Analytics
          </h3>
          <p className="text-xs text-slate-500">
            Aggregated metrics computed dynamically from stored SQLite inspection records
          </p>
        </div>
        {hasData && (
          <button
            type="button"
            onClick={() => downloadSummaryPdf()}
            className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2 text-xs sm:text-sm font-semibold text-white hover:bg-slate-800 transition"
          >
            <Download className="h-4 w-4" />
            Download Summary PDF
          </button>
        )}
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">Total Inspections</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">{analytics.total_inspections}</p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">Total Detections</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">{analytics.total_detections}</p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">Avg Detections / Image</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {analytics.avg_detections_per_inspection}
          </p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">High Severity Share</p>
          <p className="mt-2 text-2xl font-bold text-red-600">
            {analytics.high_severity_percentage}%
          </p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">Top Damage Class</p>
          <p className="mt-2 text-lg font-bold text-slate-900 truncate">
            {analytics.most_frequent_damage || 'N/A'}
          </p>
          {analytics.most_frequent_damage_class && (
            <p className="text-xs text-slate-500">Code: {analytics.most_frequent_damage_class}</p>
          )}
        </div>
      </div>

      {!hasData ? (
        <div className="card-surface p-12 text-center">
          <BarChart3 className="h-12 w-12 text-slate-300 mx-auto" />
          <h4 className="mt-3 text-base font-bold text-slate-900">No Analytics Data Available</h4>
          <p className="mt-1 text-sm text-slate-500 max-w-md mx-auto">
            Run one or more road damage inspections to populate category charts, severity trends,
            and inspection timelines.
          </p>
          <Link
            to="/detect"
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
          >
            <ScanSearch className="h-4 w-4" /> Analyze Road Image
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Chart 1: Bar chart showing damage categories */}
          <div className="card-surface p-5">
            <h4 className="text-sm font-bold text-slate-900">Chart 1: Damage Categories</h4>
            <p className="text-xs text-slate-500 mb-4">Total detected damage count per RDD category</p>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.category_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="damage_class" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip formatter={(val, _, p) => [val, p.payload.damage_name]} />
                  <Bar dataKey="count" name="Detections" radius={[8, 8, 0, 0]}>
                    {analytics.category_distribution.map((entry) => (
                      <Cell key={entry.damage_class} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Chart 2: Pie chart showing severity distribution */}
          <div className="card-surface p-5">
            <h4 className="text-sm font-bold text-slate-900">Chart 2: Severity Distribution</h4>
            <p className="text-xs text-slate-500 mb-4">Breakdown of detected regions by severity tier</p>
            <div className="h-72">
              {analytics.total_detections === 0 ? (
                <div className="h-full flex items-center justify-center text-xs text-slate-400">
                  No damage detections to display
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={analytics.severity_distribution.filter((s) => s.count > 0)}
                      dataKey="count"
                      nameKey="severity"
                      cx="50%"
                      cy="50%"
                      outerRadius={95}
                      label={({ severity, percentage }) => `${severity} (${percentage}%)`}
                    >
                      {analytics.severity_distribution
                        .filter((s) => s.count > 0)
                        .map((entry) => (
                          <Cell key={entry.severity} fill={entry.color} />
                        ))}
                    </Pie>
                    <Tooltip />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          {/* Chart 3: Line chart showing inspections over time */}
          <div className="card-surface p-5">
            <h4 className="text-sm font-bold text-slate-900">Chart 3: Inspections Over Time</h4>
            <p className="text-xs text-slate-500 mb-4">
              Daily trend of inspections, total detections, and high-severity inspections
            </p>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={analytics.inspections_over_time}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="inspections"
                    name="Inspections"
                    stroke="#2563EB"
                    strokeWidth={2.5}
                    dot={{ r: 4 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="detections"
                    name="Detections"
                    stroke="#F97316"
                    strokeWidth={2.5}
                    dot={{ r: 4 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="high_severity"
                    name="High Severity"
                    stroke="#EF4444"
                    strokeWidth={2}
                    dot={{ r: 3 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Chart 4: Damage type frequency & average severity */}
          <div className="card-surface p-5">
            <h4 className="text-sm font-bold text-slate-900">
              Chart 4: Damage Type Frequency &amp; Avg Severity
            </h4>
            <p className="text-xs text-slate-500 mb-4">
              Horizontal frequency comparison with mean preliminary severity score
            </p>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={analytics.category_distribution}
                  layout="vertical"
                  margin={{ left: 20, right: 20 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12 }} />
                  <YAxis dataKey="damage_name" type="category" width={125} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="count" name="Frequency" fill="#2563EB" radius={[0, 6, 6, 0]} />
                  <Bar dataKey="avg_severity" name="Avg Severity (0-100)" fill="#F97316" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
