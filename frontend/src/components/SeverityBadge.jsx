import { getSeverityStyle } from '../utils/formatters';

export default function SeverityBadge({ severity, score, size = 'sm' }) {
  const label = (severity || 'NONE').toUpperCase();
  const styles = getSeverityStyle(label);
  const sizeClass = size === 'lg' ? 'px-3 py-1.5 text-sm' : 'px-2.5 py-0.5 text-xs';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold ${styles.badge} ${sizeClass}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${styles.dot}`} />
      <span>{label}</span>
      {typeof score === 'number' && label !== 'NONE' && (
        <span className="opacity-75 font-medium">({score})</span>
      )}
    </span>
  );
}
