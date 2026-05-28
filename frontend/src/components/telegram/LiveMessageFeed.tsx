'use client';

import React, { useState, useEffect } from 'react';
import { API } from '@/lib/api';

export function LiveMessageFeed() {
  const [messages, setMessages] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchMessages = async () => {
      try {
        const res = await fetch(API.url('/api/telegram/messages'));
        const data = await res.json();
        if (data.status === 'ok') {
          setMessages(data.messages);
        }
      } catch (e) {
        console.error(e);
      } finally {
        setLoading(false);
      }
    };
    
    fetchMessages();
    const interval = setInterval(fetchMessages, 5000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="space-y-4">
      <h3 className="text-lg font-bold text-slate-200">Live Telegram Firehose</h3>
      <div className="bg-card rounded-xl border border-card-border overflow-hidden shadow-xl">
        {loading ? (
          <div className="p-8 text-center text-slate-400">Intercepting signals...</div>
        ) : (
          <ul className="divide-y divide-card-border">
            {messages.map((msg, i) => (
              <li key={i} className="p-4 hover:bg-slate-700/30 transition-colors">
                <div className="flex justify-between items-start mb-2">
                  <div className="flex items-center space-x-2">
                    <span className="font-semibold text-blue-400">{msg.chat_name || `Chat ${msg.chat_id}`}</span>
                    <span className="text-xs text-slate-500 bg-slate-900 px-2 py-0.5 rounded-full">{msg.sender_name}</span>
                  </div>
                  <span className="text-xs text-slate-500">{new Date(msg.timestamp).toLocaleTimeString()}</span>
                </div>
                <p className="text-slate-300 whitespace-pre-wrap text-sm">{msg.content}</p>
                {msg.symbols_mentioned && JSON.parse(msg.symbols_mentioned).length > 0 && (
                  <div className="mt-2 flex gap-2">
                    {JSON.parse(msg.symbols_mentioned).map((sym: string, idx: number) => (
                      <span key={idx} className="text-xs font-mono bg-indigo-900/50 text-indigo-300 px-2 py-0.5 rounded border border-indigo-700/50">{sym}</span>
                    ))}
                  </div>
                )}
              </li>
            ))}
            {messages.length === 0 && (
              <li className="p-8 text-center text-slate-500">No messages in database. Make sure Telethon listener is running.</li>
            )}
          </ul>
        )}
      </div>
    </div>
  );
}
