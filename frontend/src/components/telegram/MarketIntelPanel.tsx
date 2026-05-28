'use client';

import React, { useState, useEffect } from 'react';
import { API } from '@/lib/api';

export function MarketIntelPanel() {
  const [intel, setIntel] = useState<any>(null);
  const [groups, setGroups] = useState<any[]>([]);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const resIntel = await fetch(API.url('/api/telegram/intelligence'));
        const dataIntel = await resIntel.json();
        if (dataIntel.status === 'ok') setIntel(dataIntel.intelligence);

        const resGroups = await fetch(API.url('/api/telegram/groups'));
        const dataGroups = await resGroups.json();
        if (dataGroups.status === 'ok') setGroups(dataGroups.groups);
      } catch (e) {
        console.error(e);
      }
    };
    fetchData();
  }, []);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      
      {/* Market Intel Column */}
      <div className="lg:col-span-2 space-y-6">
        <h3 className="text-lg font-bold text-slate-200">Global Telegram Consensus</h3>
        
        {intel ? (
          <div className="bg-card rounded-xl border border-card-border shadow-xl overflow-hidden p-6 space-y-6">
            
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-slate-400 mb-1">Overall Sentiment</p>
                <div className="flex items-center space-x-3">
                  <span className={`text-2xl font-black tracking-tight ${intel.overall_sentiment === 'BULLISH' ? 'text-green-400' : intel.overall_sentiment === 'BEARISH' ? 'text-red-400' : 'text-yellow-400'}`}>
                    {intel.overall_sentiment}
                  </span>
                  <div className="px-3 py-1 bg-slate-900 rounded-full text-xs font-mono text-slate-400 border border-slate-700">
                    Bullish Ratio: <span className="text-white">{intel.bullish_ratio}%</span>
                  </div>
                </div>
              </div>
              <div className="text-right">
                <p className="text-sm text-slate-400 mb-1">Fear & Greed Index</p>
                <div className="text-3xl font-bold text-white">{intel.fear_greed_score}</div>
              </div>
            </div>

            <div>
              <p className="text-sm text-slate-400 mb-2">Most Discussed Assets</p>
              <div className="flex flex-wrap gap-2">
                {intel.top_assets?.map((asset: string) => (
                  <span key={asset} className="px-3 py-1.5 bg-indigo-900/30 text-indigo-300 rounded border border-indigo-700/50 text-sm font-medium">
                    {asset}
                  </span>
                ))}
              </div>
            </div>

            <div className="bg-slate-900/50 rounded-lg p-4 border border-slate-700/50">
              <h4 className="text-sm font-semibold text-slate-300 mb-2 flex items-center">
                <svg className="w-4 h-4 mr-2 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 10V3L4 14h7v7l9-11h-7z"></path></svg>
                AI Executive Summary
              </h4>
              <p className="text-slate-400 text-sm leading-relaxed">{intel.ai_summary}</p>
            </div>

            <div>
              <p className="text-sm text-slate-400 mb-3">Dominant Narratives</p>
              <ul className="space-y-2">
                {intel.narratives?.map((narr: string, i: number) => (
                  <li key={i} className="flex items-start">
                    <span className="text-blue-500 mr-2">•</span>
                    <span className="text-sm text-slate-300">{narr}</span>
                  </li>
                ))}
              </ul>
            </div>

          </div>
        ) : (
          <div className="bg-card rounded-xl border border-card-border p-8 text-center text-slate-500">
            Awaiting 24h data aggregation by Market Intel Engine...
          </div>
        )}
      </div>

      {/* Leaderboard Column */}
      <div className="space-y-6">
        <h3 className="text-lg font-bold text-slate-200">Group Analytics</h3>
        <div className="bg-card rounded-xl border border-card-border shadow-xl overflow-hidden">
          <ul className="divide-y divide-card-border">
            {groups.map((g, i) => (
              <li key={g.chat_id} className="p-4 flex items-center justify-between hover:bg-slate-700/30 transition-colors">
                <div className="flex items-center space-x-3">
                  <div className="w-6 text-center font-bold text-slate-500 text-sm">#{i + 1}</div>
                  <div>
                    <p className="font-semibold text-slate-200 text-sm truncate max-w-[150px]">{g.chat_name}</p>
                    <p className="text-xs text-slate-500">{g.signal_count} signals tracked</p>
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-sm font-bold text-green-400">{g.win_rate}% Win Rate</div>
                  <div className="text-xs text-slate-400">Acc: {g.accuracy}%</div>
                </div>
              </li>
            ))}
            {groups.length === 0 && (
              <li className="p-6 text-center text-slate-500 text-sm">No group data available yet.</li>
            )}
          </ul>
        </div>
      </div>

    </div>
  );
}
