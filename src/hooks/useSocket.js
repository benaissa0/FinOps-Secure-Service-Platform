import { useState, useEffect, useRef } from 'react';
import { io } from 'socket.io-client';
import { MOCK_KPIS, MOCK_AGENTS, MOCK_ACTIVITIES, MOCK_ALERTS } from '../services/api';

const SIMULATED_ACTIONS = [
  { agent: 'Sales Agent', agentKey: 'sales', action: 'Generated personalized bond portfolio recommendation for Lead #391' },
  { agent: 'Security Gateway', agentKey: 'security', action: 'Validated token signature for high-velocity transfer request' },
  { agent: 'Payment Agent', agentKey: 'payment', action: 'Dispatched automated escrow release after multi-sig consensus' },
  { agent: 'Customer Intel', agentKey: 'intel', action: 'Sentiment score shifted to 98% positive following instant credit approval' },
  { agent: 'Strategy Agent', agentKey: 'strategy', action: 'Re-routed load balancing to Sales Agent cluster' },
  { agent: 'Analyst Agent', agentKey: 'analyst', action: 'Calculated Value-at-Risk (VaR): Current portfolio exposure nominal' },
  { agent: 'Security Gateway', agentKey: 'security', action: 'Scanned 14 API endpoints for prompt injection evasion attempts' },
];

export const useSocket = (serverUrl = 'http://localhost:3000') => {
  const [isConnected, setIsConnected] = useState(false);
  const [events, setEvents] = useState(MOCK_ACTIVITIES);
  const [latestKpis, setLatestKpis] = useState(MOCK_KPIS);
  const [agentStatuses, setAgentStatuses] = useState(MOCK_AGENTS);
  const [alerts, setAlerts] = useState(MOCK_ALERTS);

  const socketRef = useRef(null);

  useEffect(() => {
    let socket;
    try {
      socket = io(serverUrl, {
        reconnectionAttempts: 2,
        timeout: 3000,
        transports: ['websocket', 'polling'],
      });

      socketRef.current = socket;

      socket.on('connect', () => {
        setIsConnected(true);
      });

      socket.on('disconnect', () => {
        setIsConnected(false);
      });

      socket.on('connect_error', () => {
        setIsConnected(false);
      });

      // Subscriptions
      socket.on('agent_activity', (newActivity) => {
        setEvents((prev) => [
          {
            id: `act_${Date.now()}_${Math.random()}`,
            timestamp: 'Just now',
            ...newActivity,
          },
          ...prev.slice(0, 49),
        ]);
      });

      socket.on('payment_event', (paymentData) => {
        setLatestKpis((prev) => ({
          ...prev,
          simulatedRevenue: prev.simulatedRevenue + (paymentData.amount || 1000),
        }));
      });

      socket.on('security_event', (secEvent) => {
        setAlerts((prev) => [
          {
            id: `alt_${Date.now()}`,
            timestamp: 'Just now',
            resolved: false,
            ...secEvent,
          },
          ...prev,
        ]);
      });

      socket.on('kpi_update', (kpis) => {
        setLatestKpis((prev) => ({ ...prev, ...kpis }));
      });

      socket.on('strategy_update', (agentUpdates) => {
        setAgentStatuses((prev) =>
          prev.map((agent) => {
            const found = agentUpdates.find((u) => u.id === agent.id);
            return found ? { ...agent, ...found } : agent;
          })
        );
      });
    } catch (e) {
      console.warn('Socket.io connection disabled or not reachable. Running on simulated live stream mode.');
      setIsConnected(false);
    }

    // Graceful Live Simulation Heartbeat (Runs regardless to keep demo dynamic)
    const interval = setInterval(() => {
      // Pick random simulated action
      const randomAction = SIMULATED_ACTIONS[Math.floor(Math.random() * SIMULATED_ACTIONS.length)];
      const newEvent = {
        id: `sim_${Date.now()}`,
        agent: randomAction.agent,
        agentKey: randomAction.agentKey,
        action: randomAction.action,
        timestamp: 'Just now',
        type: randomAction.agentKey,
      };

      setEvents((prev) => [newEvent, ...prev.slice(0, 49)]);

      // Micro update to KPIs to feel real-time
      setLatestKpis((prev) => ({
        ...prev,
        totalInteractions: prev.totalInteractions + Math.floor(Math.random() * 3),
        simulatedRevenue: prev.simulatedRevenue + (Math.random() > 0.6 ? Math.floor(Math.random() * 450) : 0),
      }));

      // Subtle heartbeat on one agent's message count
      setAgentStatuses((prev) => {
        const idx = Math.floor(Math.random() * prev.length);
        const next = [...prev];
        next[idx] = {
          ...next[idx],
          messagesProcessed: next[idx].messagesProcessed + 1,
        };
        return next;
      });
    }, 7000);

    return () => {
      clearInterval(interval);
      if (socket) {
        socket.disconnect();
      }
    };
  }, [serverUrl]);

  return {
    isConnected,
    events,
    latestKpis,
    agentStatuses,
    alerts,
    setAlerts,
  };
};

export default useSocket;
