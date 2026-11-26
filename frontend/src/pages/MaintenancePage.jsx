import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  Clock,
  ImagePlus,
  Loader2,
  Plus,
  Trash2,
  Wrench,
} from 'lucide-react';
import PriorityBadge from '../components/PriorityBadge';
import {
  createTask,
  deleteTask,
  fetchInspections,
  fetchSegments,
  fetchTasks,
  resolveMediaUrl,
  updateTask,
  uploadTaskAfterImage,
} from '../services/api';
import { formatDateTime } from '../utils/formatters';

export default function MaintenancePage() {
  const [tasks, setTasks] = useState([]);
  const [segments, setSegments] = useState([]);
  const [inspections, setInspections] = useState([]);
  const [loading, setLoading] = useState(true);

  const [statusFilter, setStatusFilter] = useState('ALL');
  const [priorityFilter, setPriorityFilter] = useState('ALL');
  const [showCreate, setShowCreate] = useState(false);

  const [form, setForm] = useState({
    title: '',
    description: '',
    inspection_id: '',
    road_segment_id: '',
    assigned_to: 'Highway Maintenance Team A',
    priority: 'HIGH',
    target_date: '',
    notes: '',
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [taskList, segList, inspRes] = await Promise.all([
        fetchTasks({ status: statusFilter, priority: priorityFilter }),
        fetchSegments().catch(() => []),
        fetchInspections({ limit: 50 }).catch(() => ({ items: [] })),
      ]);
      setTasks(taskList || []);
      setSegments(segList || []);
      setInspections(inspRes.items || []);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, priorityFilter]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleCreate = async (e) => {
    e.preventDefault();
    await createTask({
      ...form,
      inspection_id: form.inspection_id || null,
      road_segment_id: form.road_segment_id || null,
      target_date: form.target_date ? new Date(form.target_date).toISOString() : null,
      status: 'Pending',
    });
    setForm({
      title: '',
      description: '',
      inspection_id: '',
      road_segment_id: '',
      assigned_to: 'Highway Maintenance Team A',
      priority: 'HIGH',
      target_date: '',
      notes: '',
    });
    setShowCreate(false);
    await loadAll();
  };

  const handleStatusChange = async (taskId, newStatus) => {
    await updateTask(taskId, { status: newStatus });
    await loadAll();
  };

  const handleAfterImage = async (taskId, file) => {
    if (!file) return;
    await uploadTaskAfterImage(taskId, file);
    await loadAll();
  };

  const pendingCnt = tasks.filter((t) => t.status === 'Pending').length;
  const inProgCnt = tasks.filter((t) => t.status === 'In Progress').length;
  const doneCnt = tasks.filter((t) => t.status === 'Completed').length;

  return (
    <div className="space-y-6">
      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">Visible Tasks</p>
          <p className="mt-1 text-2xl font-bold text-slate-900">{tasks.length}</p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">Pending</p>
          <p className="mt-1 text-2xl font-bold text-amber-600">{pendingCnt}</p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">In Progress</p>
          <p className="mt-1 text-2xl font-bold text-blue-600">{inProgCnt}</p>
        </div>
        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">Completed</p>
          <p className="mt-1 text-2xl font-bold text-emerald-600">{doneCnt}</p>
        </div>
      </div>

      {/* Toolbar */}
      <div className="card-surface p-4 sm:p-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold"
          >
            <option value="ALL">All Statuses</option>
            <option value="Pending">Pending</option>
            <option value="In Progress">In Progress</option>
            <option value="Completed">Completed</option>
          </select>
          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold"
          >
            <option value="ALL">All Priorities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>
        </div>

        <button
          type="button"
          onClick={() => setShowCreate((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs sm:text-sm font-semibold text-white hover:bg-blue-700"
        >
          <Plus className="h-4 w-4" />
          New Maintenance Task
        </button>
      </div>

      {/* Create Form */}
      {showCreate && (
        <form onSubmit={handleCreate} className="card-surface p-5 space-y-4">
          <h4 className="text-sm font-bold text-slate-900">Create Repair Work Order</h4>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            <input
              required
              placeholder="Task Title (e.g. Patch Pothole on NH-44)"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <input
              placeholder="Assigned Personnel / Crew"
              value={form.assigned_to}
              onChange={(e) => setForm({ ...form, assigned_to: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <select
              value={form.priority}
              onChange={(e) => setForm({ ...form, priority: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="LOW">LOW</option>
            </select>
            <select
              value={form.inspection_id}
              onChange={(e) => setForm({ ...form, inspection_id: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option value="">Link Inspection (Optional)</option>
              {inspections.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.id} — {i.filename} ({i.overall_severity})
                </option>
              ))}
            </select>
            <select
              value={form.road_segment_id}
              onChange={(e) => setForm({ ...form, road_segment_id: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            >
              <option value="">Link Road Segment (Optional)</option>
              {segments.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.segment_code} — {s.name}
                </option>
              ))}
            </select>
            <input
              type="date"
              value={form.target_date}
              onChange={(e) => setForm({ ...form, target_date: e.target.value })}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              aria-label="Target completion date"
            />
          </div>
          <textarea
            rows="2"
            placeholder="Description & maintenance notes..."
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white"
            >
              Create Task
            </button>
          </div>
        </form>
      )}

      {/* Task List */}
      {loading ? (
        <div className="flex justify-center py-16">
          <Loader2 className="h-7 w-7 animate-spin text-blue-600" />
        </div>
      ) : tasks.length === 0 ? (
        <div className="card-surface p-10 text-center space-y-2">
          <Wrench className="h-10 w-10 text-slate-300 mx-auto" />
          <h4 className="text-sm font-bold text-slate-900">No Maintenance Tasks Found</h4>
          <p className="text-xs text-slate-500">
            Create a repair task here or directly from any inspection results page.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {tasks.map((t) => (
            <div key={t.id} className="card-surface p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-mono text-slate-500">{t.id}</span>
                    <PriorityBadge level={t.priority} />
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        t.status === 'Completed'
                          ? 'bg-emerald-50 text-emerald-700'
                          : t.status === 'In Progress'
                          ? 'bg-blue-50 text-blue-700'
                          : 'bg-amber-50 text-amber-800'
                      }`}
                    >
                      {t.status}
                    </span>
                  </div>
                  <h4 className="text-sm font-bold text-slate-900">{t.title}</h4>
                  {t.description && <p className="text-xs text-slate-600">{t.description}</p>}
                  <p className="text-[11px] text-slate-500 flex flex-wrap gap-3">
                    <span>Assigned: <strong>{t.assigned_to}</strong></span>
                    <span>Created: {formatDateTime(t.created_at)}</span>
                    {t.target_date && <span>Target: {formatDateTime(t.target_date)}</span>}
                    {t.inspection_id && (
                      <Link to={`/inspections/${t.inspection_id}`} className="text-blue-600 underline">
                        Inspection {t.inspection_id}
                      </Link>
                    )}
                    {t.road_segment_id && (
                      <Link to={`/segments/${t.road_segment_id}`} className="text-blue-600 underline">
                        Segment: {t.road_segment_name}
                      </Link>
                    )}
                  </p>
                </div>

                {/* Status Actions */}
                <div className="flex flex-wrap items-center gap-1.5">
                  {['Pending', 'In Progress', 'Completed'].map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => handleStatusChange(t.id, st)}
                      className={`rounded-lg px-2.5 py-1.5 text-xs font-semibold border transition ${
                        t.status === st
                          ? 'bg-slate-900 text-white border-slate-900'
                          : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      {st === 'Completed' && <CheckCircle2 className="h-3 w-3 inline mr-1" />}
                      {st === 'In Progress' && <Clock className="h-3 w-3 inline mr-1" />}
                      {st}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={async () => {
                      await deleteTask(t.id);
                      await loadAll();
                    }}
                    className="rounded-lg border border-red-200 p-1.5 text-red-600 hover:bg-red-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              {/* Before / After Repair Photos */}
              {(t.before_image_url || t.after_image_url || t.status === 'Completed') && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-slate-100">
                  {t.before_image_url && (
                    <div className="space-y-1">
                      <p className="text-[11px] font-semibold text-slate-500">Before Repair</p>
                      <img
                        src={resolveMediaUrl(t.before_image_url)}
                        alt="Before repair"
                        className="h-32 w-full object-cover rounded-xl border border-slate-200"
                      />
                    </div>
                  )}
                  <div className="space-y-1">
                    <div className="flex items-center justify-between">
                      <p className="text-[11px] font-semibold text-slate-500">After Repair</p>
                      <label className="cursor-pointer inline-flex items-center gap-1 text-[11px] font-semibold text-blue-600 hover:underline">
                        <ImagePlus className="h-3.5 w-3.5" />
                        {t.after_image_url ? 'Replace Photo' : 'Upload After Photo'}
                        <input
                          type="file"
                          accept=".jpg,.jpeg,.png,.webp"
                          className="hidden"
                          onChange={(e) => handleAfterImage(t.id, e.target.files?.[0])}
                        />
                      </label>
                    </div>
                    {t.after_image_url ? (
                      <img
                        src={resolveMediaUrl(t.after_image_url)}
                        alt="After repair"
                        className="h-32 w-full object-cover rounded-xl border border-slate-200"
                      />
                    ) : (
                      <div className="h-32 rounded-xl border border-dashed border-slate-200 bg-slate-50 flex items-center justify-center text-xs text-slate-400">
                        No post-repair photo uploaded
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
