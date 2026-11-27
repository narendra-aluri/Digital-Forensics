import React from 'react';
import { Loader2 } from 'lucide-react';

export default function LoadingSpinner({ message = 'Loading forensic data...', size = 'md', className = '' }) {
  const sizeClasses = {
    sm: 'w-4 h-4',
    md: 'w-8 h-8',
    lg: 'w-12 h-12',
  };

  return (
    <div className={`flex flex-col items-center justify-center p-8 text-center ${className}`}>
      <Loader2 className={`${sizeClasses[size] || sizeClasses.md} text-cyan-400 animate-spin mb-3`} />
      {message && <p className="text-sm font-medium text-gray-400 tracking-wide font-mono">{message}</p>}
    </div>
  );
}
