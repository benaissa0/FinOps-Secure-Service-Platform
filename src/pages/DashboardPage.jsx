import React, { useState, useEffect } from 'react';
import { Box, Grid, Fade, Grow } from '@mui/material';
import ForumIcon from '@mui/icons-material/Forum';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import MonetizationOnIcon from '@mui/icons-material/MonetizationOn';
import MoodIcon from '@mui/icons-material/Mood';
import SecurityIcon from '@mui/icons-material/Security';
import HowToVoteIcon from '@mui/icons-material/HowToVote';

import KpiCard from '../components/dashboard/KpiCard';
import AgentStatusPanel from '../components/dashboard/AgentStatusPanel';
import ConversionChart from '../components/dashboard/ConversionChart';
import RevenueChart from '../components/dashboard/RevenueChart';
import PaymentTracker from '../components/dashboard/PaymentTracker';
import SecurityAlerts from '../components/dashboard/SecurityAlerts';
import HumanApprovalQueue from '../components/dashboard/HumanApprovalQueue';
import LiveActivityFeed from '../components/dashboard/LiveActivityFeed';

import {
  getKPIs,
  getPayments,
  getAlerts,
  getHumanQueue,
  getAgentStatus,
} from '../services/api';

export default function DashboardPage({ socketData }) {
  const [kpis, setKpis] = useState(socketData?.latestKpis || null);
  const [agents, setAgents] = useState(socketData?.agentStatuses || []);
  const [payments, setPayments] = useState([]);
  const [alerts, setAlerts] = useState(socketData?.alerts || []);
  const [queue, setQueue] = useState([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    const fetchData = async () => {
      const [kpiRes, agentRes, paymentRes, alertRes, queueRes] = await Promise.all([
        getKPIs(),
        getAgentStatus(),
        getPayments(),
        getAlerts(),
        getHumanQueue(),
      ]);

      setKpis(socketData?.latestKpis || kpiRes);
      setAgents(socketData?.agentStatuses?.length ? socketData.agentStatuses : agentRes);
      setPayments(paymentRes);
      setAlerts(socketData?.alerts?.length ? socketData.alerts : alertRes);
      setQueue(queueRes);
      setLoaded(true);
    };

    fetchData();
  }, []);

  // Sync with live socket data when updated
  useEffect(() => {
    if (socketData?.latestKpis) {
      setKpis(socketData.latestKpis);
    }
  }, [socketData?.latestKpis]);

  useEffect(() => {
    if (socketData?.agentStatuses) {
      setAgents(socketData.agentStatuses);
    }
  }, [socketData?.agentStatuses]);

  useEffect(() => {
    if (socketData?.alerts) {
      setAlerts(socketData.alerts);
    }
  }, [socketData?.alerts]);

  const handleQueueUpdated = (paymentId, decision) => {
    setQueue((prev) => prev.filter((item) => item.paymentId !== paymentId));
    setPayments((prev) =>
      prev.map((p) =>
        p.id === paymentId
          ? { ...p, status: decision === 'approved' ? 'Success' : 'Blocked' }
          : p
      )
    );
  };

  const handleResolveAlert = (alertId) => {
    setAlerts((prev) =>
      prev.map((a) => (a.id === alertId ? { ...a, resolved: true } : a))
    );
  };

  const activeAlertsCount = alerts.filter((a) => !a.resolved).length;

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 3.5, pb: 4 }}>
      {/* Row 1: 4 Key Executive Performance Indicators */}
      <Grow in timeout={500}>
        <Grid container spacing={2.5}>
          <Grid item xs={12} sm={6} md={3}>
            <KpiCard
              title="Total Interactions"
              value={kpis?.totalInteractions || 14820}
              icon={ForumIcon}
              color="#7c3aed"
              trend="up"
              trendValue={kpis?.interactionsTrend || 12.5}
            />
          </Grid>

          <Grid item xs={12} sm={6} md={3}>
            <KpiCard
              title="Conversion Rate"
              value={kpis?.conversionRate || 68.4}
              unit="%"
              icon={TrendingUpIcon}
              color="#06b6d4"
              trend="up"
              trendValue={kpis?.conversionTrend || 4.2}
            />
          </Grid>

          <Grid item xs={12} sm={6} md={3}>
            <KpiCard
              title="Simulated Revenue"
              value={kpis?.simulatedRevenue || 428950}
              unit="$"
              icon={MonetizationOnIcon}
              color="#10b981"
              trend="up"
              trendValue={kpis?.revenueTrend || 18.7}
            />
          </Grid>

          <Grid item xs={12} sm={6} md={3}>
            <KpiCard
              title="Satisfaction Score"
              value={kpis?.satisfactionScore || 94.8}
              unit="%"
              icon={MoodIcon}
              color="#a78bfa"
              trend="up"
              trendValue={kpis?.satisfactionTrend || 1.6}
            />
          </Grid>
        </Grid>
      </Grow>

      {/* Row 2: 2 Secondary KPI Cards (Security Alerts & Pending Approvals) */}
      <Grow in timeout={700}>
        <Grid container spacing={2.5}>
          <Grid item xs={12} sm={6}>
            <KpiCard
              title="Security Gateway Threats"
              value={activeAlertsCount}
              unit="incidents"
              icon={SecurityIcon}
              color="#ef4444"
              trend={activeAlertsCount > 2 ? 'up' : 'down'}
              trendValue={28.4}
            />
          </Grid>

          <Grid item xs={12} sm={6}>
            <KpiCard
              title="Pending Human Approvals"
              value={queue.length}
              unit="in queue"
              icon={HowToVoteIcon}
              color="#f59e0b"
              trend={queue.length > 0 ? 'up' : 'down'}
              trendValue={14.2}
            />
          </Grid>
        </Grid>
      </Grow>

      {/* Row 3: Conversion Funnel (60%) + Autonomous Agents Status (40%) */}
      <Fade in timeout={900}>
        <Grid container spacing={2.5}>
          <Grid item xs={12} lg={7}>
            <ConversionChart />
          </Grid>
          <Grid item xs={12} lg={5}>
            <AgentStatusPanel agents={agents} />
          </Grid>
        </Grid>
      </Fade>

      {/* Row 4: Escrow Revenue Volume (50%) + Settlement Tracker (50%) */}
      <Fade in timeout={1100}>
        <Grid container spacing={2.5}>
          <Grid item xs={12} md={6}>
            <RevenueChart totalRevenue={kpis?.simulatedRevenue || 428950} />
          </Grid>
          <Grid item xs={12} md={6}>
            <PaymentTracker payments={payments} />
          </Grid>
        </Grid>
      </Fade>

      {/* Row 5: Human Approval Queue (50%) + Security Alerts (50%) */}
      <Fade in timeout={1300}>
        <Grid container spacing={2.5}>
          <Grid item xs={12} md={6}>
            <HumanApprovalQueue queue={queue} onQueueUpdated={handleQueueUpdated} />
          </Grid>
          <Grid item xs={12} md={6}>
            <SecurityAlerts alerts={alerts} onResolveAlert={handleResolveAlert} />
          </Grid>
        </Grid>
      </Fade>

      {/* Row 6: Live Multi-Agent Activity Feed (Full Width) */}
      <Fade in timeout={1500}>
        <Box sx={{ width: '100%' }}>
          <LiveActivityFeed events={socketData?.events || []} />
        </Box>
      </Fade>
    </Box>
  );
}
