import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  Cpu,
  Download,
  Eye,
  FileText,
  Gauge,
  Image as ImageIcon,
  Layers,
  Loader2,
  MapPin,
  PlusCircle,
  Route,
  Save,
  ShieldAlert,
  Sparkles,
  Wrench,
} from 'lucide-react';
import ConditionBadge from '../components/ConditionBadge';
import PriorityBadge from '../components/PriorityBadge';
import SeverityBadge from '../components/SeverityBadge';
import {
  createTask,
  downloadBlobFile,
  downloadInspectionPdf,
  fetchInspectionById,
  fetchSegments,
  resolveMediaUrl,
  updateInspectionMetadata,
} from '../services/api';
import {
  formatDateTime,
  getConditionStyle,
  getDamageClassStyle,
  getSeverityStyle,
} from '../utils/formatters';

export default function InspectionResultPage() {
  const { id } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const [inspection, setInspection] = useState(location.state?.inspection || null);
  const [loading, setLoading] = useState(!location.state?.inspection);
  const [error, setError] = useState('');
  const [viewMode, setViewMode] = useState('annotated'); // annotated | original | xai | split
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  // Edit GPS & Segment state
  const [segments, setSegments] = useState([]);
  const [showMetaEditor, setShowMetaEditor] = useState(false);
  const [latInput, setLatInput] = useState('');
  const [lngInput, setLngInput] = useState('');
  const [locLabelInput, setLocLabelInput] = useState('');
  const [segInput, setSegInput] = useState('');
  const [savingMeta, setSavingMeta] = useState(false);

  // Quick Task modal
  const [showTaskForm, setShowTaskForm] = useState(false);
  const [taskTitle, setTaskTitle] = useState('');
  const [taskAssignee, setTaskAssignee] = useState('Highway Crew A');
  const [taskPriority, setTaskPriority] = useState('HIGH');
  const [taskNotes, setTaskNotes] = useState('');
  const [creatingTask, setCreatingTask] = useState(false);
  const [taskCreatedMsg, setTaskCreatedMsg] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all([fetchInspectionById(id), fetchSegments().catch(() => [])])
      .then(([data, segs]) => {
        if (!active) return;
        setInspection(data);
        setSegments(segs || []);
        setLatInput(data.latitude ?? '');
        setLngInput(data.longitude ?? '');
        setLocLabelInput(data.location_label ?? '');
        setSegInput(data.road_segment_id ?? '');
        setTaskTitle(`Repair ${data.total_detections} defect(s) from ${data.id}`);
        setTaskPriority(
          ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].includes(data.priority_level)
            ? data.priority_level
            : 'MEDIUM'
        );
        setError('');
      })
      .catch((err) => {
        if (active) setError(err?.response?.data?.detail || 'Inspection record not found.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id]);

  const handleSaveMetadata = async (e) => {
    e.preventDefault();
    setSavingMeta(true);
    try {
      const updated = await updateInspectionMetadata(inspection.id, {
        latitude: latInput !== '' ? parseFloat(latInput) : null,
        longitude: lngInput !== '' ? parseFloat(lngInput) : null,
        location_label: locLabelInput.trim() || null,
        location_source: latInput !== '' ? 'MANUAL' : null,
        road_segment_id: segInput || null,
      });
      setInspection(updated);
      setShowMetaEditor(false);
    } catch (err) {
      alert(err?.response?.data?.detail || 'Failed to update location/segment.');
    } finally {
      setSavingMeta(false);
    }
  };

  const handleCreateTask = async (e) => {
    e.preventDefault();
    setCreatingTask(true);
    try {
      const task = await createTask({
        title: taskTitle,
        description: inspection.summary,
        inspection_id: inspection.id,
        road_segment_id: inspection.road_segment_id || null,
        assigned_to: taskAssignee,
        priority: taskPriority,
        status: 'Pending',
        notes: taskNotes,
      });
      setTaskCreatedMsg(`Maintenance task ${task.id} created.`);
      setShowTaskForm(false);
    } catch (err) {
      alert(err?.response?.data?.detail || 'Failed to create maintenance task.');
    } finally {
      setCreatingTask(false);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-slate-500">
        <Loader2 className="h-8 w-8 animate-spin text-blue-600 mb-3" />
        <p className="text-sm font-medium">Loading inspection report &amp; XAI overlay...</p>
      </div>
    );
  }

  if (error || !inspection) {
    return (
      <div className="card-surface p-8 text-center space-y-3">
        <p className="text-base font-bold text-red-700">{error || 'Inspection not found'}</p>
        <Link
          to="/history"
          className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white"
        >
          <ArrowLeft className="h-4 w-4" /> Return to History
        </Link>
      </div>
    );
  }

  const origUrl = resolveMediaUrl(inspection.original_image_url);
  const annUrl = resolveMediaUrl(inspection.annotated_image_url);
  const xaiUrl = inspection.explanation_image_url
    ? resolveMediaUrl(inspection.explanation_image_url)
    : null;
  const isDemo = inspection.inference_mode === 'DEMO_MODE';
  const condStyle = getConditionStyle(inspection.condition_category);

  return (
    <div className="space-y-6">
      {/* Top Breadcrumb + Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Dashboard
          </Link>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-bold text-slate-900">{inspection.id}</h2>
              <SeverityBadge
                severity={inspection.overall_severity}
                score={inspection.overall_severity_score}
              />
              <ConditionBadge
                score={inspection.condition_score}
                category={inspection.condition_category}
              />
              <PriorityBadge
                level={inspection.priority_level}
                score={inspection.priority_score}
              />
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              {inspection.filename} • {inspection.image_width}×{inspection.image_height} px •{' '}
              {formatDateTime(inspection.created_at)}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowMetaEditor((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <MapPin className="h-3.5 w-3.5 text-blue-600" />
            GPS / Segment
          </button>
          <button
            type="button"
            onClick={() => setShowTaskForm((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <PlusCircle className="h-3.5 w-3.5 text-orange-600" />
            Create Task
          </button>
          <button
            type="button"
            onClick={() =>
              downloadBlobFile(
                `/images/${inspection.annotated_image_path}`,
                `${inspection.id}_annotated.jpg`
              )
            }
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5" />
            Image
          </button>
          <button
            type="button"
            onClick={async () => {
              setDownloadingPdf(true);
              try {
                await downloadInspectionPdf(inspection.id);
              } finally {
                setDownloadingPdf(false);
              }
            }}
            disabled={downloadingPdf}
            className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs sm:text-sm font-semibold text-white hover:bg-blue-700 shadow-sm disabled:opacity-50"
          >
            <FileText className="h-4 w-4" />
            {downloadingPdf ? 'Generating...' : 'PDF Report'}
          </button>
        </div>
      </div>

      {taskCreatedMsg && (
        <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs sm:text-sm text-emerald-900">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-600" /> {taskCreatedMsg}
          </span>
          <button
            type="button"
            onClick={() => navigate('/maintenance')}
            className="font-semibold underline"
          >
            Open Maintenance Workflow
          </button>
        </div>
      )}

      {/* Optional GPS & Segment Editor */}
      {showMetaEditor && (
        <form onSubmit={handleSaveMetadata} className="card-surface p-4 sm:p-5 space-y-3 bg-slate-50/70">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700">
            Update GPS Coordinates &amp; Road Segment Link
          </h4>
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
            <input
              type="number"
              step="any"
              placeholder="Latitude (-90..90)"
              value={latInput}
              onChange={(e) => setLatInput(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
            />
            <input
              type="number"
              step="any"
              placeholder="Longitude (-180..180)"
              value={lngInput}
              onChange={(e) => setLngInput(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
            />
            <input
              type="text"
              placeholder="Location Label"
              value={locLabelInput}
              onChange={(e) => setLocLabelInput(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
            />
            <select
              value={segInput}
              onChange={(e) => setSegInput(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
            >
              <option value="">Unassigned Segment</option>
              {segments.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.segment_code} — {s.name}
                </option>
              ))}
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowMetaEditor(false)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingMeta}
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white"
            >
              <Save className="h-3.5 w-3.5" />
              {savingMeta ? 'Saving...' : 'Save Metadata'}
            </button>
          </div>
        </form>
      )}

      {/* Quick Maintenance Task Creation */}
      {showTaskForm && (
        <form onSubmit={handleCreateTask} className="card-surface p-4 sm:p-5 space-y-3 bg-orange-50/40">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700">
            Create Maintenance Task from Inspection
          </h4>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <input
              required
              type="text"
              value={taskTitle}
              onChange={(e) => setTaskTitle(e.target.value)}
              placeholder="Task Title"
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
            />
            <input
              type="text"
              value={taskAssignee}
              onChange={(e) => setTaskAssignee(e.target.value)}
              placeholder="Assigned Personnel"
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
            />
            <select
              value={taskPriority}
              onChange={(e) => setTaskPriority(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
            >
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="LOW">LOW</option>
            </select>
          </div>
          <input
            type="text"
            value={taskNotes}
            onChange={(e) => setTaskNotes(e.target.value)}
            placeholder="Maintenance instructions or field notes..."
            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowTaskForm(false)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creatingTask}
              className="rounded-xl bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white"
            >
              {creatingTask ? 'Creating...' : 'Create Work Order'}
            </button>
          </div>
        </form>
      )}

      {/* Mode Banner */}
      {isDemo ? (
        <div className="flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs sm:text-sm text-amber-950">
          <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-bold">DEMO MODE PREVIEW:</span> Analyzed via OpenCV heuristic
            preview ({inspection.model_name}) because trained Road Damage Dataset YOLO weights were
            not loaded.
          </div>
        </div>
      ) : (
        <div className="flex items-center gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs sm:text-sm text-emerald-900">
          <Cpu className="h-4.5 w-4.5 text-emerald-600" />
          <span>
            Analyzed with trained YOLO model: <strong>{inspection.model_name}</strong>
          </span>
        </div>
      )}

      {/* KPI Strip: Detections, Condition Index, Priority, Location */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">Detections &amp; Time</p>
          <p className="mt-1 text-2xl font-bold text-slate-900 flex items-center gap-2">
            <Layers className="h-5 w-5 text-blue-600" />
            {inspection.total_detections}
            <span className="text-xs font-normal text-slate-500 flex items-center gap-1 ml-auto">
              <Clock className="h-3.5 w-3.5" /> {inspection.processing_time_ms} ms
            </span>
          </p>
          <p className="text-[11px] text-slate-500 mt-1">
            Damaged Area: {inspection.metadata?.total_damage_area_percent ?? 0}%
          </p>
        </div>

        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase flex items-center gap-1">
            <Gauge className="h-3.5 w-3.5 text-blue-600" />
            Est. Road Condition Index
          </p>
          <div className="mt-1.5 flex items-center justify-between">
            <span className="text-2xl font-bold text-slate-900">
              {inspection.condition_score}/100
            </span>
            <ConditionBadge category={inspection.condition_category} />
          </div>
          <div className="mt-2 h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
            <div
              className={`h-full rounded-full ${condStyle.bar}`}
              style={{ width: `${Math.min(100, inspection.condition_score)}%` }}
            />
          </div>
          <p className="text-[10px] text-slate-400 mt-1">100 = optimal • AI estimate only</p>
        </div>

        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">Repair Priority</p>
          <div className="mt-1.5 flex items-center justify-between">
            <span className="text-2xl font-bold text-slate-900">
              {inspection.priority_score}/100
            </span>
            <PriorityBadge level={inspection.priority_level} />
          </div>
          <p className="text-[11px] text-slate-500 mt-2 truncate">
            Status: <strong>{inspection.maintenance_status}</strong>
          </p>
        </div>

        <div className="card-surface p-4">
          <p className="text-xs font-semibold text-slate-500 uppercase">Location &amp; Segment</p>
          <p className="mt-1 text-xs font-bold text-slate-900 flex items-center gap-1.5 truncate">
            <MapPin className="h-3.5 w-3.5 text-blue-600 shrink-0" />
            {inspection.latitude !== null && inspection.longitude !== null
              ? `${inspection.latitude.toFixed(4)}, ${inspection.longitude.toFixed(4)}`
              : 'No GPS coordinates'}
          </p>
          <p className="text-[11px] text-slate-500 mt-1 truncate">
            {inspection.location_label || 'No location label'}
          </p>
          {inspection.road_segment_id ? (
            <Link
              to={`/segments/${inspection.road_segment_id}`}
              className="mt-1.5 inline-flex items-center gap-1 text-[11px] font-semibold text-blue-600 hover:underline"
            >
              <Route className="h-3 w-3" /> {inspection.road_segment_name}
            </Link>
          ) : (
            <p className="text-[11px] text-slate-400 mt-1">Segment: Unassigned</p>
          )}
        </div>
      </div>

      {/* Image & Explainable AI Viewer */}
      <div className="card-surface p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ImageIcon className="h-4.5 w-4.5 text-blue-600" />
            <h3 className="text-sm font-bold text-slate-900">
              Visual Inspection &amp; Explainable AI Comparison
            </h3>
          </div>
          <div className="inline-flex flex-wrap rounded-xl bg-slate-100 p-1 text-xs font-semibold">
            {[
              { id: 'annotated', label: 'Annotated' },
              { id: 'xai', label: 'Explainable AI' },
              { id: 'original', label: 'Original' },
              { id: 'split', label: 'Side-by-Side' },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                disabled={tab.id === 'xai' && !xaiUrl}
                onClick={() => setViewMode(tab.id)}
                className={`rounded-lg px-3 py-1.5 transition disabled:opacity-40 ${
                  viewMode === tab.id
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {viewMode === 'split' ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="space-y-1.5">
              <p className="text-xs font-semibold text-slate-500">Original Road Image</p>
              <img
                src={origUrl}
                alt="Original road"
                className="w-full max-h-[380px] object-contain rounded-xl border border-slate-200 bg-slate-950/5"
              />
            </div>
            <div className="space-y-1.5">
              <p className="text-xs font-semibold text-slate-500">Annotated Detections</p>
              <img
                src={annUrl}
                alt="Annotated road"
                className="w-full max-h-[380px] object-contain rounded-xl border border-slate-200 bg-slate-950/5"
              />
            </div>
            {xaiUrl && (
              <div className="space-y-1.5">
                <p className="text-xs font-semibold text-slate-500">
                  Explainable AI ({inspection.explanation_method})
                </p>
                <img
                  src={xaiUrl}
                  alt="XAI saliency overlay"
                  className="w-full max-h-[380px] object-contain rounded-xl border border-slate-200 bg-slate-950/5"
                />
              </div>
            )}
          </div>
        ) : (
          <div className="flex justify-center">
            <img
              src={
                viewMode === 'original'
                  ? origUrl
                  : viewMode === 'xai' && xaiUrl
                  ? xaiUrl
                  : annUrl
              }
              alt="Inspection output"
              className="max-h-[500px] w-auto rounded-xl border border-slate-200 bg-slate-950/5 object-contain"
            />
          </div>
        )}

        {inspection.metadata?.xai_note && (
          <div className="rounded-xl border border-indigo-100 bg-indigo-50/70 p-3 text-xs text-indigo-950 flex items-start gap-2">
            <Sparkles className="h-4 w-4 text-indigo-600 shrink-0 mt-0.5" />
            <div>
              <strong>Explainability Method ({inspection.explanation_method}):</strong>{' '}
              {inspection.metadata.xai_note}
            </div>
          </div>
        )}

        <p className="text-xs sm:text-sm text-slate-700 bg-slate-50 rounded-xl p-3 border border-slate-200/70">
          <strong>Inspection Summary:</strong> {inspection.summary}
        </p>
      </div>

      {/* Condition Index & Priority Explainability Panels */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface p-5 space-y-3">
          <h3 className="text-sm font-bold text-slate-900">
            Estimated Road Condition Index Breakdown
          </h3>
          <p className="text-xs text-slate-600 leading-relaxed">
            {inspection.condition_explanation}
          </p>
          <div className="space-y-2">
            {inspection.condition_factors?.map((f) => (
              <div key={f.factor} className="rounded-xl bg-slate-50 border border-slate-100 p-3 text-xs">
                <div className="flex justify-between font-bold text-slate-800">
                  <span>{f.factor}</span>
                  <span>{f.value > 0 ? `+${f.value}` : f.value} pts</span>
                </div>
                <p className="text-slate-500 mt-0.5">{f.description}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="card-surface p-5 space-y-3">
          <h3 className="text-sm font-bold text-slate-900">
            Repair Priority Scoring Breakdown
          </h3>
          <p className="text-xs text-slate-600 leading-relaxed">
            {inspection.priority_explanation}
          </p>
          <div className="space-y-2">
            {inspection.priority_factors?.map((f) => (
              <div key={f.factor} className="rounded-xl bg-slate-50 border border-slate-100 p-3 text-xs">
                <div className="flex justify-between font-bold text-slate-800">
                  <span>{f.factor}</span>
                  <span>+{f.value} pts</span>
                </div>
                <p className="text-slate-500 mt-0.5">{f.description}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Individual Detection Cards */}
      <div className="space-y-4">
        <h3 className="text-base font-bold text-slate-900">
          Detected Damage Regions ({inspection.detections.length})
        </h3>

        {inspection.detections.length === 0 ? (
          <div className="card-surface p-8 text-center">
            <ShieldAlert className="h-10 w-10 text-emerald-500 mx-auto" />
            <h4 className="mt-3 text-sm font-bold text-slate-900">
              No Road Damage Detected Above Threshold
            </h4>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {inspection.detections.map((det, idx) => {
              const sevStyle = getSeverityStyle(det.severity_category);
              const clsStyle = getDamageClassStyle(det.damage_class);
              return (
                <div key={det.id || idx} className="card-surface p-5 space-y-3.5">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className={`rounded-lg border px-2 py-0.5 text-xs font-bold ${clsStyle}`}>
                          {det.damage_class}
                        </span>
                        <h4 className="text-sm font-bold text-slate-900">{det.damage_name}</h4>
                      </div>
                      <p className="text-xs text-slate-500 mt-1">
                        Region #{idx + 1} • BBox [{det.bbox_x1.toFixed(0)}, {det.bbox_y1.toFixed(0)},{' '}
                        {det.bbox_x2.toFixed(0)}, {det.bbox_y2.toFixed(0)}] • Area{' '}
                        {(det.bbox_area_ratio * 100).toFixed(2)}%
                      </p>
                    </div>
                    <SeverityBadge severity={det.severity_category} score={det.severity_score} />
                  </div>

                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div className="rounded-xl bg-slate-50 p-2.5">
                      <div className="flex justify-between font-semibold text-slate-700">
                        <span>Confidence</span>
                        <span>{(det.confidence * 100).toFixed(1)}%</span>
                      </div>
                      <div className="mt-1.5 h-1.5 rounded-full bg-slate-200 overflow-hidden">
                        <div
                          className="h-full bg-blue-600 rounded-full"
                          style={{ width: `${Math.min(100, det.confidence * 100)}%` }}
                        />
                      </div>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-2.5">
                      <div className="flex justify-between font-semibold text-slate-700">
                        <span>Severity</span>
                        <span>{det.severity_score}/100</span>
                      </div>
                      <div className="mt-1.5 h-1.5 rounded-full bg-slate-200 overflow-hidden">
                        <div
                          className={`h-full rounded-full ${sevStyle.bar}`}
                          style={{ width: `${Math.min(100, det.severity_score)}%` }}
                        />
                      </div>
                    </div>
                  </div>

                  {det.classification_rationale && (
                    <div className="rounded-xl bg-indigo-50/60 border border-indigo-100 p-2.5 text-xs text-slate-700">
                      <strong className="text-indigo-900 flex items-center gap-1 mb-0.5">
                        <Eye className="h-3.5 w-3.5" /> Classification Rationale
                      </strong>
                      {det.classification_rationale}
                    </div>
                  )}

                  {det.severity_factors?.length > 0 && (
                    <div className="grid grid-cols-2 gap-2">
                      {det.severity_factors.map((f) => (
                        <div
                          key={f.factor}
                          className="rounded-lg border border-slate-100 bg-slate-50/70 px-2.5 py-1.5 text-[11px]"
                        >
                          <span className="text-slate-500">{f.factor}: </span>
                          <span className="font-bold text-slate-800">+{f.contribution}</span>
                        </div>
                      ))}
                    </div>
                  )}

                  <div className="rounded-xl border border-blue-100 bg-blue-50/60 p-3 text-xs text-slate-700">
                    <p className="font-bold text-blue-900 flex items-center gap-1.5 mb-1">
                      <Wrench className="h-3.5 w-3.5" />
                      Preliminary Maintenance Recommendation
                    </p>
                    <p className="leading-relaxed">{det.recommendation}</p>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-slate-100/80 p-4 text-xs text-slate-600">
        <strong>Disclaimer:</strong> {inspection.disclaimer}
      </div>
    </div>
  );
}
