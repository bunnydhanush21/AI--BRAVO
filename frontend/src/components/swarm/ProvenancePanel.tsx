import React from 'react';
import { useSwarmStore } from '../../store/swarmStore';
import { X, ExternalLink, Network, FileText } from 'lucide-react';

export default function ProvenancePanel() {
  const provenanceData = useSwarmStore((state) => state.provenanceData);
  const setProvenance = useSwarmStore((state) => state.setProvenance);

  if (!provenanceData) return null;

  return (
    <div className="fixed top-0 right-0 h-screen w-96 bg-slate-900 border-l border-slate-700 shadow-2xl transform transition-transform z-50 flex flex-col">
      {/* Header */}
      <div className="flex justify-between items-center p-4 border-b border-slate-700 bg-slate-800">
        <h2 className="text-white font-semibold flex items-center">
          <Network className="w-5 h-5 mr-2 text-indigo-400" />
          Intelligence Provenance
        </h2>
        <button 
          onClick={() => setProvenance(null)}
          className="text-slate-400 hover:text-white transition-colors"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Content Body */}
      <div className="flex-1 p-5 overflow-y-auto">
        <div className="mb-6">
          <p className="text-xs text-slate-500 uppercase tracking-wider font-semibold mb-1">Source ID</p>
          <p className="text-slate-300 font-mono text-sm bg-slate-800 p-2 rounded border border-slate-700 break-all">
            {typeof provenanceData === 'string' ? provenanceData : provenanceData.id}
          </p>
        </div>

        {/* Mock Data Display (In reality, fetch from backend via ID) */}
        <div className="mb-6">
          <p className="text-xs text-slate-500 uppercase tracking-wider font-semibold mb-2 flex items-center">
            <FileText className="w-4 h-4 mr-1"/> Raw Extraction Data
          </p>
          <div className="bg-slate-950 p-4 rounded border border-slate-800 text-slate-400 text-sm font-mono whitespace-pre-wrap">
            {/* Mocked visualization of raw context */}
            {`{
  "source_type": "telegram_alpha_group",
  "raw_text": "Buy BTC now. Orderblock holds at 63.5k.",
  "extracted_by": "Local Llama 3 (M5)",
  "confidence_score": 88
}`}
          </div>
        </div>

        <button className="w-full py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded font-medium flex items-center justify-center transition-colors">
          View Original Source <ExternalLink className="w-4 h-4 ml-2" />
        </button>
      </div>
    </div>
  );
}
