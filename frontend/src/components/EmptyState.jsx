import React from 'react';
import { Database } from 'lucide-react';

export default function EmptyState({
  icon: Icon = Database,
  title = 'No records found',
  description = 'There is currently no forensic evidence or activity data available to display.',
  actionLabel,
  onAction,
  className = '',
}) {
  return (
    <div
      className={`flex flex-col items-center justify-center p-12 text-center rounded-xl border border-gray-800 bg-navy-800/40 ${className}`}
    >
      <div className="p-4 rounded-2xl bg-navy-900 border border-gray-700/60 text-cyan-400 mb-4 shadow-inner">
        <Icon className="w-8 h-8" />
      </div>
      <h3 className="text-lg font-semibold text-gray-200 mb-1">{title}</h3>
      <p className="text-sm text-gray-400 max-w-sm mb-6 leading-relaxed">{description}</p>
      {actionLabel && onAction && (
        <button
          onClick={onAction}
          className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold text-sm transition-colors shadow-lg shadow-cyan-950/50"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}
