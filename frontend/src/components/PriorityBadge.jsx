import { getPriorityStyle } from '../utils/formatters';

export default function PriorityBadge({ level, score, size = 'sm' }) {
  const lbl = (level || 'LOW').toUpperCase();
  const classes = getPriorityStyle(lbl);
  const sizeClass = size === 'lg' ? 'px-3 py-1.5 text-sm' : 'px-2.5 py-0.5 text-xs';

  return (
    <span className={`inline-flex items-center gap-1 rounded-full border font-bold ${classes} ${sizeClass}`}>
      <span>{lbl}</span>
      {typeof score === 'number' && <span className="opacity-80 font-semibold">({score})</span>}
    </span>
  );
}
