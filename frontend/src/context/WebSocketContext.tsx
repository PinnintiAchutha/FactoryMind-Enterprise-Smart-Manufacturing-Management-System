import React, { createContext, useContext, useEffect, useState } from "react";

export interface LiveEvent {
  event: string;
  timestamp: string;
  data: Record<string, any>;
}

interface WebSocketContextValue {
  connected: boolean;
  events: LiveEvent[];
}

const WebSocketContext = createContext<WebSocketContextValue>({ connected: false, events: [] });

export const WebSocketProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [connected, setConnected] = useState(false);
  const [events, setEvents] = useState<LiveEvent[]>([]);

  useEffect(() => {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${proto}//${window.location.host}/api/v1/ws/dashboard`;
    let ws: WebSocket | null = null;
    let closedByUser = false;

    try {
      ws = new WebSocket(wsUrl);
      ws.onopen = () => setConnected(true);
      ws.onclose = () => setConnected(false);
      ws.onerror = () => setConnected(false);
      ws.onmessage = (msg) => {
        try {
          const parsed = JSON.parse(msg.data) as LiveEvent;
          if (parsed.event === "pong") return;
          setEvents((prev) => [parsed, ...prev].slice(0, 20));
        } catch {
          // ignore malformed frames
        }
      };
    } catch {
      setConnected(false);
    }

    return () => {
      closedByUser = true;
      if (ws && closedByUser) {
        ws.close();
      }
    };
  }, []);

  return <WebSocketContext.Provider value={{ connected, events }}>{children}</WebSocketContext.Provider>;
};

export function useLiveEvents(): WebSocketContextValue {
  return useContext(WebSocketContext);
}
