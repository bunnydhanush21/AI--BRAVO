import React, { useState, useEffect } from 'react';
import { cn } from '@/components/ui/Card';
import { API } from '@/lib/api';

export function SettingsModule() {
  const [keys, setKeys] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{type: 'success' | 'error', text: string} | null>(null);

  // Group keys logically
  const keyGroups = {
    'LLM: Executive Mastermind': ['GOOGLE_API_KEY', 'OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'GROQ_API_KEY', 'OPENROUTER_API_KEY'],
    'LLM: Local Analysts (Ollama)': ['OLLAMA_FAST_PATH', 'OLLAMA_FAST_MODEL', 'OLLAMA_HOST'],
    'cTrader Engine': ['CTRADER_CLIENT_ID', 'CTRADER_CLIENT_SECRET', 'CTRADER_ACCESS_TOKEN', 'CTRADER_ACCOUNT_ID'],
    'Telegram Signals': ['TELEGRAM_API_ID', 'TELEGRAM_API_HASH'],
    'Bybit Crypto Core': ['BYBIT_API_KEY', 'BYBIT_API_SECRET', 'BYBIT_TESTNET'],
    'Other': ['NEWS_API_KEY']
  };

  const fetchKeys = async () => {
    try {
      const res = await fetch(API.url('/api/settings/keys'));
      if (res.ok) {
        const data = await res.json();
        setKeys(data.keys || {});
      }
    } catch (e) {
      console.error('Failed to fetch keys', e);
      setMessage({ type: 'error', text: 'Failed to connect to backend engine.' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchKeys();
  }, []);

  const handleChange = (k: string, v: string) => {
    setKeys(prev => ({ ...prev, [k]: v }));
  };

  const handleSave = async () => {
    setSaving(true);
    setMessage(null);
    try {
      const res = await fetch(API.url('/api/settings/keys'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(keys)
      });
      if (res.ok) {
        const data = await res.json();
        setMessage({ type: 'success', text: `Successfully updated ${data.updated} keys and applied to running engine.` });
        await fetchKeys(); // Refresh to get masked versions
      } else {
        setMessage({ type: 'error', text: 'Failed to save settings.' });
      }
    } catch (e) {
      console.error(e);
      setMessage({ type: 'error', text: 'Network error while saving settings.' });
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-muted animate-pulse">
        Loading settings...
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 animate-in fade-in duration-300 max-w-4xl mx-auto w-full">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">⚙️ Settings & API Keys</h1>
          <p className="text-sm text-muted mt-1">Manage external integrations and API credentials. Keys are hot-reloaded into the AI engine immediately.</p>
        </div>
        <button 
          onClick={handleSave}
          disabled={saving}
          className={cn(
            "px-6 py-2 rounded-lg font-semibold transition-all shadow-lg",
            saving ? "bg-muted text-muted-foreground cursor-not-allowed" : "bg-primary text-white hover:bg-primary/90 hover:shadow-primary/20"
          )}
        >
          {saving ? 'Saving...' : 'Save & Apply'}
        </button>
      </div>

      {message && (
        <div className={cn("p-4 rounded-lg border", message.type === 'success' ? "bg-success/10 border-success/30 text-success" : "bg-danger/10 border-danger/30 text-danger")}>
          {message.text}
        </div>
      )}

      <div className="grid gap-6">
        {Object.entries(keyGroups).map(([groupName, groupKeys]) => (
          <div key={groupName} className="bg-slate-900/60 backdrop-blur-md border border-white/10 rounded-2xl p-6 shadow-xl">
            <h2 className="text-lg font-bold mb-4 text-cyan-400 border-b border-white/10 pb-2 tracking-widest uppercase">{groupName}</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {groupKeys.map(k => (
                <div key={k} className="flex flex-col gap-1.5">
                  <label className="text-xs font-bold text-slate-400 uppercase tracking-wider">{k.replace(/_/g, ' ')}</label>
                  <input
                    type="text"
                    value={keys[k] || ''}
                    onChange={(e) => handleChange(k, e.target.value)}
                    placeholder={keys[k] === '' ? 'Not set' : ''}
                    className="bg-slate-800/50 backdrop-blur-sm border border-white/5 rounded-lg px-4 py-3 text-sm text-white focus:outline-none focus:border-cyan-500/50 focus:ring-1 focus:ring-cyan-500/50 transition-all font-mono placeholder-slate-600 shadow-inner"
                  />
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
