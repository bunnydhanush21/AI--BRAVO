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
    'LLM Providers': ['OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'GOOGLE_API_KEY', 'GROQ_API_KEY', 'OPENROUTER_API_KEY', 'APIFREELLM_API_KEY'],
    'MT5 Account': ['MT5_LOGIN', 'MT5_PASSWORD', 'MT5_SERVER'],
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
          <div key={groupName} className="bg-[#0f1929] border border-card-border rounded-xl p-6 shadow-sm">
            <h2 className="text-lg font-semibold mb-4 text-white/90 border-b border-card-border pb-2">{groupName}</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {groupKeys.map(k => (
                <div key={k} className="flex flex-col gap-1.5">
                  <label className="text-xs font-medium text-muted uppercase tracking-wider">{k.replace(/_/g, ' ')}</label>
                  <input
                    type="text"
                    value={keys[k] || ''}
                    onChange={(e) => handleChange(k, e.target.value)}
                    placeholder={keys[k] === '' ? 'Not set' : ''}
                    className="bg-[#1a2332] border border-card-border rounded-md px-3 py-2 text-sm text-white focus:outline-none focus:border-primary/50 focus:ring-1 focus:ring-primary/50 transition-all font-mono placeholder-muted/50"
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
