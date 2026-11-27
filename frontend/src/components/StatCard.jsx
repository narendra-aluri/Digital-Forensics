import React from 'react';
import { ArrowUpRight, ArrowDownRight } from 'lucide-react';

export default function StatCard({
  icon: Icon,
  title,
  value,
  change,
  isPositive,
  subtext,
  loading = false,
  color = 'cyan',
}) {
  const colorMap = {
    cyan: 'text-cyan-400 bg-cyan-950/40 border-cyan-800/40',
    blue: 'text-blue-400 bg-blue-950/40 border-blue-800/40',
    purple: 'text-purple-400 bg-purple-950/40 border-purple-800/40',
    emerald: 'text-emerald-400 bg-emerald-950/40 border-emerald-800/40',
    amber: 'text-amber-400 bg-amber-950/40 border-amber-800/40',
    rose: 'text-rose-400 bg-rose-950/40 border-rose-800/40',
  };

  const selectedColor = colorMap[color] || colorMap.cyan;

  if (loading) {
    return (
      <div className="rounded-xl border border-gray-800 bg-[#0d1526] p-5 shadow-lg animate-pulse">
        <div className="flex items-center justify-between">
          <div className="h-4 w-24 bg-gray-700/60 rounded"></div>
          <div className="w-10 h-10 rounded-lg bg-gray-700/50"></div>
        </div>
        <div className="mt-4 h-8 w-16 bg-gray-700/80 rounded"></div>
        <div className="mt-2 h-3 w-32 bg-gray-800 rounded"></div>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-gray-800/80 bg-[#0d1526] p-5 shadow-lg hover:border-gray-700 transition-all duration-200">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-gray-400 tracking-wider uppercase font-mono">{title}</span>
        {Icon && (
          <div className={`p-2.5 rounded-lg border ${selectedColor}`}>
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>

      <div className="mt-3 flex items-baseline gap-2">
        <span className="text-3xl font-extrabold text-white tracking-tight font-mono">
          {value !== undefined && value !== null ? value : 0}
        </span>
        {change !== undefined && (
          <span
            className={`inline-flex items-center text-xs font-semibold font-mono ${
              isPositive ? 'text-emerald-400' : 'text-rose-400'
            }`}
          >
            {isPositive ? <ArrowUpRight className="w-3.5 h-3.5 mr-0.5" /> : <ArrowDownRight className="w-3.5 h-3.5 mr-0.5" />}
            {change}
          </span>
        )}
      </div>

      {subtext && <p className="mt-1 text-xs text-gray-400 font-sans">{subtext}</p>}
    </div>
  );
}
