import { ArrowRight, Cpu, Database, FileText, Layers, ShieldAlert, Wrench } from 'lucide-react';

const ARCHITECTURE_STEPS = [
  'User / Highway Inspector',
  'React + Vite Frontend',
  'FastAPI REST API',
  'Image Validation & Preprocessing',
  'YOLO Deep Learning Model',
  'Damage Detection (D00/D10/D20/D40)',
  'Severity Assessment Engine',
  'Maintenance Recommendation Engine',
  'SQLite Database',
  'Dashboard / Analytics / PDF Reports',
];

const TECH_STACK = [
  { name: 'Python & FastAPI', role: 'REST API, Pydantic validation, async file handling' },
  { name: 'YOLO & PyTorch', role: 'Ultralytics object detection & transfer learning' },
  { name: 'OpenCV & Pillow', role: 'Image validation, preprocessing, bounding-box rendering' },
  { name: 'React, Vite & Tailwind', role: 'Responsive Smart-City SaaS dashboard UI' },
  { name: 'SQLite & SQLAlchemy', role: 'Persistent relational inspection & detection storage' },
  { name: 'Recharts & ReportLab', role: 'Interactive analytics visualizations & PDF export' },
];

export default function AboutPage() {
  return (
    <div className="space-y-6">
      {/* Header Card */}
      <div className="rounded-2xl bg-navy-900 text-white p-6 sm:p-8 shadow-lg">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-600/20 border border-blue-500/40 px-3 py-1 text-xs font-semibold text-blue-300">
          Capstone Engineering Project
        </span>
        <h2 className="mt-3 text-xl sm:text-2xl font-extrabold tracking-tight">
          Intelligent Highway Road Damage Detection and Severity Assessment Using Deep Learning
        </h2>
        <p className="mt-2 text-sm text-slate-300 max-w-3xl leading-relaxed">
          RoadGuard AI automates highway surface inspection by combining YOLO-based object
          detection, explainable multi-factor severity estimation, dynamic maintenance
          recommendations, persistent SQLite logging, and ReportLab PDF reporting.
        </p>
      </div>

      {/* Problem & Proposed System */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="card-surface p-6 space-y-2.5">
          <div className="flex items-center gap-2 text-red-600 font-bold text-sm">
            <ShieldAlert className="h-4.5 w-4.5" /> Problem Statement
          </div>
          <p className="text-sm text-slate-600 leading-relaxed">
            Manual road damage inspection across extensive highway networks is time-consuming,
            inconsistent across human surveyors, labor-intensive, and difficult to scale. Delayed
            detection of cracks and potholes accelerates structural pavement failure and increases
            repair costs and road-user hazards.
          </p>
        </div>

        <div className="card-surface p-6 space-y-2.5">
          <div className="flex items-center gap-2 text-blue-600 font-bold text-sm">
            <Cpu className="h-4.5 w-4.5" /> Proposed System
          </div>
          <p className="text-sm text-slate-600 leading-relaxed">
            RoadGuard AI provides an end-to-end inspection workflow where engineers upload road
            images, automatically localize D00/D10/D20/D40 damages, receive an explainable
            0–100 preliminary severity score and maintenance recommendation, track history over
            time, and export standardized PDF reports.
          </p>
        </div>
      </div>

      {/* System Architecture Flow */}
      <div className="card-surface p-6 space-y-4">
        <div className="flex items-center gap-2 text-slate-900 font-bold text-base">
          <Layers className="h-5 w-5 text-blue-600" /> System Architecture Pipeline
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {ARCHITECTURE_STEPS.map((step, idx) => (
            <div key={step} className="flex items-center gap-2">
              <div className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-semibold text-slate-800 shadow-sm">
                <span className="text-blue-600 mr-1.5">{idx + 1}.</span>
                {step}
              </div>
              {idx < ARCHITECTURE_STEPS.length - 1 && (
                <ArrowRight className="h-4 w-4 text-slate-400 shrink-0" />
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Methodology & Tech Stack */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface p-6 space-y-3">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Wrench className="h-4.5 w-4.5 text-blue-600" /> Methodology
          </h3>
          <ol className="space-y-2 text-sm text-slate-600 list-decimal list-inside">
            <li>Image acquisition (JPG, JPEG, PNG, WEBP road surface photos).</li>
            <li>Validation &amp; preprocessing (format, size, resolution, EXIF normalization).</li>
            <li>Deep learning detection (YOLO bounding-box localization &amp; confidence scoring).</li>
            <li>Damage classification into D00, D10, D20, and D40 categories.</li>
            <li>Explainable severity estimation (damage type, relative area, confidence, density).</li>
            <li>Dynamic maintenance recommendation generation &amp; database persistence.</li>
            <li>Analytics aggregation and ReportLab PDF report generation.</li>
          </ol>
        </div>

        <div className="card-surface p-6 space-y-3">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Database className="h-4.5 w-4.5 text-blue-600" /> Technologies Used
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {TECH_STACK.map((tech) => (
              <div key={tech.name} className="rounded-xl border border-slate-200/80 bg-slate-50 p-3">
                <p className="text-xs font-bold text-slate-900">{tech.name}</p>
                <p className="text-[11px] text-slate-500 mt-0.5">{tech.role}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Limitations & Disclaimer */}
      <div className="card-surface p-6 border-amber-200 bg-amber-50/50 space-y-2">
        <h3 className="text-sm font-bold text-amber-950 flex items-center gap-2">
          <FileText className="h-4.5 w-4.5 text-amber-600" /> Limitations &amp; Engineering Disclaimer
        </h3>
        <p className="text-xs sm:text-sm text-amber-900/90 leading-relaxed">
          Image-based severity assessment (0–100) is an AI-assisted preliminary surface estimate
          derived from visual bounding boxes and heuristic risk weights. Computer vision on 2D
          RGB imagery cannot independently measure physical crack depth, rutting depth, sub-base
          moisture, or structural pavement capacity. All generated severity ratings and maintenance
          recommendations must be verified by qualified road maintenance professionals prior to field
          intervention.
        </p>
      </div>
    </div>
  );
}
