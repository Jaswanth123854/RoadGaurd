import { AlertTriangle, CheckCircle2, Cpu } from 'lucide-react';

export default function ModelStatusBanner({ health, compact = false }) {
  if (!health) return null;

  const isTrained = health.inference_mode === 'TRAINED_MODEL' && health.model_loaded;

  if (compact) {
    return (
      <div
        className={`rounded-xl px-3 py-2.5 text-xs border ${
          isTrained
            ? 'bg-emerald-950/60 border-emerald-700/50 text-emerald-200'
            : 'bg-amber-950/60 border-amber-600/50 text-amber-200'
        }`}
      >
        <div className="flex items-center gap-2 font-semibold">
          <span
            className={`h-2 w-2 rounded-full ${
              isTrained ? 'bg-emerald-400' : 'bg-amber-400 animate-pulse'
            }`}
          />
          <span>{isTrained ? 'Trained YOLO Model' : 'DEMO MODE Active'}</span>
        </div>
        <p className="mt-1 text-[11px] text-slate-300 leading-snug">
          {isTrained
            ? health.model_name
            : 'No trained RDD weights loaded. Using CV heuristic preview.'}
        </p>
      </div>
    );
  }

  if (isTrained) {
    return (
      <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50/80 px-4 py-3 text-sm text-emerald-900">
        <CheckCircle2 className="h-5 w-5 text-emerald-600 shrink-0 mt-0.5" />
        <div>
          <p className="font-semibold">Trained Deep Learning Model Active — {health.model_name}</p>
          <p className="text-xs text-emerald-700 mt-0.5">
            Running Road Damage Dataset (RDD) YOLO object detection at confidence threshold{' '}
            {Math.round((health.confidence_threshold || 0.25) * 100)}%.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-950">
      <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
      <div className="flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-md bg-amber-200/80 px-2 py-0.5 text-xs font-bold text-amber-950">
            <Cpu className="h-3.5 w-3.5" /> DEMO MODE
          </span>
          <span className="font-semibold">
            Trained RDD YOLO weights not found — heuristic preview mode enabled
          </span>
        </div>
        <p className="text-xs text-amber-900/85 mt-1 leading-relaxed">
          Predictions currently come from a deterministic OpenCV surface-contrast heuristic so you can
          test the full upload, severity scoring, history, and PDF pipeline. Place fine-tuned weights at{' '}
          <code className="rounded bg-amber-100 px-1 py-0.5 font-mono text-[11px]">
            backend/weights/rdd_yolov8.pt
          </code>{' '}
          (see <code className="rounded bg-amber-100 px-1 py-0.5 font-mono text-[11px]">training/README.md</code>)
          to switch to genuine YOLO deep learning inference.
        </p>
      </div>
    </div>
  );
}
