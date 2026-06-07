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
    <div className="w-full h-full bg-transparent overflow-auto font-mono text-[10px]">
      <div className="flex flex-col">
        {loading ? (
          <div className="p-8 text-center text-slate-400">Intercepting signals...</div>
        ) : (
          <ul className="divide-y divide-[#222]">
            {messages.map((msg, i) => (
              <li key={i} className="px-2 py-1 hover:bg-[#1a1a1a]">
                <div className="flex justify-between items-start mb-0.5">
                  <div className="flex items-center space-x-2">
                    <span className="font-bold text-[#06b6d4]">{msg.chat_name || `Chat ${msg.chat_id}`}</span>
                    <span className="text-[#888] bg-[#222] px-1 rounded-sm">{msg.sender_name}</span>
                  </div>
                  <span className="text-[#666]">{new Date(msg.timestamp).toLocaleTimeString()}</span>
                </div>
                <p className="text-[#ccc] whitespace-pre-wrap">{msg.content}</p>
                {msg.symbols_mentioned && JSON.parse(msg.symbols_mentioned).length > 0 && (
                  <div className="mt-1 flex gap-1">
                    {JSON.parse(msg.symbols_mentioned).map((sym: string, idx: number) => (
                      <span key={idx} className="bg-[#333] text-white px-1 rounded-sm">{sym}</span>
                    ))}
                  </div>
                )}
              </li>
            ))}
            {messages.length === 0 && (
              <li className="p-2 text-center text-[#555]">NO MESSAGES</li>
            )}
          </ul>
        )}
      </div>
    </div>
  );
}
