import React from 'react';

const BADGE_VARIANTS = {
  high: 'bg-red-500/10 text-red-400 border-red-500/30',
  critical: 'bg-red-600/20 text-red-400 border-red-500/50',
  medium: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
  low: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
  success: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
  completed: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
  error: 'bg-rose-500/10 text-rose-400 border-rose-500/30',
  failed: 'bg-rose-500/10 text-rose-400 border-rose-500/30',
  pending: 'bg-yellow-500/10 text-yellow-400 border-yellow-500/30',
  processing: 'bg-blue-500/10 text-blue-400 border-blue-500/30 animate-pulse',
  running: 'bg-blue-500/10 text-blue-400 border-blue-500/30 animate-pulse',
  info: 'bg-cyan-500/10 text-cyan-400 border-cyan-500/30',
  recovered: 'bg-purple-500/10 text-purple-400 border-purple-500/30',
  default: 'bg-gray-800 text-gray-300 border-gray-700',
};

export default function Badge({ children, variant = 'default', size = 'sm', className = '' }) {
  const normVariant = typeof variant === 'string' ? variant.toLowerCase() : 'default';
  const colorClass = BADGE_VARIANTS[normVariant] || BADGE_VARIANTS.default;

  const sizeClass = size === 'xs' 
    ? 'px-1.5 py-0.5 text-[10px]' 
    : size === 'md'
    ? 'px-3 py-1 text-xs'
    : 'px-2.5 py-0.5 text-xs';

  return (
    <span
      className={`inline-flex items-center font-medium rounded-full border tracking-wide uppercase font-mono ${colorClass} ${sizeClass} ${className}`}
    >
      {children}
    </span>
  );
}
