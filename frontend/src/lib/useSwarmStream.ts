import { useEffect } from 'react';
import { useSwarmStore } from '../store/swarmStore';

export function useSwarmStream() {
  const { addThesis, addLog, addEvolution, isKilled } = useSwarmStore();

  useEffect(() => {
    if (isKilled) return;
    
    // In production, this points to FastAPI WebSocket
    const ws = new WebSocket('ws://localhost:5000/ws');

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        
        if (data.type === 'log') {
          addLog(`[${new Date().toLocaleTimeString()}] ${data.message}`);
        } else if (data.type === 'thesis') {
          addThesis(data.payload);
        } else if (data.type === 'evolution') {
          addEvolution(data.payload);
        }
      } catch (err) {
        console.error("Failed to parse swarm stream:", err);
      }
    };

    return () => ws.close();
  }, [isKilled, addThesis, addLog, addEvolution]);
}
