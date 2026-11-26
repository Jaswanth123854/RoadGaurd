import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Download,
  Eye,
  FileText,
  Filter,
  History,
  Loader2,
  Search,
  Trash2,
} from 'lucide-react';
import ConfirmDialog from '../components/ConfirmDialog';
import SeverityBadge from '../components/SeverityBadge';
import {
  deleteInspection,
  downloadInspectionPdf,
  downloadSummaryPdf,
  fetchInspections,
  resolveMediaUrl,
} from '../services/api';
import { formatDateTime } from '../utils/formatters';

export default function HistoryPage() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [search, setSearch] = useState('');
  const [damageClass, setDamageClass] = useState('ALL');
  const [severity, setSeverity] = useState('ALL');
  const [sortBy, setSortBy] = useState('created_at');
  const [sortOrder, setSortOrder] = useState('desc');

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchInspections({
        search: search || undefined,
        damage_class: damageClass,
        severity,
        sort_by: sortBy,
        sort_order: sortOrder,
        limit: 100,
      });
      setItems(data.items || []);
      setTotal(data.total || 0);
      setError('');
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to load inspection history.');
    } finally {
      setLoading(false);
    }
  }, [search, damageClass, severity, sortBy, sortOrder]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadHistory();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadHistory]);

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteInspection(deleteTarget.id);
      setDeleteTarget(null);
      await loadHistory();
    } catch (err) {
      setError(err?.response?.data?.detail || 'Failed to delete inspection.');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Filter Bar */}
      <div className="card-surface p-4 sm:p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">Stored Inspection Records</h3>
            <p className="text-xs text-slate-500">
              Persistent SQLite inspection log ({total} matching record{total === 1 ? '' : 's'})
            </p>
          </div>
          {items.length > 0 && (
            <button
              type="button"
              onClick={() => downloadSummaryPdf()}
              className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 transition"
            >
              <Download className="h-3.5 w-3.5" />
              Export Summary PDF
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="relative">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search ID or filename..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 py-2 text-sm focus:bg-white focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="relative">
            <Filter className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <select
              value={damageClass}
              onChange={(e) => setDamageClass(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 py-2 text-sm focus:bg-white focus:border-blue-500 focus:outline-none"
            >
              <option value="ALL">All Damage Types</option>
              <option value="D00">D00 — Longitudinal Cracks</option>
              <option value="D10">D10 — Transverse Cracks</option>
              <option value="D20">D20 — Alligator Cracks</option>
              <option value="D40">D40 — Potholes</option>
            </select>
          </div>

          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:bg-white focus:border-blue-500 focus:outline-none"
          >
            <option value="ALL">All Severities</option>
            <option value="HIGH">HIGH Severity</option>
            <option value="MEDIUM">MEDIUM Severity</option>
            <option value="LOW">LOW Severity</option>
            <option value="NONE">NONE (Clean)</option>
          </select>

          <select
            value={`${sortBy}:${sortOrder}`}
            onChange={(e) => {
              const [col, ord] = e.target.value.split(':');
              setSortBy(col);
              setSortOrder(ord);
            }}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:bg-white focus:border-blue-500 focus:outline-none"
          >
            <option value="created_at:desc">Date: Newest First</option>
            <option value="created_at:asc">Date: Oldest First</option>
            <option value="severity:desc">Severity: Highest First</option>
            <option value="severity:asc">Severity: Lowest First</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Table */}
      <div className="card-surface overflow-hidden">
        {loading ? (
          <div className="flex flex-col items-center justify-center py-16 text-slate-500">
            <Loader2 className="h-7 w-7 animate-spin text-blue-600 mb-2" />
            <p className="text-sm">Loading inspection history...</p>
          </div>
        ) : items.length === 0 ? (
          <div className="p-12 text-center">
            <History className="h-10 w-10 text-slate-300 mx-auto" />
            <h4 className="mt-3 text-sm font-bold text-slate-900">No Matching Inspections</h4>
            <p className="mt-1 text-xs text-slate-500">
              Adjust your search filters or upload a new highway road image for inspection.
            </p>
            <Link
              to="/detect"
              className="mt-4 inline-flex items-center rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              Detect Damage
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-5 py-3">Preview &amp; ID</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Detections</th>
                  <th className="px-4 py-3">Damage Types</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70 transition">
                    <td className="px-5 py-3">
                      <div className="flex items-center gap-3">
                        <img
                          src={resolveMediaUrl(item.annotated_image_url)}
                          alt={item.filename}
                          className="h-12 w-16 rounded-lg object-cover border border-slate-200 shrink-0 bg-slate-100"
                        />
                        <div className="min-w-0">
                          <Link
                            to={`/inspections/${item.id}`}
                            className="font-bold text-slate-900 hover:text-blue-600 text-xs sm:text-sm block"
                          >
                            {item.id}
                          </Link>
                          <p className="text-xs text-slate-500 truncate max-w-[180px]">
                            {item.filename}
                          </p>
                          {item.inference_mode === 'DEMO_MODE' && (
                            <span className="inline-block mt-0.5 rounded bg-amber-100 px-1.5 py-0.2 text-[10px] font-semibold text-amber-800">
                              DEMO MODE
                            </span>
                          )}
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600 whitespace-nowrap">
                      {formatDateTime(item.created_at)}
                    </td>
                    <td className="px-4 py-3 font-semibold text-slate-800">
                      {item.total_detections}
                    </td>
                    <td className="px-4 py-3">
                      {item.damage_classes.length === 0 ? (
                        <span className="text-xs text-slate-400">None</span>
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
                    <td className="px-5 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Link
                          to={`/inspections/${item.id}`}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                        >
                          <Eye className="h-3.5 w-3.5" /> View
                        </Link>
                        <button
                          type="button"
                          onClick={() => downloadInspectionPdf(item.id)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                          title="Download PDF Report"
                        >
                          <FileText className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setDeleteTarget(item)}
                          className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-2.5 py-1.5 text-xs font-semibold text-red-600 hover:bg-red-50"
                          title="Delete inspection"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Inspection Record"
        message={
          deleteTarget
            ? `Are you sure you want to permanently delete ${deleteTarget.id} (${deleteTarget.filename}) and its stored images?`
            : ''
        }
        loading={deleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
