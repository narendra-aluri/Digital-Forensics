import React from 'react';

export default function PageHeader({ title, subtitle, actionButton, badge }) {
  return (
    <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-gray-800/80 mb-6">
      <div>
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-bold tracking-tight text-white font-mono">{title}</h1>
          {badge}
        </div>
        {subtitle && <p className="text-sm text-gray-400 mt-1">{subtitle}</p>}
      </div>
      {actionButton && <div className="flex items-center gap-3 flex-shrink-0">{actionButton}</div>}
    </div>
  );
}
