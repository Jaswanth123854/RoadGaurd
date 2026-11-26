import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  Camera,
  CheckCircle2,
  Crosshair,
  Eye,
  FileImage,
  Loader2,
  MapPin,
  Route,
  ScanSearch,
  Sliders,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react';
import ConditionBadge from '../components/ConditionBadge';
import ModelStatusBanner from '../components/ModelStatusBanner';
import SeverityBadge from '../components/SeverityBadge';
import {
  detectBatchImages,
  detectSingleImage,
  fetchSegments,
  resolveMediaUrl,
} from '../services/api';

const ACCEPTED_TYPES = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp'];
const ACCEPTED_EXT_REGEX = /\.(jpe?g|png|webp)$/i;
const MAX_SIZE_BYTES = 10 * 1024 * 1024;
const MAX_FILES = 10;

export default function DetectPage({ health }) {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  const cameraInputRef = useRef(null);

  const [selectedFiles, setSelectedFiles] = useState([]);
  const [dragActive, setDragActive] = useState(false);
  const [confThreshold, setConfThreshold] = useState(0.25);
  const [submitting, setSubmitting] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState('');
  const [batchResult, setBatchResult] = useState(null);

  // Optional GPS & Road Segment association (never required)
  const [latitude, setLatitude] = useState('');
  const [longitude, setLongitude] = useState('');
  const [locationLabel, setLocationLabel] = useState('');
  const [locationSource, setLocationSource] = useState('');
  const [gpsStatus, setGpsStatus] = useState('');
  const [locating, setLocating] = useState(false);
  const [segments, setSegments] = useState([]);
  const [selectedSegmentId, setSelectedSegmentId] = useState('');

  useEffect(() => {
    fetchSegments()
      .then((data) => setSegments(data || []))
      .catch(() => setSegments([]));
  }, []);

  const addFiles = useCallback((incomingList) => {
    setError('');
    setBatchResult(null);
    const incoming = Array.from(incomingList || []);
    if (!incoming.length) return;

    const validationErrors = [];
    const validEntries = [];

    for (const file of incoming) {
      const validMime = ACCEPTED_TYPES.includes(file.type);
      const validExt = ACCEPTED_EXT_REGEX.test(file.name);
      if (!validMime && !validExt) {
        validationErrors.push(`"${file.name}" skipped: only JPG, JPEG, PNG, and WEBP are allowed.`);
        continue;
      }
      if (file.size > MAX_SIZE_BYTES) {
        validationErrors.push(`"${file.name}" skipped: exceeds 10 MB limit.`);
        continue;
      }
      validEntries.push({
        id: `${file.name}-${file.size}-${Math.random().toString(36).slice(2, 8)}`,
        file,
        previewUrl: URL.createObjectURL(file),
      });
    }

    if (validationErrors.length > 0) {
      setError(validationErrors.join(' '));
    }

    setSelectedFiles((prev) => {
      const merged = [...prev, ...validEntries];
      if (merged.length > MAX_FILES) {
        setError(`Maximum ${MAX_FILES} images can be analyzed per batch.`);
        merged.slice(MAX_FILES).forEach((e) => URL.revokeObjectURL(e.previewUrl));
        return merged.slice(0, MAX_FILES);
      }
      return merged;
    });
  }, []);

  const removeFile = (id) => {
    setSelectedFiles((prev) => {
      const target = prev.find((item) => item.id === id);
      if (target) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((item) => item.id !== id);
    });
  };

  const clearAll = () => {
    selectedFiles.forEach((item) => URL.revokeObjectURL(item.previewUrl));
    setSelectedFiles([]);
    setError('');
    setBatchResult(null);
  };

  const handleUseBrowserGps = () => {
    if (!navigator.geolocation) {
      setGpsStatus('Browser geolocation is not supported on this device. Enter coordinates manually.');
      return;
    }
    setLocating(true);
    setGpsStatus('Requesting location permission...');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(pos.coords.latitude.toFixed(6));
        setLongitude(pos.coords.longitude.toFixed(6));
        setLocationSource('GEOLOCATION');
        setGpsStatus(`Captured device GPS (±${Math.round(pos.coords.accuracy)}m accuracy).`);
        setLocating(false);
      },
      (geoErr) => {
        setGpsStatus(
          `GPS permission declined or unavailable (${geoErr.message}). You can still analyze images without GPS or enter coordinates manually.`
        );
        setLocating(false);
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const handleAnalyze = async () => {
    if (selectedFiles.length === 0) {
      setError('Please select or capture at least one road image to analyze.');
      return;
    }

    const hasLat = latitude.trim() !== '';
    const hasLng = longitude.trim() !== '';
    if (hasLat !== hasLng) {
      setError('Please provide both Latitude and Longitude, or clear both to skip GPS.');
      return;
    }

    let parsedLat = null;
    let parsedLng = null;
    if (hasLat && hasLng) {
      parsedLat = parseFloat(latitude);
      parsedLng = parseFloat(longitude);
      if (
        Number.isNaN(parsedLat) ||
        Number.isNaN(parsedLng) ||
        parsedLat < -90 ||
        parsedLat > 90 ||
        parsedLng < -180 ||
        parsedLng > 180
      ) {
        setError('GPS coordinates must be valid numbers (Lat -90..90, Lng -180..180).');
        return;
      }
    }

    setError('');
    setSubmitting(true);
    setUploadProgress(0);
    setBatchResult(null);

    const options = {
      latitude: parsedLat,
      longitude: parsedLng,
      location_label: locationLabel.trim() || null,
      location_source: parsedLat !== null ? locationSource || 'MANUAL' : null,
      road_segment_id: selectedSegmentId || null,
    };

    try {
      const progressCb = (evt) => {
        if (evt.total) {
          setUploadProgress(Math.round((evt.loaded * 100) / evt.total));
        }
      };

      if (selectedFiles.length === 1) {
        const result = await detectSingleImage(
          selectedFiles[0].file,
          confThreshold,
          progressCb,
          options
        );
        navigate(`/inspections/${result.id}`, { state: { inspection: result } });
        return;
      }

      const files = selectedFiles.map((item) => item.file);
      const batch = await detectBatchImages(files, confThreshold, progressCb, options);
      setBatchResult(batch);
    } catch (err) {
      setError(
        err?.response?.data?.detail ||
          'Road damage detection failed. Please check that the FastAPI backend is running.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <ModelStatusBanner health={health} />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Upload & Mobile Camera Capture */}
        <div className="lg:col-span-2 card-surface p-5 sm:p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-bold text-slate-900">Upload or Capture Road Imagery</h3>
              <p className="text-xs text-slate-500 mt-1">
                Single or batch upload (JPG, JPEG, PNG, WEBP up to 10 MB) with mobile camera support.
              </p>
            </div>
            <button
              type="button"
              onClick={() => cameraInputRef.current?.click()}
              className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-3.5 py-2.5 text-xs font-semibold text-white hover:bg-slate-800 transition touch-manipulation"
            >
              <Camera className="h-4 w-4" />
              Capture Camera Photo
            </button>
            <input
              ref={cameraInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={(e) => {
                addFiles(e.target.files);
                e.target.value = '';
              }}
            />
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              e.stopPropagation();
              setDragActive(false);
              addFiles(e.dataTransfer.files);
            }}
            onClick={() => fileInputRef.current?.click()}
            className={`cursor-pointer rounded-2xl border-2 border-dashed p-8 text-center transition ${
              dragActive
                ? 'border-blue-500 bg-blue-50/70'
                : 'border-slate-300 bg-slate-50/60 hover:border-blue-400 hover:bg-slate-50'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
              className="hidden"
              onChange={(e) => {
                addFiles(e.target.files);
                e.target.value = '';
              }}
            />
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-100 text-blue-600">
              <UploadCloud className="h-7 w-7" />
            </div>
            <p className="mt-3 text-sm font-semibold text-slate-800">
              Drag &amp; drop road images here, or tap to browse
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Up to {MAX_FILES} images per batch • Min 64×64 px • Max 10 MB per file
            </p>
          </div>

          {error && (
            <div className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs sm:text-sm text-red-800">
              <AlertCircle className="h-4.5 w-4.5 shrink-0 mt-0.5 text-red-600" />
              <span>{error}</span>
            </div>
          )}

          {selectedFiles.length > 0 && (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Queued Images ({selectedFiles.length})
                </p>
                <button
                  type="button"
                  onClick={clearAll}
                  disabled={submitting}
                  className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:text-red-700 disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Clear all
                </button>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {selectedFiles.map((item) => (
                  <div
                    key={item.id}
                    className="group relative rounded-xl border border-slate-200 bg-slate-50 overflow-hidden"
                  >
                    <img
                      src={item.previewUrl}
                      alt={item.file.name}
                      className="h-32 w-full object-cover"
                    />
                    <button
                      type="button"
                      disabled={submitting}
                      onClick={(e) => {
                        e.stopPropagation();
                        removeFile(item.id);
                      }}
                      className="absolute top-2 right-2 rounded-full bg-slate-900/75 p-1.5 text-white hover:bg-red-600 transition"
                      aria-label="Remove image"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                    <div className="p-2 bg-white border-t border-slate-200">
                      <p className="text-xs font-medium text-slate-800 truncate">{item.file.name}</p>
                      <p className="text-[11px] text-slate-400">
                        {(item.file.size / 1024).toFixed(1)} KB
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Settings + Optional GPS + Segment Panel */}
        <div className="card-surface p-5 sm:p-6 flex flex-col justify-between space-y-5">
          <div className="space-y-5">
            <div className="flex items-center gap-2.5">
              <div className="rounded-xl bg-slate-100 p-2 text-slate-700">
                <Sliders className="h-4.5 w-4.5" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-slate-900">Inspection Options</h3>
                <p className="text-xs text-slate-500">Confidence, optional GPS &amp; segment</p>
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between text-xs font-semibold text-slate-700 mb-1.5">
                <span>Confidence Threshold</span>
                <span className="rounded-md bg-blue-50 px-2 py-0.5 text-blue-700">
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
                className="w-full accent-blue-600 cursor-pointer"
              />
            </div>

            {/* Optional Road Segment Link */}
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                <Route className="h-3.5 w-3.5 text-blue-600" />
                Road Segment (Optional)
              </label>
              <select
                value={selectedSegmentId}
                onChange={(e) => setSelectedSegmentId(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs focus:bg-white focus:border-blue-500 focus:outline-none"
              >
                <option value="">Unassigned (Standalone Inspection)</option>
                {segments.map((seg) => (
                  <option key={seg.id} value={seg.id}>
                    {seg.segment_code} — {seg.name}
                  </option>
                ))}
              </select>
            </div>

            {/* Optional GPS Coordinates */}
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                  <MapPin className="h-3.5 w-3.5 text-blue-600" />
                  GPS Location (Optional)
                </span>
                <button
                  type="button"
                  onClick={handleUseBrowserGps}
                  disabled={locating}
                  className="inline-flex items-center gap-1 rounded-lg bg-white border border-slate-200 px-2.5 py-1 text-[11px] font-semibold text-blue-700 hover:bg-blue-50 transition"
                >
                  <Crosshair className="h-3 w-3" />
                  {locating ? 'Locating...' : 'Use Device GPS'}
                </button>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  step="any"
                  placeholder="Latitude"
                  value={latitude}
                  onChange={(e) => {
                    setLatitude(e.target.value);
                    setLocationSource('MANUAL');
                  }}
                  className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
                />
                <input
                  type="number"
                  step="any"
                  placeholder="Longitude"
                  value={longitude}
                  onChange={(e) => {
                    setLongitude(e.target.value);
                    setLocationSource('MANUAL');
                  }}
                  className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
                />
              </div>

              <input
                type="text"
                placeholder="Location label (e.g. NH-44 KM 112)"
                value={locationLabel}
                onChange={(e) => setLocationLabel(e.target.value)}
                className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
              />

              {gpsStatus && <p className="text-[11px] text-slate-600 leading-snug">{gpsStatus}</p>}
            </div>
          </div>

          <div className="space-y-3">
            {submitting && (
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs font-medium text-slate-600">
                  <span>Running detection &amp; XAI pipeline...</span>
                  <span>{uploadProgress}%</span>
                </div>
                <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className="h-full bg-blue-600 transition-all duration-300"
                    style={{ width: `${Math.max(15, uploadProgress)}%` }}
                  />
                </div>
              </div>
            )}

            <button
              type="button"
              disabled={submitting || selectedFiles.length === 0}
              onClick={handleAnalyze}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white shadow-md shadow-blue-600/20 hover:bg-blue-700 transition disabled:opacity-50 disabled:cursor-not-allowed touch-manipulation"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4.5 w-4.5 animate-spin" />
                  <span>Analyzing Road Surface...</span>
                </>
              ) : (
                <>
                  <ScanSearch className="h-4.5 w-4.5" />
                  <span>
                    {selectedFiles.length > 1
                      ? `Analyze ${selectedFiles.length} Images`
                      : 'Start Damage Detection'}
                  </span>
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Batch Results */}
      {batchResult && (
        <div className="card-surface p-5 sm:p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-5 w-5 text-emerald-600" />
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  Batch Inspection Complete ({batchResult.processed_count} processed
                  {batchResult.failed_count > 0 ? `, ${batchResult.failed_count} failed` : ''})
                </h3>
                <p className="text-xs text-slate-500">
                  Saved with Condition Index, Repair Priority, and Explainable AI visualizations.
                </p>
              </div>
            </div>
            <Link
              to="/history"
              className="rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Open History
            </Link>
          </div>

          {batchResult.errors?.length > 0 && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800 space-y-1">
              {batchResult.errors.map((err, idx) => (
                <p key={idx}>
                  <strong>{err.filename}:</strong> {err.error}
                </p>
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {batchResult.inspections.map((insp) => (
              <div
                key={insp.id}
                className="rounded-2xl border border-slate-200 overflow-hidden bg-white flex flex-col justify-between"
              >
                <div>
                  <img
                    src={resolveMediaUrl(insp.annotated_image_url)}
                    alt={insp.filename}
                    className="h-44 w-full object-cover bg-slate-100"
                  />
                  <div className="p-4 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-slate-900">{insp.id}</span>
                      <SeverityBadge
                        severity={insp.overall_severity}
                        score={insp.overall_severity_score}
                      />
                    </div>
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-slate-500 truncate flex items-center gap-1 max-w-[140px]">
                        <FileImage className="h-3.5 w-3.5" /> {insp.filename}
                      </span>
                      <ConditionBadge score={insp.condition_score} category={insp.condition_category} />
                    </div>
                    <p className="text-xs text-slate-700">{insp.summary}</p>
                  </div>
                </div>
                <div className="px-4 pb-4">
                  <Link
                    to={`/inspections/${insp.id}`}
                    className="w-full inline-flex items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800 transition"
                  >
                    <Eye className="h-3.5 w-3.5" />
                    View Results &amp; XAI
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
