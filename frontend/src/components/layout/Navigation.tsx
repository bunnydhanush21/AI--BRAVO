'use client';

import React from 'react';
import clsx from 'clsx';

export const TABS = [
  { id: 'dashboard', l: 'Dashboard' },
  { id: 'markets', l: 'Markets' },
  { id: 'analysis', l: 'Analysis' },
  { id: 'news', l: 'News' },
  { id: 'fundamentals', l: 'Fundamentals' },
  { id: 'sentiment', l: 'Sentiment' },
  { id: 'journal', l: 'Journal' },
  { id: 'strategy', l: 'Strategy Builder' },
  { id: 'backtest', l: 'Backtest' },
  { id: 'risk', l: 'Risk / Prop Firm' },
  { id: 'ai', l: 'AI Assistant' },
  { id: 'training', l: '🎛️ AI Training' },
  { id: 'settings', l: '⚙️ Settings' },
  { id: 'telegram', l: '🚀 Telegram Intel' },
];

export function Navigation({ activeTab, setActiveTab }: { activeTab: string, setActiveTab: (t: string) => void }) {
  return (
    <nav className="bg-card border-b border-card-border px-4 py-1.5 flex gap-1 overflow-x-auto sticky top-[61px] z-40 backdrop-blur-md bg-opacity-90">
      {TABS.map((t) => (
        <button
          key={t.id}
          onClick={() => setActiveTab(t.id)}
          className={clsx(
            'px-3 py-1.5 rounded-md text-xs font-semibold whitespace-nowrap transition-all duration-200',
            activeTab === t.id
              ? 'bg-primary text-white shadow-md'
              : 'bg-transparent text-muted hover:bg-[#1a2840] hover:text-[#e2e8f0]'
          )}
        >
          {t.l}
        </button>
      ))}
    </nav>
  );
}
