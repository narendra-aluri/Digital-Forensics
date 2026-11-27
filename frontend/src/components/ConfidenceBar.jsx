import React from 'react';

export default function ConfidenceBar({ value = 0, showLabel = true, size = 'md' }) {
  // value is between 0 and 1 or 0 and 100
  const normalizedValue = value > 1 ? Math.min(100, Math.max(0, value)) : Math.min(100, Math.max(0, value * 100));
  const rounded = Math.round(normalizedValue);

  let barColor = 'bg-cyan-500';
  let textColor = 'text-cyan-400';

  if (rounded >= 80) {
    barColor = 'bg-emerald-500';
    textColor = 'text-emerald-400';
  } else if (rounded >= 50) {
    barColor = 'bg-amber-500';
    textColor = 'text-amber-400';
  } else {
    barColor = 'bg-rose-500';
    textColor = 'text-rose-400';
  }

  const heightClass = size === 'sm' ? 'h-1.5' : size === 'lg' ? 'h-3' : 'h-2';

  return (
    <div className="w-full">
      {showLabel && (
        <div className="flex justify-between items-center mb-1 text-xs font-mono">
          <span className="text-gray-400">Confidence</span>
          <span className={`font-semibold ${textColor}`}>{rounded}%</span>
        </div>
      )}
      <div className={`w-full bg-navy-950 rounded-full overflow-hidden border border-gray-800 ${heightClass}`}>
        <div
          className={`${heightClass} rounded-full transition-all duration-500 ${barColor}`}
          style={{ width: `${rounded}%` }}
        />
      </div>
    </div>
  );
}
