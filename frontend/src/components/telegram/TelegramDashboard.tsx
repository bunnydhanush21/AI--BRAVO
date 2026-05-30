'use client';

import React, { useState } from 'react';
import { LiveMessageFeed } from './LiveMessageFeed';
import { SignalVerificationGrid } from './SignalVerificationGrid';
import { MarketIntelPanel } from './MarketIntelPanel';

export function TelegramDashboardModule() {
  const [activeTab, setActiveTab] = useState('signals');

  return (
    <div className="flex flex-col h-full bg-background text-foreground overflow-hidden">
      <div className="flex-none bg-card border-b border-card-border px-6 py-4 flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold bg-gradient-to-r from-blue-400 to-indigo-400 bg-clip-text text-transparent">Telegram Intelligence Engine</h2>
          <p className="text-sm text-slate-400">Real-time NLP signal extraction & validation</p>
        </div>
        <div className="flex space-x-2">
          <button 
            onClick={() => setActiveTab('signals')}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${activeTab === 'signals' ? 'bg-primary text-white' : 'bg-secondary text-slate-300 hover:bg-slate-600'}`}
          >
            Verified Signals
          </button>
          <button 
            onClick={() => setActiveTab('live')}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${activeTab === 'live' ? 'bg-primary text-white' : 'bg-secondary text-slate-300 hover:bg-slate-600'}`}
          >
            Live Message Feed
          </button>
          <button 
            onClick={() => setActiveTab('intel')}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${activeTab === 'intel' ? 'bg-primary text-white' : 'bg-secondary text-slate-300 hover:bg-slate-600'}`}
          >
            Market Intelligence
          </button>
        </div>
      </div>
      
      <div className="flex-1 overflow-auto p-6">
        {activeTab === 'signals' && <SignalVerificationGrid />}
        {activeTab === 'live' && <LiveMessageFeed />}
        {activeTab === 'intel' && <MarketIntelPanel />}
      </div>
    </div>
  );
}
