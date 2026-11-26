import { getConditionStyle } from '../utils/formatters';

export default function ConditionBadge({ score, category, size = 'sm' }) {
  const cat = (category || 'GOOD').toUpperCase();
  const styles = getConditionStyle(cat);
  const sizeClass = size === 'lg' ? 'px-3 py-1.5 text-sm' : 'px-2.5 py-0.5 text-xs';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold ${styles.badge} ${sizeClass}`}
      title="Estimated AI-Based Road Condition Score (100 = optimal, 0 = critical)"
    >
      <span>{cat}</span>
      {typeof score === 'number' && <span className="opacity-80">({score}/100)</span>}
    </span>
  );
}
