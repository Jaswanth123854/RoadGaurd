export function formatDateTime(isoString) {
  if (!isoString) return '—';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return new Intl.DateTimeFormat('en-US', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

export function formatShortDate(isoString) {
  if (!isoString) return '—';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: '2-digit',
  }).format(date);
}

export function getSeverityStyle(severity) {
  switch ((severity || '').toUpperCase()) {
    case 'HIGH':
      return {
        badge: 'bg-red-50 text-red-700 border-red-200',
        dot: 'bg-red-500',
        bar: 'bg-red-500',
        text: 'text-red-600',
        hex: '#EF4444',
      };
    case 'MEDIUM':
      return {
        badge: 'bg-orange-50 text-orange-700 border-orange-200',
        dot: 'bg-orange-500',
        bar: 'bg-orange-500',
        text: 'text-orange-600',
        hex: '#F97316',
      };
    case 'LOW':
      return {
        badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
        dot: 'bg-emerald-500',
        bar: 'bg-emerald-500',
        text: 'text-emerald-600',
        hex: '#22C55E',
      };
    default:
      return {
        badge: 'bg-slate-100 text-slate-600 border-slate-200',
        dot: 'bg-slate-400',
        bar: 'bg-slate-400',
        text: 'text-slate-600',
        hex: '#64748B',
      };
  }
}

export function getConditionStyle(category) {
  switch ((category || '').toUpperCase()) {
    case 'GOOD':
      return {
        badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
        bar: 'bg-emerald-500',
        text: 'text-emerald-700',
      };
    case 'FAIR':
      return {
        badge: 'bg-blue-50 text-blue-700 border-blue-200',
        bar: 'bg-blue-500',
        text: 'text-blue-700',
      };
    case 'POOR':
      return {
        badge: 'bg-orange-50 text-orange-700 border-orange-200',
        bar: 'bg-orange-500',
        text: 'text-orange-700',
      };
    case 'CRITICAL':
      return {
        badge: 'bg-red-50 text-red-700 border-red-200',
        bar: 'bg-red-500',
        text: 'text-red-700',
      };
    default:
      return {
        badge: 'bg-slate-100 text-slate-700 border-slate-200',
        bar: 'bg-slate-400',
        text: 'text-slate-700',
      };
  }
}

export function getPriorityStyle(priority) {
  switch ((priority || '').toUpperCase()) {
    case 'CRITICAL':
      return 'bg-red-600 text-white border-red-700';
    case 'HIGH':
      return 'bg-orange-100 text-orange-800 border-orange-300';
    case 'MEDIUM':
      return 'bg-amber-50 text-amber-800 border-amber-200';
    case 'LOW':
    default:
      return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  }
}

export function getDamageClassStyle(code) {
  switch ((code || '').toUpperCase()) {
    case 'D40':
      return 'bg-red-50 text-red-700 border-red-200';
    case 'D20':
      return 'bg-orange-50 text-orange-700 border-orange-200';
    case 'D10':
      return 'bg-cyan-50 text-cyan-700 border-cyan-200';
    case 'D00':
    default:
      return 'bg-blue-50 text-blue-700 border-blue-200';
  }
}
