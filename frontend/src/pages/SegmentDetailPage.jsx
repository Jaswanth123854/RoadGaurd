import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  FileText,
  Loader2,
  Save,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import ConditionBadge from '../components/ConditionBadge';
import PriorityBadge from '../components/PriorityBadge';
import SeverityBadge from '../components/SeverityBadge';
import {
  downloadSegmentPdf,
  fetchSegmentDetail,
  resolveMediaUrl,
  updateSegment,
} from '../services/api';
import { formatDateTime } from '../utils/formatters';

export default function SegmentDetailPage() {
  const { id } = useParams();
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [trafficAadt, setTrafficAadt] = useState('');
  const [trafficLevel, setTrafficLevel] = useState('UNSPECIFIED');
  const [importance, setImportance] = useState('STANDARD');
  const [trafficWeight, setTrafficWeight] = useState(1.0);
  const [saving, setSaving] = useState(false);

  const loadDetail = async () => {
    setLoading(true);
    try {
      const data = await fetchSegmentDetail(id);
      setDetail(data);
      setTrafficAadt(data.segment.traffic_volume_aadt ?? '');
      setTrafficLevel(data.segment.traffic_level || 'UNSPECIFIED');
      setImportance(data.segment.road_importance || 'STANDARD');
      setTrafficWeight(data.segment.traffic_weight || 1.0);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDetail();
  }, [id]);

  const handleSaveTraffic = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await updateSegment(id, {
        traffic_volume_aadt: trafficAadt !== '' ? parseInt(trafficAadt, 10) : null,
        traffic_level: trafficLevel,
        road_importance: importance,
        traffic_weight: parseFloat(trafficWeight) || 1.0,
      });
      await loadDetail();
    } finally {
      setSaving(false);
    }
  };

  if (loading || !detail) {
    return (
      <div className="flex items-center justify-center py-24 text-slate-500">
        <Loader2 className="h-7 w-7 animate-spin text-blue-600 mr-2" />
        Loading road segment progress...
      </div>
    );
  }

  const { segment, inspections, tasks, comparison, condition_timeline } = detail;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to="/segments"
            className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Segments
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded bg-blue-50 px-2 py-0.5 text-xs font-bold text-blue-700">
                {segment.segment_code}
              </span>
              <h2 className="text-lg font-bold text-slate-900">{segment.name}</h2>
              <PriorityBadge
                level={segment.latest_priority_level}
                score={segment.latest_priority_score}
              />
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              {segment.road_category} • {segment.inspection_count} inspection(s) •{' '}
              {segment.open_tasks_count} open task(s)
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => downloadSegmentPdf(segment.id, segment.segment_code)}
          className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
        >
          <FileText className="h-4 w-4" /> Segment PDF Report
        </button>
      </div>

      {/* Editable Traffic & Road Importance */}
      <form onSubmit={handleSaveTraffic} className="card-surface p-5 space-y-3">
        <h3 className="text-sm font-bold text-slate-900">
          Traffic-Aware Prioritization Inputs (Manual Entry)
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <div>
            <label className="text-[11px] font-semibold text-slate-500 block mb-1">
              Traffic Volume (AADT)
            </label>
            <input
              type="number"
              placeholder="e.g. 25000"
              value={trafficAadt}
              onChange={(e) => setTrafficAadt(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
          </div>
          <div>
            <label className="text-[11px] font-semibold text-slate-500 block mb-1">
              Traffic Level
            </label>
            <select
              value={trafficLevel}
              onChange={(e) => setTrafficLevel(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option value="UNSPECIFIED">Unspecified</option>
              <option value="LOW">LOW</option>
              <option value="MODERATE">MODERATE</option>
              <option value="HIGH">HIGH</option>
              <option value="VERY_HIGH">VERY HIGH</option>
            </select>
          </div>
          <div>
            <label className="text-[11px] font-semibold text-slate-500 block mb-1">
              Road Importance
            </label>
            <select
              value={importance}
              onChange={(e) => setImportance(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="STANDARD">STANDARD</option>
              <option value="LOW">LOW</option>
            </select>
          </div>
          <div>
            <label className="text-[11px] font-semibold text-slate-500 block mb-1">
              Traffic Weight Multiplier ({trafficWeight}x)
            </label>
            <input
              type="range"
              min="0.5"
              max="1.8"
              step="0.1"
              value={trafficWeight}
              onChange={(e) => setTrafficWeight(parseFloat(e.target.value))}
              className="w-full accent-blue-600 mt-1"
            />
          </div>
        </div>
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white"
          >
            <Save className="h-3.5 w-3.5" />
            {saving ? 'Recalculating...' : 'Save & Recalculate Priority'}
          </button>
        </div>
      </form>

      {/* Previous vs Current Inspection Comparison */}
      <div className="card-surface p-5 space-y-4">
        <h3 className="text-sm font-bold text-slate-900">
          Condition &amp; Damage Progression Comparison
        </h3>
        {!comparison.has_comparison ? (
          <p className="text-xs text-slate-500">{comparison.note}</p>
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
              <div className="rounded-xl bg-slate-50 p-3.5 border border-slate-200/70">
                <p className="text-slate-500 font-semibold">Condition Score Change</p>
                <p className="mt-1 text-xl font-bold flex items-center gap-1.5">
                  {comparison.condition_score_delta >= 0 ? (
                    <TrendingUp className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <TrendingDown className="h-4 w-4 text-red-600" />
                  )}
                  {comparison.condition_score_delta >= 0 ? '+' : ''}
                  {comparison.condition_score_delta} pts
                </p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5 border border-slate-200/70">
                <p className="text-slate-500 font-semibold">Severity Score Change</p>
                <p className="mt-1 text-xl font-bold text-slate-900">
                  {comparison.severity_delta >= 0 ? '+' : ''}
                  {comparison.severity_delta} pts
                </p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5 border border-slate-200/70">
                <p className="text-slate-500 font-semibold">Detection Count Change</p>
                <p className="mt-1 text-xl font-bold text-slate-900">
                  {comparison.detection_delta >= 0 ? '+' : ''}
                  {comparison.detection_delta}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="rounded-xl border border-slate-200 p-3 space-y-2">
                <p className="text-xs font-bold text-slate-600">
                  Previous: {comparison.previous_inspection.id} (
                  {formatDateTime(comparison.previous_inspection.created_at)})
                </p>
                <img
                  src={resolveMediaUrl(comparison.previous_inspection.annotated_image_url)}
                  alt="Previous"
                  className="h-44 w-full object-cover rounded-lg bg-slate-100"
                />
                <div className="flex items-center justify-between">
                  <SeverityBadge severity={comparison.previous_inspection.overall_severity} />
                  <ConditionBadge
                    score={comparison.previous_inspection.condition_score}
                    category={comparison.previous_inspection.condition_category}
                  />
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 p-3 space-y-2">
                <p className="text-xs font-bold text-slate-600">
                  Latest: {comparison.current_inspection.id} (
                  {formatDateTime(comparison.current_inspection.created_at)})
                </p>
                <img
                  src={resolveMediaUrl(comparison.current_inspection.annotated_image_url)}
                  alt="Latest"
                  className="h-44 w-full object-cover rounded-lg bg-slate-100"
                />
                <div className="flex items-center justify-between">
                  <SeverityBadge severity={comparison.current_inspection.overall_severity} />
                  <ConditionBadge
                    score={comparison.current_inspection.condition_score}
                    category={comparison.current_inspection.condition_category}
                  />
                </div>
              </div>
            </div>

            <p className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-xl p-2.5">
              {comparison.note}
            </p>
          </div>
        )}
      </div>

      {/* Condition Timeline Chart */}
      {condition_timeline.length > 0 && (
        <div className="card-surface p-5">
          <h3 className="text-sm font-bold text-slate-900 mb-3">
            Road Condition &amp; Severity Timeline
          </h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={condition_timeline}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="condition_score"
                  name="Est. Condition Score"
                  stroke="#10B981"
                  strokeWidth={2.5}
                />
                <Line
                  type="monotone"
                  dataKey="severity_score"
                  name="Severity Score"
                  stroke="#EF4444"
                  strokeWidth={2}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Linked Inspections & Repair History */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface p-5 space-y-3">
          <h3 className="text-sm font-bold text-slate-900">
            Segment Inspections ({inspections.length})
          </h3>
          {inspections.length === 0 ? (
            <p className="text-xs text-slate-500">No inspections linked yet.</p>
          ) : (
            <div className="space-y-2">
              {inspections.map((i) => (
                <Link
                  key={i.id}
                  to={`/inspections/${i.id}`}
                  className="flex items-center justify-between rounded-xl border border-slate-200 p-3 hover:bg-slate-50"
                >
                  <div>
                    <p className="text-xs font-bold text-slate-900">{i.id}</p>
                    <p className="text-[11px] text-slate-500">{formatDateTime(i.created_at)}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <SeverityBadge severity={i.overall_severity} />
                    <ConditionBadge score={i.condition_score} category={i.condition_category} />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="card-surface p-5 space-y-3">
          <h3 className="text-sm font-bold text-slate-900">
            Maintenance &amp; Repair History ({tasks.length})
          </h3>
          {tasks.length === 0 ? (
            <p className="text-xs text-slate-500">No maintenance tasks recorded for this segment.</p>
          ) : (
            <div className="space-y-2.5">
              {tasks.map((t) => (
                <div key={t.id} className="rounded-xl border border-slate-200 p-3 space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-slate-900">{t.title}</span>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold">
                      {t.status}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-500">
                    Assigned: {t.assigned_to} • Priority: {t.priority}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
