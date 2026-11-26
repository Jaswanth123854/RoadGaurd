import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Eye, Filter, Loader2, MapPin, Navigation } from 'lucide-react';
import ConditionBadge from '../components/ConditionBadge';
import LeafletMap from '../components/LeafletMap';
import PriorityBadge from '../components/PriorityBadge';
import SeverityBadge from '../components/SeverityBadge';
import { fetchMapData, resolveMediaUrl } from '../services/api';
import { formatDateTime } from '../utils/formatters';

export default function MapPage() {
  const [mapData, setMapData] = useState(null);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [severity, setSeverity] = useState('ALL');
  const [damageClass, setDamageClass] = useState('ALL');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const loadMap = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchMapData({
        severity,
        damage_class: damageClass,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      });
      setMapData(data);
      if (data.markers?.length > 0) {
        setSelected((prev) =>
          prev && data.markers.some((m) => m.id === prev.id) ? prev : data.markers[0]
        );
      } else {
        setSelected(null);
      }
    } finally {
      setLoading(false);
    }
  }, [severity, damageClass, dateFrom, dateTo]);

  useEffect(() => {
    loadMap();
  }, [loadMap]);

  return (
    <div className="space-y-6">
      {/* Filters */}
      <div className="card-surface p-4 sm:p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <MapPin className="h-4.5 w-4.5 text-blue-600" />
              GPS-Based Highway Damage Map
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Geotagged inspections: <strong>{mapData?.total_geotagged ?? 0}</strong> • Without GPS:{' '}
              <strong>{mapData?.total_without_gps ?? 0}</strong> (never fabricated)
            </p>
          </div>
          <div className="flex items-center gap-3 text-xs font-semibold">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-red-500 border border-slate-900" /> HIGH
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-orange-500 border border-slate-900" /> MEDIUM
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-full bg-emerald-500 border border-slate-900" /> LOW
            </span>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="relative">
            <Filter className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <select
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 py-2 text-xs sm:text-sm"
            >
              <option value="ALL">All Severities</option>
              <option value="HIGH">HIGH Severity</option>
              <option value="MEDIUM">MEDIUM Severity</option>
              <option value="LOW">LOW Severity</option>
              <option value="NONE">NONE (Clean)</option>
            </select>
          </div>

          <select
            value={damageClass}
            onChange={(e) => setDamageClass(e.target.value)}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs sm:text-sm"
          >
            <option value="ALL">All Damage Classes</option>
            <option value="D00">D00 — Longitudinal Cracks</option>
            <option value="D10">D10 — Transverse Cracks</option>
            <option value="D20">D20 — Alligator Cracks</option>
            <option value="D40">D40 — Potholes</option>
          </select>

          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs sm:text-sm"
            aria-label="From date"
          />
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs sm:text-sm"
            aria-label="To date"
          />
        </div>
      </div>

      {/* Map + Selected Marker Drawer */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 card-surface p-3 relative">
          {loading && (
            <div className="absolute inset-0 z-10 flex items-center justify-center bg-white/70 rounded-2xl">
              <Loader2 className="h-7 w-7 animate-spin text-blue-600" />
            </div>
          )}
          <LeafletMap
            markers={mapData?.markers || []}
            onSelectMarker={(m) => setSelected(m)}
            heightClass="h-[460px]"
          />
        </div>

        <div className="card-surface p-5 flex flex-col justify-between">
          {!selected ? (
            <div className="my-auto text-center space-y-3 py-10">
              <Navigation className="h-10 w-10 text-slate-300 mx-auto" />
              <h4 className="text-sm font-bold text-slate-900">No Geotagged Markers Found</h4>
              <p className="text-xs text-slate-500">
                Upload an image with manual or browser GPS coordinates on the Detect Damage page,
                or add GPS coordinates to an existing inspection.
              </p>
              <Link
                to="/detect"
                className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white"
              >
                Upload with GPS
              </Link>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-xs font-bold text-blue-600">{selected.id}</span>
                  <h4 className="text-sm font-bold text-slate-900 truncate max-w-[220px]">
                    {selected.location_label || selected.filename}
                  </h4>
                  <p className="text-[11px] text-slate-500">
                    {selected.latitude.toFixed(5)}, {selected.longitude.toFixed(5)} (
                    {selected.location_source || 'GPS'})
                  </p>
                </div>
                <SeverityBadge
                  severity={selected.overall_severity}
                  score={selected.overall_severity_score}
                />
              </div>

              <img
                src={resolveMediaUrl(selected.annotated_image_url)}
                alt={selected.filename}
                className="w-full h-44 object-cover rounded-xl border border-slate-200 bg-slate-100"
              />

              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="rounded-xl bg-slate-50 p-2.5">
                  <p className="text-slate-500">Detections</p>
                  <p className="font-bold text-slate-900 text-sm">{selected.total_detections}</p>
                </div>
                <div className="rounded-xl bg-slate-50 p-2.5">
                  <p className="text-slate-500">Priority</p>
                  <div className="mt-0.5">
                    <PriorityBadge level={selected.priority_level} />
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-500">Est. Condition:</span>
                <ConditionBadge
                  score={selected.condition_score}
                  category={selected.condition_category}
                />
              </div>

              <div>
                <p className="text-[11px] font-semibold text-slate-500 mb-1">Damage Categories</p>
                <div className="flex flex-wrap gap-1">
                  {selected.damage_names?.length ? (
                    selected.damage_names.map((n) => (
                      <span
                        key={n}
                        className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700"
                      >
                        {n}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-slate-400">None detected</span>
                  )}
                </div>
              </div>

              <p className="text-[11px] text-slate-400">{formatDateTime(selected.created_at)}</p>

              <Link
                to={`/inspections/${selected.id}`}
                className="w-full inline-flex items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-800"
              >
                <Eye className="h-4 w-4" />
                Open Full Inspection Report
              </Link>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
