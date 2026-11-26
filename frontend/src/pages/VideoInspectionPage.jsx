import { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  Clock,
  FileText,
  Film,
  Loader2,
  Trash2,
  UploadCloud,
  Video,
} from 'lucide-react';
import ConditionBadge from '../components/ConditionBadge';
import ModelStatusBanner from '../components/ModelStatusBanner';
import PriorityBadge from '../components/PriorityBadge';
import SeverityBadge from '../components/SeverityBadge';
import {
  deleteVideo,
  downloadVideoPdf,
  fetchSegments,
  fetchVideoDetail,
  fetchVideos,
  resolveMediaUrl,
  uploadVideoForDetection,
} from '../services/api';
import { formatDateTime } from '../utils/formatters';

export default function VideoInspectionPage({ health }) {
  const inputRef = useRef(null);
  const [videoFile, setVideoFile] = useState(null);
  const [intervalSec, setIntervalSec] = useState(1.0);
  const [confThreshold, setConfThreshold] = useState(0.25);
  const [segments, setSegments] = useState([]);
  const [segmentId, setSegmentId] = useState('');
  const [processing, setProcessing] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [error, setError] = useState('');

  const [history, setHistory] = useState([]);
  const [activeVideo, setActiveVideo] = useState(null);
  const [loadingList, setLoadingList] = useState(true);

  const loadData = async () => {
    setLoadingList(true);
    try {
      const [vids, segs] = await Promise.all([
        fetchVideos(),
        fetchSegments().catch(() => []),
      ]);
      setHistory(vids || []);
      setSegments(segs || []);
      if (vids?.length > 0 && !activeVideo) {
        const detail = await fetchVideoDetail(vids[0].id);
        setActiveVideo(detail);
      }
    } finally {
      setLoadingList(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleAnalyzeVideo = async () => {
    if (!videoFile) {
      setError('Please select a road inspection video (MP4, AVI, MOV, MKV, or WEBM).');
      return;
    }
    if (videoFile.size > 100 * 1024 * 1024) {
      setError('Video exceeds 100 MB limit.');
      return;
    }

    setError('');
    setProcessing(true);
    setUploadPct(0);
    try {
      const result = await uploadVideoForDetection(
        videoFile,
        {
          frame_interval_seconds: intervalSec,
          confidence_threshold: confThreshold,
          road_segment_id: segmentId || null,
        },
        (evt) => {
          if (evt.total) setUploadPct(Math.round((evt.loaded * 100) / evt.total));
        }
      );
      setActiveVideo(result);
      setVideoFile(null);
      const vids = await fetchVideos();
      setHistory(vids || []);
    } catch (err) {
      setError(err?.response?.data?.detail || 'Video inspection failed.');
    } finally {
      setProcessing(false);
    }
  };

  const handleSelectVideo = async (vidId) => {
    const detail = await fetchVideoDetail(vidId);
    setActiveVideo(detail);
  };

  const handleDeleteVideo = async (vidId) => {
    await deleteVideo(vidId);
    if (activeVideo?.id === vidId) setActiveVideo(null);
    const vids = await fetchVideos();
    setHistory(vids || []);
  };

  return (
    <div className="space-y-6">
      <ModelStatusBanner health={health} />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Video Upload Panel */}
        <div className="lg:col-span-2 card-surface p-5 sm:p-6 space-y-4">
          <div>
            <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Video className="h-4.5 w-4.5 text-blue-600" />
              Video-Based Highway Inspection
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Streams MP4/MOV/AVI/WEBM videos frame-by-frame with configurable sampling intervals to
              avoid excessive memory usage.
            </p>
          </div>

          <div
            onClick={() => inputRef.current?.click()}
            className="cursor-pointer rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50/70 hover:border-blue-400 p-8 text-center transition"
          >
            <input
              ref={inputRef}
              type="file"
              accept=".mp4,.avi,.mov,.mkv,.webm,video/*"
              className="hidden"
              onChange={(e) => {
                setVideoFile(e.target.files?.[0] || null);
                setError('');
              }}
            />
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-100 text-blue-600">
              <UploadCloud className="h-6 w-6" />
            </div>
            <p className="mt-3 text-sm font-semibold text-slate-800">
              {videoFile ? videoFile.name : 'Click to select highway dashcam or inspection video'}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              {videoFile
                ? `${(videoFile.size / (1024 * 1024)).toFixed(2)} MB selected`
                : 'Supports MP4, MOV, AVI, MKV, WEBM up to 100 MB'}
            </p>
          </div>

          {error && (
            <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-red-600" />
              <span>{error}</span>
            </div>
          )}
        </div>

        {/* Sampling Controls */}
        <div className="card-surface p-5 sm:p-6 flex flex-col justify-between space-y-5">
          <div className="space-y-4">
            <div>
              <div className="flex justify-between text-xs font-semibold text-slate-700 mb-1.5">
                <span>Frame Sampling Interval</span>
                <span className="rounded bg-blue-50 px-2 py-0.5 text-blue-700">{intervalSec}s</span>
              </div>
              <input
                type="range"
                min="0.5"
                max="5.0"
                step="0.5"
                value={intervalSec}
                onChange={(e) => setIntervalSec(parseFloat(e.target.value))}
                className="w-full accent-blue-600"
              />
              <p className="text-[11px] text-slate-400 mt-1">
                Extracts 1 frame every {intervalSec}s (capped at 60 frames/video).
              </p>
            </div>

            <div>
              <div className="flex justify-between text-xs font-semibold text-slate-700 mb-1.5">
                <span>Confidence Threshold</span>
                <span className="rounded bg-blue-50 px-2 py-0.5 text-blue-700">
                  {Math.round(confThreshold * 100)}%
                </span>
              </div>
              <input
                type="range"
                min="0.10"
                max="0.85"
                step="0.05"
                value={confThreshold}
                onChange={(e) => setConfThreshold(parseFloat(e.target.value))}
                className="w-full accent-blue-600"
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-700 block mb-1">
                Road Segment (Optional)
              </label>
              <select
                value={segmentId}
                onChange={(e) => setSegmentId(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              >
                <option value="">Unassigned</option>
                {segments.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.segment_code} — {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="space-y-2.5">
            {processing && (
              <div className="space-y-1">
                <div className="flex justify-between text-xs text-slate-600">
                  <span>Extracting &amp; analyzing frames...</span>
                  <span>{uploadPct}%</span>
                </div>
                <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className="h-full bg-blue-600 transition-all"
                    style={{ width: `${Math.max(15, uploadPct)}%` }}
                  />
                </div>
              </div>
            )}
            <button
              type="button"
              disabled={processing || !videoFile}
              onClick={handleAnalyzeVideo}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {processing ? (
                <>
                  <Loader2 className="h-4.5 w-4.5 animate-spin" /> Processing Video...
                </>
              ) : (
                <>
                  <Film className="h-4.5 w-4.5" /> Analyze Video
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Active Video Results */}
      {activeVideo && (
        <div className="card-surface p-5 sm:p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-base font-bold text-slate-900">{activeVideo.id}</h3>
                <SeverityBadge
                  severity={activeVideo.overall_severity}
                  score={activeVideo.overall_severity_score}
                />
                <ConditionBadge
                  score={activeVideo.condition_score}
                  category={activeVideo.condition_category}
                />
                <PriorityBadge
                  level={activeVideo.priority_level}
                  score={activeVideo.priority_score}
                />
              </div>
              <p className="text-xs text-slate-500 mt-1">
                {activeVideo.filename} • {activeVideo.duration_seconds}s @ {activeVideo.fps} FPS •{' '}
                {activeVideo.analyzed_frames_count} frames analyzed
              </p>
            </div>
            <button
              type="button"
              onClick={() => downloadVideoPdf(activeVideo.id)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              <FileText className="h-4 w-4" />
              Download Video PDF
            </button>
          </div>

          <p className="text-xs sm:text-sm text-slate-700 bg-slate-50 rounded-xl p-3 border border-slate-200/70">
            {activeVideo.summary}
          </p>

          {/* Category Counts */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {Object.entries(activeVideo.category_counts || {}).map(([cls, cnt]) => (
              <div key={cls} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                <p className="text-xs font-semibold text-slate-500">{cls}</p>
                <p className="text-xl font-bold text-slate-900">{cnt}</p>
              </div>
            ))}
          </div>

          {/* Annotated Video Player (if MP4 generated) */}
          {activeVideo.annotated_video_url && (
            <div className="space-y-2">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Annotated Video Sequence
              </p>
              <video
                controls
                src={resolveMediaUrl(activeVideo.annotated_video_url)}
                className="w-full max-h-[420px] rounded-xl border border-slate-200 bg-black"
              />
            </div>
          )}

          {/* Sampled Frames Gallery */}
          <div className="space-y-2">
            <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Sampled Frame Detections ({activeVideo.frames?.length || 0})
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {activeVideo.frames?.map((fr) => (
                <div
                  key={fr.id}
                  className="rounded-xl border border-slate-200 overflow-hidden bg-white"
                >
                  <img
                    src={resolveMediaUrl(fr.annotated_frame_url)}
                    alt={`Frame ${fr.frame_index}`}
                    className="h-40 w-full object-cover bg-slate-100"
                  />
                  <div className="p-3 flex items-center justify-between text-xs">
                    <div>
                      <p className="font-bold text-slate-900">
                        Frame #{fr.frame_index} ({fr.timestamp_seconds}s)
                      </p>
                      <p className="text-slate-500">{fr.detections_count} detection(s)</p>
                    </div>
                    <SeverityBadge
                      severity={fr.severity_category}
                      score={fr.max_severity_score}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Video History */}
      <div className="card-surface overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-900">Stored Video Inspections</h3>
          {loadingList && <Loader2 className="h-4 w-4 animate-spin text-blue-600" />}
        </div>
        {history.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-500">
            No video inspections stored yet.
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {history.map((v) => (
              <div
                key={v.id}
                className="px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 hover:bg-slate-50"
              >
                <div className="min-w-0">
                  <button
                    type="button"
                    onClick={() => handleSelectVideo(v.id)}
                    className="text-sm font-bold text-blue-600 hover:underline"
                  >
                    {v.id} — {v.filename}
                  </button>
                  <p className="text-xs text-slate-500 flex items-center gap-2 mt-0.5">
                    <Clock className="h-3 w-3" /> {formatDateTime(v.created_at)} •{' '}
                    {v.analyzed_frames_count} frames • {v.total_detections} detections
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <SeverityBadge severity={v.overall_severity} score={v.overall_severity_score} />
                  <button
                    type="button"
                    onClick={() => downloadVideoPdf(v.id)}
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                  >
                    PDF
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteVideo(v.id)}
                    className="rounded-lg border border-red-200 p-1.5 text-red-600 hover:bg-red-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
