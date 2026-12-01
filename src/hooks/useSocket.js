import { useState, useEffect, useRef } from 'react';
import { io } from 'socket.io-client';
import { MOCK_KPIS, MOCK_AGENTS, MOCK_ACTIVITIES, MOCK_ALERTS, getAgentStatus } from '../services/api';

const demoMode = import.meta.env.VITE_DEMO_MODE === 'true';

const SIMULATION_CONTEXTS = [
  { customer: 'Nadia Okafor', business: 'Atelier Noma', caseId: 'CASE-4187', amount: 18500 },
  { customer: 'Jonas Meyer', business: 'Meyer Solar Works', caseId: 'CASE-4192', amount: 42000 },
  { customer: 'Priya Shah', business: 'Northstar Foods', caseId: 'CASE-4201', amount: 7600 },
  { customer: 'Luis Herrera', business: 'Cedar & Co.', caseId: 'CASE-4214', amount: 118000 },
  { customer: 'Amara Diallo', business: 'Kora Logistics', caseId: 'CASE-4220', amount: 26500 },
];

const AGENT_ACTIONS = {
  sales: [
    ({ customer, business, amount }) => `Preparing a ${formatCurrency(amount)} working-capital offer for ${customer} at ${business}`,
    ({ customer, amount }) => `Comparing two repayment options for ${customer}; preferred facility is ${formatCurrency(amount)}`,
    ({ customer, business }) => `Following up with ${customer} after reviewing ${business}'s seasonal cash-flow notes`,
  ],
  intel: [
    ({ customer, business }) => `Updated cash-flow profile for ${customer} after reviewing ${business}'s latest statements`,
    ({ customer }) => `Confidence moved to 89% after matching ${customer}'s consented business and KYC records`,
    ({ customer, caseId }) => `Flagged one missing document in ${caseId} for ${customer} before eligibility review`,
  ],
  strategy: [
    ({ caseId }) => `Sequenced ${caseId}: Intel complete, Analyst next, human review remains conditional`,
    ({ customer, caseId }) => `Rebalanced priority for ${caseId} after a new document arrived from ${customer}`,
    ({ caseId }) => `Held ${caseId} at eligibility while the payment risk signal is reconciled`,
  ],
  analyst: [
    ({ customer, amount }) => `Stress-tested repayment capacity for ${customer} against a ${formatCurrency(amount)} facility`,
    ({ business }) => `Recalculated 90-day liquidity forecast for ${business}; buffer remains above policy minimum`,
    ({ caseId }) => `Compared baseline and cautious scenarios for ${caseId}; variance is within the approved band`,
  ],
  payment: [
    ({ customer, amount }) => `Reserved a mock escrow instruction for ${customer}; ${formatCurrency(amount)} awaits approval rules`,
    ({ caseId }) => `Reconciled settlement status for ${caseId}; no funds moved without operator confirmation`,
    ({ customer }) => `Verified beneficiary details for ${customer} before generating a non-executable payment preview`,
  ],
  security: [
    ({ customer, caseId }) => `Reviewed session signals for ${customer} in ${caseId}; no policy violation found`,
    ({ caseId }) => `Validated signed request metadata for ${caseId} and refreshed its capability scope`,
    ({ customer }) => `Sanitized an unusual instruction in ${customer}'s chat before it reached downstream agents`,
  ],
};

function formatCurrency(amount) {
  return `$${amount.toLocaleString('en-US')}`;
}

function createSimulatedAction() {
  const agentKeys = Object.keys(AGENT_ACTIONS);
  const agentKey = agentKeys[Math.floor(Math.random() * agentKeys.length)];
  const context = SIMULATION_CONTEXTS[Math.floor(Math.random() * SIMULATION_CONTEXTS.length)];
  const templates = AGENT_ACTIONS[agentKey];
  const action = templates[Math.floor(Math.random() * templates.length)](context);
  const agent = MOCK_AGENTS.find((candidate) => candidate.id === agentKey);

  return {
    agent: agent.name,
    agentKey,
    action,
    context,
  };
}

export const useSocket = (serverUrl = import.meta.env.VITE_SOCKET_URL) => {
  const [isConnected, setIsConnected] = useState(false);
  const [events, setEvents] = useState(demoMode ? MOCK_ACTIVITIES : []);
  const [latestKpis, setLatestKpis] = useState(demoMode ? MOCK_KPIS : null);
  const [agentStatuses, setAgentStatuses] = useState(demoMode ? MOCK_AGENTS : []);
  const [alerts, setAlerts] = useState(demoMode ? MOCK_ALERTS : []);

  const socketRef = useRef(null);

  useEffect(() => {
    let socket;
    let liveAgentRefresh;
    if (!demoMode) {
      const refreshAgents = () => {
        getAgentStatus().then(setAgentStatuses).catch(() => setAgentStatuses([]));
      };
      refreshAgents();
      liveAgentRefresh = setInterval(refreshAgents, 5000);
    }

    if (serverUrl) {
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
        setIsConnected(false);
      }
    }

    if (!demoMode) {
      return () => {
        clearInterval(liveAgentRefresh);
        if (socket) socket.disconnect();
      };
    }

    // Demo-only heartbeat; live mode reads backend state instead.
    const interval = setInterval(() => {
      const randomAction = createSimulatedAction();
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

      // Keep the visible agent card in sync with the activity feed.
      setAgentStatuses((prev) => {
        const next = prev.map((agent) => {
          if (agent.id !== randomAction.agentKey) return agent;

          return {
            ...agent,
            lastAction: randomAction.action,
            messagesProcessed: agent.messagesProcessed + 1,
            processingTime: `${Math.max(38, Math.round((Number.parseInt(agent.processingTime, 10) || 100) * (0.9 + Math.random() * 0.2)))}ms`,
          };
        });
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
