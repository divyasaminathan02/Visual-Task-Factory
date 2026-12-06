import React from "react";
import { AlertTriangle, Inbox, Loader2 } from "lucide-react";

export function LoadingState({ message = "Loading data from backend..." }) {
  return (
    <div className="flex items-center justify-center gap-2.5 py-12 text-sm text-gray-400 bg-charcoal-800/50 border border-charcoal-700 rounded-xl">
      <Loader2 className="w-4 h-4 animate-spin text-amber-400" />
      <span>{message}</span>
    </div>
  );
}

export function ErrorState({ message, onRetry }) {
  return (
    <div
      role="alert"
      className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 bg-red-500/10 border border-red-500/30 rounded-xl text-sm text-red-200"
    >
      <div className="flex items-center gap-2.5">
        <AlertTriangle className="w-4 h-4 text-red-400 shrink-0" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="px-3 py-1.5 rounded-lg bg-red-500/20 hover:bg-red-500/30 text-xs font-medium text-red-100 border border-red-500/30 self-start sm:self-auto"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-12 px-4 bg-charcoal-800/50 border border-dashed border-charcoal-700 rounded-xl">
      <Inbox className="w-8 h-8 text-gray-500 mb-2" />
      <h3 className="text-sm font-medium text-gray-200">{title}</h3>
      {description && <p className="text-xs text-gray-400 mt-1 max-w-md">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
