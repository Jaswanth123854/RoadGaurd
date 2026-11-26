import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowUpDown,
  Eye,
  FileText,
  Gauge,
  Plus,
  Route,
  Sliders,
  Trash2,
} from 'lucide-react';
import ConditionBadge from '../components/ConditionBadge';
import PriorityBadge from '../components/PriorityBadge';
import SeverityBadge from '../components/SeverityBadge';
import {
  createSegment,
  deleteSegment,
  downloadSegmentPdf,
  fetchPriorityRanking,
  fetchSegments,
} from '../services/api';

const EMPTY_FORM = {
  segment_code: '',
  name: '',
  road_category: 'National Highway',
  road_importance: 'HIGH',
  traffic_volume_aadt: '',
  traffic_level: 'UNSPECIFIED',
  traffic_weight: 1.0,
  length_km: '',
  notes: '',
};

export default function SegmentsPage() {
  const [segments, setSegments] = useState([]);
  const [ranking, setRanking] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  // Priority ranking controls
  const [priorityFilter, setPriorityFilter] = useState('ALL');
  const [severityWeight, setSeverityWeight] = useState(0.38);
  const [trafficWeightFactor, setTrafficWeightFactor] = useState(0.14);
  const [sortOrder, setSortOrder] = useState('desc');

  const loadAll = useCallback(async () => {
    const [segs, rank] = await Promise.all([
      fetchSegments(),
      fetchPriorityRanking({
        priority: priorityFilter,
        severity_weight: severityWeight,
        traffic_weight_factor: trafficWeightFactor,
        sort_order: sortOrder,
      }),
    ]);
    setSegments(segs || []);
    setRanking(rank);
  }, [priorityFilter, severityWeight, trafficWeightFactor, sortOrder]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError('');
    setSaving(true);
    try {
      await createSegment({
        ...form,
        traffic_volume_aadt:
          form.traffic_volume_aadt !== '' ? parseInt(form.traffic_volume_aadt, 10) : null,
        traffic_weight: parseFloat(form.traffic_weight) || 1.0,
        length_km: form.length_km !== '' ? parseFloat(form.length_km) : null,
      });
      setForm(EMPTY_FORM);
      setShowForm(false);
      await loadAll();
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to create road segment.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header & Create Button */}
      <div className="card-surface p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Route className="h-4.5 w-4.5 text-blue-600" />
            Road Segments &amp; Traffic-Aware Prioritization
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Track condition progress across inspections and enter manual traffic metrics (AADT /
            road importance) to compute repair priority.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs sm:text-sm font-semibold text-white hover:bg-blue-700"
        >
          <Plus className="h-4 w-4" />
          Add Road Segment
        </button>
      </div>

      {/* Create Form */}
      {showForm && (
        <form onSubmit={handleCreate} className="card-surface p-5 space-y-4">
          <h4 className="text-sm font-bold text-slate-900">Register New Road Segment</h4>
          {error && <p className="text-xs text-red-600 font-medium">{error}</p>}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <input
              required
              placeholder="Segment Code (e.g. NH44-KM12)"
              value={form.segment_code}
              onChange={(e) => setForm({ ...form, segment_code: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <input
              required
              placeholder="Segment Name (e.g. NH-44 Northbound)"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <select
              value={form.road_category}
              onChange={(e) => setForm({ ...form, road_category: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option>Expressway</option>
              <option>National Highway</option>
              <option>State Highway</option>
              <option>Urban Arterial</option>
              <option>Local Road</option>
            </select>
            <select
              value={form.road_importance}
              onChange={(e) => setForm({ ...form, road_importance: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option value="CRITICAL">Importance: CRITICAL</option>
              <option value="HIGH">Importance: HIGH</option>
              <option value="STANDARD">Importance: STANDARD</option>
              <option value="LOW">Importance: LOW</option>
            </select>
            <input
              type="number"
              placeholder="Manual Traffic AADT (optional)"
              value={form.traffic_volume_aadt}
              onChange={(e) => setForm({ ...form, traffic_volume_aadt: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <select
              value={form.traffic_level}
              onChange={(e) => setForm({ ...form, traffic_level: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option value="UNSPECIFIED">Traffic Level: Unspecified</option>
              <option value="VERY_HIGH">Traffic: VERY HIGH</option>
              <option value="HIGH">Traffic: HIGH</option>
              <option value="MODERATE">Traffic: MODERATE</option>
              <option value="LOW">Traffic: LOW</option>
            </select>
            <div>
              <label className="text-[11px] text-slate-500 block mb-0.5">
                Traffic Impact Multiplier ({form.traffic_weight}x)
              </label>
              <input
                type="range"
                min="0.5"
                max="1.8"
                step="0.1"
                value={form.traffic_weight}
                onChange={(e) => setForm({ ...form, traffic_weight: parseFloat(e.target.value) })}
                className="w-full accent-blue-600"
              />
            </div>
            <input
              type="number"
              step="0.1"
              placeholder="Length (km, optional)"
              value={form.length_km}
              onChange={(e) => setForm({ ...form, length_km: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white"
            >
              {saving ? 'Saving...' : 'Create Segment'}
            </button>
          </div>
        </form>
      )}

      {/* Road Segments Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {segments.length === 0 ? (
          <div className="md:col-span-2 lg:col-span-3 card-surface p-8 text-center text-xs text-slate-500">
            No road segments registered yet. Create a segment to group inspections and track road
            condition progression over time.
          </div>
        ) : (
          segments.map((seg) => (
            <div key={seg.id} className="card-surface p-5 flex flex-col justify-between space-y-4">
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="rounded bg-blue-50 px-2 py-0.5 text-[11px] font-bold text-blue-700">
                      {seg.segment_code}
                    </span>
                    <h4 className="mt-1 text-sm font-bold text-slate-900">{seg.name}</h4>
                    <p className="text-xs text-slate-500">
                      {seg.road_category} • Importance: {seg.road_importance}
                    </p>
                  </div>
                  <PriorityBadge level={seg.latest_priority_level} score={seg.latest_priority_score} />
                </div>

                <div className="grid grid-cols-2 gap-2 text-xs pt-1">
                  <div className="rounded-xl bg-slate-50 p-2.5">
                    <p className="text-slate-500 flex items-center gap-1">
                      <Gauge className="h-3 w-3" /> Latest Condition
                    </p>
                    {seg.latest_condition_score !== null ? (
                      <div className="mt-1">
                        <ConditionBadge
                          score={seg.latest_condition_score}
                          category={seg.latest_condition_category}
                        />
                      </div>
                    ) : (
                      <p className="text-slate-400 font-semibold mt-1">No inspections</p>
                    )}
                  </div>
                  <div className="rounded-xl bg-slate-50 p-2.5">
                    <p className="text-slate-500">Manual Traffic</p>
                    <p className="font-bold text-slate-800 mt-1">
                      {seg.traffic_volume_aadt !== null
                        ? `${seg.traffic_volume_aadt.toLocaleString()} AADT`
                        : seg.traffic_level}
                    </p>
                    <p className="text-[10px] text-slate-400">Weight: {seg.traffic_weight}x</p>
                  </div>
                </div>

                <p className="text-xs text-slate-500">
                  Inspections: <strong>{seg.inspection_count}</strong> • Open Tasks:{' '}
                  <strong>{seg.open_tasks_count}</strong> • Completed:{' '}
                  <strong>{seg.completed_tasks_count}</strong>
                </p>
              </div>

              <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-100">
                <Link
                  to={`/segments/${seg.id}`}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  <Eye className="h-3.5 w-3.5" /> Progress &amp; Traffic
                </Link>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => downloadSegmentPdf(seg.id, seg.segment_code)}
                    className="rounded-lg border border-slate-200 p-1.5 text-slate-700 hover:bg-slate-100"
                    title="Download Segment PDF"
                  >
                    <FileText className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await deleteSegment(seg.id);
                      await loadAll();
                    }}
                    className="rounded-lg border border-red-200 p-1.5 text-red-600 hover:bg-red-50"
                    title="Delete Segment"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      {/* Intelligent Repair Priority Ranking Table */}
      <div className="card-surface overflow-hidden">
        <div className="p-5 border-b border-slate-200 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Sliders className="h-4.5 w-4.5 text-blue-600" />
                Intelligent &amp; Traffic-Aware Repair Priority Ranking
              </h3>
              <p className="text-xs text-slate-500">
                Configurable prioritization combining damage severity, density, defect type,
                inspection age, and manual traffic/importance inputs.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={priorityFilter}
                onChange={(e) => setPriorityFilter(e.target.value)}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold"
              >
                <option value="ALL">All Priorities</option>
                <option value="CRITICAL">CRITICAL</option>
                <option value="HIGH">HIGH</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="LOW">LOW</option>
              </select>
              <button
                type="button"
                onClick={() => setSortOrder((s) => (s === 'desc' ? 'asc' : 'desc'))}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <ArrowUpDown className="h-3.5 w-3.5" />
                {sortOrder === 'desc' ? 'Highest First' : 'Lowest First'}
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 bg-slate-50 rounded-xl p-3.5 border border-slate-200/70">
            <div>
              <div className="flex justify-between text-xs font-semibold text-slate-700 mb-1">
                <span>Damage Severity Weight</span>
                <span>{Math.round(severityWeight * 100)}%</span>
              </div>
              <input
                type="range"
                min="0.15"
                max="0.60"
                step="0.05"
                value={severityWeight}
                onChange={(e) => setSeverityWeight(parseFloat(e.target.value))}
                className="w-full accent-blue-600"
              />
            </div>
            <div>
              <div className="flex justify-between text-xs font-semibold text-slate-700 mb-1">
                <span>Traffic &amp; Road Importance Weight</span>
                <span>{Math.round(trafficWeightFactor * 100)}%</span>
              </div>
              <input
                type="range"
                min="0.00"
                max="0.35"
                step="0.05"
                value={trafficWeightFactor}
                onChange={(e) => setTrafficWeightFactor(parseFloat(e.target.value))}
                className="w-full accent-blue-600"
              />
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          {!ranking || ranking.items.length === 0 ? (
            <div className="p-8 text-center text-xs text-slate-500">
              No inspections available to rank yet.
            </div>
          ) : (
            <table className="w-full text-left text-xs sm:text-sm">
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Rank</th>
                  <th className="px-4 py-3">Road Segment / Inspection</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Condition</th>
                  <th className="px-4 py-3">Traffic Impact</th>
                  <th className="px-4 py-3 text-right">View</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {ranking.items.map((item) => (
                  <tr key={item.entity_id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-extrabold text-slate-700">#{item.rank}</td>
                    <td className="px-4 py-3">
                      <p className="font-bold text-slate-900">{item.label}</p>
                      <p className="text-[11px] text-slate-500">{item.sub_label}</p>
                    </td>
                    <td className="px-4 py-3">
                      <PriorityBadge level={item.priority_level} score={item.priority_score} />
                    </td>
                    <td className="px-4 py-3">
                      <SeverityBadge severity={item.overall_severity} />
                    </td>
                    <td className="px-4 py-3">
                      <ConditionBadge
                        score={item.condition_score}
                        category={item.condition_category}
                      />
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600 max-w-xs">
                      {item.traffic_impact_note}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={item.link_path}
                        className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        Inspect
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
