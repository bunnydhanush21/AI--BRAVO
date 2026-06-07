import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { MessageSquare, Bot, AlertTriangle, CheckCircle, Zap } from 'lucide-react';

interface FeedItem {
  id: string;
  type: 'insight' | 'alert' | 'trade' | 'system';
  timestamp: string;
  content: string;
  agent?: string;
}

export default function IntelligenceFeed({ items }: { items: FeedItem[] }) {
  return (
    <div className="pt-card flex flex-col h-[600px] p-0 overflow-hidden">
      <div className="p-3 border-b border-[#1a2840] flex items-center justify-between">
        <h3 className="font-bold text-[14px] text-white flex items-center">
          <Zap className="w-4 h-4 mr-2 text-[#06b6d4]" />
          AAMIES Live Feed
        </h3>
        <span className="pt-tag pt-tag-g">Active Sync</span>
      </div>
      
      <div className="flex-1 overflow-y-auto p-3 space-y-2 custom-scrollbar">
        <AnimatePresence>
          {items.map((item) => (
            <motion.div
              key={item.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95 }}
              transition={{ duration: 0.2 }}
              className={`p-2.5 rounded-lg border relative overflow-hidden group
                ${item.type === 'trade' ? 'bg-[#22c55e]/10 border-[#22c55e]/30' : ''}
                ${item.type === 'alert' ? 'bg-[#ef4444]/10 border-[#ef4444]/30' : ''}
                ${item.type === 'insight' ? 'bg-[#06b6d4]/10 border-[#06b6d4]/30' : ''}
                ${item.type === 'system' ? 'bg-[#1a2840]/50 border-[#1a2840]' : ''}
              `}
            >
              <div className="flex items-start space-x-2.5 relative z-10">
                <div className="mt-0.5">
                  {item.type === 'trade' && <CheckCircle className="w-4 h-4 text-[#22c55e]" />}
                  {item.type === 'alert' && <AlertTriangle className="w-4 h-4 text-[#ef4444]" />}
                  {item.type === 'insight' && <Bot className="w-4 h-4 text-[#06b6d4]" />}
                  {item.type === 'system' && <MessageSquare className="w-4 h-4 text-[#64748b]" />}
                </div>
                <div className="flex-1">
                  <div className="flex justify-between items-center mb-0.5">
                    <span className={`text-[10px] font-bold uppercase tracking-widest ${
                      item.type === 'trade' ? 'text-[#22c55e]' : 
                      item.type === 'alert' ? 'text-[#ef4444]' : 
                      item.type === 'insight' ? 'text-[#06b6d4]' : 'text-[#64748b]'
                    }`}>
                      {item.agent || 'System Core'}
                    </span>
                    <span className="text-[10px] text-[#64748b]">{item.timestamp}</span>
                  </div>
                  <p className="text-[12px] text-[#e2e8f0] leading-relaxed">{item.content}</p>
                </div>
              </div>
            </motion.div>
          ))}
          {items.length === 0 && (
            <div className="text-center text-[#64748b] mt-10 text-[12px] flex flex-col items-center">
              <Bot className="w-6 h-6 mb-2 opacity-50" />
              Awaiting intelligence sync...
            </div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
