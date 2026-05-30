import React, { useState } from 'react';
import { Card } from '@/components/ui/Card';
import { cn } from '@/components/ui/Card';
import { Send, Bot, User } from 'lucide-react';

const SUGGESTIONS = [
  'Analyze EUR/USD setup right now',
  'Best entry for Gold today?',
  'Bitcoin price outlook & key levels',
  'Review my risk management'
];

export function AIModule() {
  const [messages, setMessages] = useState([
    {
      role: 'ai',
      content: '👋 Welcome to AI Bravo V2!\n\nI am your expert AI trading assistant powered by the ATLAS multi-agent debate engine.\n\nI can help you with:\n• Live market analysis & trade setups\n• Risk management & position sizing\n• Technical & fundamental analysis\n• Execution via MT5'
    }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const handleSend = () => {
    if (!input.trim() || isLoading) return;
    
    setMessages(prev => [...prev, { role: 'user', content: input }]);
    setInput('');
    setIsLoading(true);

    // Simulate backend websocket/REST call to ATLAS
    setTimeout(() => {
      setMessages(prev => [...prev, { 
        role: 'ai', 
        content: 'I have engaged the ATLAS debate engine (Technical vs Sentiment). The consensus suggests that the current market structure is forming a consolidation pattern. I am waiting for the breakout signal to execute via MT5.' 
      }]);
      setIsLoading(false);
    }, 1500);
  };

  return (
    <div className="flex flex-col gap-4 animate-in fade-in duration-300 h-full max-h-[800px]">
      <h1 className="text-2xl font-bold tracking-tight">🤖 AI Trading Co-Pilot</h1>

      <Card className="flex flex-col flex-1 min-h-[500px]">
        <div className="flex-1 overflow-y-auto pr-2 flex flex-col gap-4 mb-4">
          {messages.map((m, i) => (
            <div key={i} className={cn("flex gap-3", m.role === 'user' && "flex-row-reverse")}>
              <div className={cn(
                "w-8 h-8 rounded-full flex items-center justify-center shrink-0",
                m.role === 'ai' ? "bg-gradient-to-br from-primary to-purple-600 shadow-lg text-white" : "bg-[#1a2840] text-muted"
              )}>
                {m.role === 'ai' ? <Bot size={16} /> : <User size={16} />}
              </div>
              <div className={cn(
                "p-3 rounded-2xl max-w-[80%] text-sm leading-relaxed whitespace-pre-wrap shadow-sm",
                m.role === 'ai' ? "bg-[#1a2840] text-[#e2e8f0] rounded-tl-sm" : "bg-primary text-white rounded-tr-sm"
              )}>
                {m.content}
              </div>
            </div>
          ))}
          {isLoading && (
            <div className="flex gap-3">
              <div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0 bg-gradient-to-br from-primary to-purple-600 shadow-lg text-white">
                <Bot size={16} />
              </div>
              <div className="p-3 rounded-2xl max-w-[80%] text-sm leading-relaxed whitespace-pre-wrap shadow-sm bg-[#1a2840] text-muted rounded-tl-sm">
                Engaging ATLAS agents<span className="animate-pulse">...</span>
              </div>
            </div>
          )}
        </div>

        <div className="border-t border-card-border pt-4">
          <div className="flex flex-wrap gap-2 mb-3">
            {SUGGESTIONS.map(s => (
              <button
                key={s}
                onClick={() => setInput(s)}
                className="bg-[#1a2840] hover:bg-card-border border border-[#1e3050] hover:border-primary transition-colors text-muted hover:text-[#e2e8f0] px-3 py-1.5 rounded-full text-xs"
              >
                {s}
              </button>
            ))}
          </div>
          <div className="flex gap-2 relative">
            <input
              type="text"
              className="flex-1 pl-4 pr-12"
              placeholder="Ask anything about trading, markets, strategies..."
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleSend()}
            />
            <button
              onClick={handleSend}
              disabled={isLoading || !input.trim()}
              className="absolute right-1 top-1 bottom-1 w-8 flex items-center justify-center bg-primary hover:bg-blue-600 rounded text-white disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Send size={14} />
            </button>
          </div>
        </div>
      </Card>
    </div>
  );
}
