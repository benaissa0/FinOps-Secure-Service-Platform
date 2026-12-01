import React, { useState } from 'react';
import {
  Box,
  Card,
  Typography,
  Chip,
  Grid,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Button,
  Divider,
} from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import BuildIcon from '@mui/icons-material/Build';
import HistoryIcon from '@mui/icons-material/History';
import DataObjectIcon from '@mui/icons-material/DataObject';
import SmartToyIcon from '@mui/icons-material/SmartToy';
import AgentStatusPanel from '../components/dashboard/AgentStatusPanel';

const pipelineSteps = [
  { step: '01', title: 'Input Gateway', agent: 'Security Gateway', icon: '🛡️', color: '#ef4444' },
  { step: '02', title: 'Profiling', agent: 'Customer Intel', icon: '🧠', color: '#38bdf8' },
  { step: '03', title: 'Orchestration', agent: 'Strategy Agent', icon: '🗺️', color: '#f59e0b' },
  { step: '04', title: 'Financial Modeling', agent: 'Analyst Agent', icon: '📊', color: '#10b981' },
  { step: '05', title: 'Negotiation', agent: 'Sales Agent', icon: '🎯', color: '#a78bfa' },
  { step: '06', title: 'Settlement & Escrow', agent: 'Payment Agent', icon: '💳', color: '#06b6d4' },
];

const mockCaseState = {
  case_id: "CASE-FIN-2026-9921",
  customer: {
    id: "cust_elena_8821",
    name: "Elena Rostova",
    entity: "Rostova Logistics GmbH",
    jurisdiction: "CH-Zurich",
    kyc_status: "TIER_1_VERIFIED",
    credit_rating: "AAA",
    sentiment_score: 0.94
  },
  pipeline_stage: "ESCROW_PENDING_HUMAN_APPROVAL",
  intent: "COMMERCIAL_EXPANSION_LOAN",
  requested_amount: 500000.00,
  approved_rate_apr: 4.80,
  collateral_required: false,
  test_wire_intent: {
    transaction_id: "tx_9011_a9",
    amount: 45000.00,
    currency: "USD",
    risk_score: 78,
    flagged_reason: "Exceeds auto-clearing threshold ($25k)",
    status: "AWAITING_HUMAN_SIGN_OFF"
  },
  active_agents_involved: [
    "Security Gateway",
    "Customer Intel",
    "Strategy Agent",
    "Sales Agent",
    "Payment Agent"
  ],
  security_audit: {
    prompt_sanitized: true,
    adversarial_attempts_blocked: 0,
    rbac_verified: true,
    timestamp: "2026-11-08T03:32:14Z"
  }
};

export default function AgentsPage({ agents = [] }) {
  const [expandedAgent, setExpandedAgent] = useState('sales');

  const handleAccordionChange = (panel) => (event, isExpanded) => {
    setExpandedAgent(isExpanded ? panel : false);
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 3.5, pb: 4 }}>
      {/* Top Header */}
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <Box>
          <Typography variant="h5" sx={{ fontWeight: 800, color: '#f8fafc' }}>
            Autonomous Multi-Agent Architecture
          </Typography>
          <Typography variant="caption" sx={{ color: '#94a3b8' }}>
            Decentralized Autonomous Mesh with Prompt Defense & Directed Acyclic Graph (DAG) Routing
          </Typography>
        </Box>

        <Chip
          label="CONSENSUS PROTOCOL: NOMINAL"
          sx={{
            backgroundColor: 'rgba(16, 185, 129, 0.15)',
            border: '1px solid rgba(16, 185, 129, 0.4)',
            color: '#34d399',
            fontWeight: 700,
            fontSize: '0.72rem',
          }}
        />
      </Box>

      {/* Pipeline Visualization: Horizontal Flow Diagram with Arrows */}
      <Card className="glass-panel" sx={{ p: 3 }}>
        <Typography
          variant="subtitle2"
          sx={{
            fontWeight: 700,
            color: '#a78bfa',
            textTransform: 'uppercase',
            letterSpacing: '0.08em',
            fontSize: '0.78rem',
            mb: 2.5,
          }}
        >
          Dynamic Execution Pipeline (DAG Sequence)
        </Typography>

        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 1.5,
            overflowX: 'auto',
            pb: 1,
          }}
        >
          {pipelineSteps.map((step, idx) => (
            <React.Fragment key={step.step}>
              <Box
                sx={{
                  flex: '1 0 140px',
                  p: 1.8,
                  borderRadius: '12px',
                  backgroundColor: 'rgba(255, 255, 255, 0.02)',
                  border: `1px solid ${step.color}35`,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 0.8,
                  transition: 'all 0.25s',
                  '&:hover': {
                    borderColor: step.color,
                    boxShadow: `0 0 15px ${step.color}30`,
                    transform: 'translateY(-2px)',
                  },
                }}
              >
                <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <Typography
                    variant="caption"
                    sx={{
                      fontFamily: 'JetBrains Mono, monospace',
                      color: step.color,
                      fontWeight: 800,
                    }}
                  >
                    {step.step}
                  </Typography>
                  <Typography sx={{ fontSize: '1.2rem' }}>{step.icon}</Typography>
                </Box>
                <Typography variant="body2" sx={{ fontWeight: 700, color: '#f8fafc', fontSize: '0.85rem' }}>
                  {step.title}
                </Typography>
                <Typography variant="caption" sx={{ color: '#94a3b8', fontSize: '0.72rem' }}>
                  {step.agent}
                </Typography>
              </Box>

              {idx < pipelineSteps.length - 1 && (
                <ArrowForwardIcon sx={{ color: 'rgba(255, 255, 255, 0.2)', fontSize: 20, flexShrink: 0 }} />
              )}
            </React.Fragment>
          ))}
        </Box>
      </Card>

      {/* Main Agent Status Grid */}
      <AgentStatusPanel agents={agents} />

      {/* Detailed Expandable Agent Cards */}
      <Box>
        <Typography variant="h6" sx={{ fontWeight: 700, fontSize: '1.05rem', color: '#f8fafc', mb: 2 }}>
          Deep Agent Diagnostics & Tooling Telemetry
        </Typography>

        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
          {agents.map((agent) => (
            <Accordion
              key={agent.id}
              expanded={expandedAgent === agent.id}
              onChange={handleAccordionChange(agent.id)}
              className="glass-panel"
              sx={{
                borderRadius: '14px !important',
                background: 'rgba(255, 255, 255, 0.02) !important',
                border: '1px solid rgba(255, 255, 255, 0.08) !important',
                '&:before': { display: 'none' },
              }}
            >
              <AccordionSummary expandIcon={<ExpandMoreIcon sx={{ color: '#a78bfa' }} />}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, width: '100%', pr: 2 }}>
                  <Typography sx={{ fontSize: '1.4rem' }}>{agent.emoji}</Typography>
                  <Box sx={{ flexGrow: 1 }}>
                    <Typography variant="subtitle1" sx={{ fontWeight: 700, color: '#f8fafc' }}>
                      {agent.name}
                    </Typography>
                    <Typography variant="caption" sx={{ color: '#64748b' }}>
                      {agent.role}
                    </Typography>
                  </Box>

                  <Chip
                    size="small"
                    label={agent.status}
                    sx={{
                      backgroundColor: agent.status === 'Running' ? 'rgba(16, 185, 129, 0.15)' : 'rgba(245, 158, 11, 0.15)',
                      color: agent.status === 'Running' ? '#34d399' : '#fbbf24',
                      fontWeight: 700,
                      fontSize: '0.68rem',
                    }}
                  />
                </Box>
              </AccordionSummary>

              <AccordionDetails sx={{ pt: 1, borderTop: '1px solid rgba(255, 255, 255, 0.05)' }}>
                <Grid container spacing={3}>
                  {/* Tools Used */}
                  <Grid item xs={12} md={4}>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1.2 }}>
                      <BuildIcon sx={{ fontSize: 16, color: '#06b6d4' }} />
                      <Typography variant="caption" sx={{ fontWeight: 700, color: '#06b6d4', textTransform: 'uppercase' }}>
                        Authorized Sub-Tools
                      </Typography>
                    </Box>
                    <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.8 }}>
                      {agent.toolsUsed?.map((tool) => (
                        <Chip
                          key={tool}
                          label={tool}
                          size="small"
                          sx={{
                            fontFamily: 'JetBrains Mono, monospace',
                            fontSize: '0.7rem',
                            backgroundColor: 'rgba(6, 182, 212, 0.08)',
                            border: '1px solid rgba(6, 182, 212, 0.25)',
                            color: '#67e8f9',
                          }}
                        />
                      ))}
                    </Box>
                  </Grid>

                  {/* Audit Entries */}
                  <Grid item xs={12} md={4}>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1.2 }}>
                      <HistoryIcon sx={{ fontSize: 16, color: '#a78bfa' }} />
                      <Typography variant="caption" sx={{ fontWeight: 700, color: '#a78bfa', textTransform: 'uppercase' }}>
                        Cryptographic Audit Entries
                      </Typography>
                    </Box>
                    <Typography variant="body2" sx={{ color: '#cbd5e1', fontSize: '0.85rem' }}>
                      {agent.auditEntries} immutable signatures recorded in the distributed ledger.
                    </Typography>
                  </Grid>

                  {/* Last Action Context */}
                  <Grid item xs={12} md={4}>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1.2 }}>
                      <DataObjectIcon sx={{ fontSize: 16, color: '#10b981' }} />
                      <Typography variant="caption" sx={{ fontWeight: 700, color: '#10b981', textTransform: 'uppercase' }}>
                        Active Context Window
                      </Typography>
                    </Box>
                    <Typography variant="body2" sx={{ color: '#cbd5e1', fontSize: '0.85rem', lineHeight: 1.4 }}>
                      {agent.lastAction}
                    </Typography>
                  </Grid>
                </Grid>
              </AccordionDetails>
            </Accordion>
          ))}
        </Box>
      </Box>

      {/* CaseState JSON Inspector for Latest Case */}
      <Card className="glass-panel" sx={{ p: 3, border: '1px solid rgba(124, 58, 237, 0.3)' }}>
        <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.2 }}>
            <DataObjectIcon sx={{ color: '#a78bfa', fontSize: 24 }} />
            <Typography variant="h6" sx={{ fontWeight: 700, fontSize: '1.05rem', color: '#f8fafc' }}>
              Multi-Agent Shared CaseState (Live Context Store)
            </Typography>
          </Box>
          <Chip
            size="small"
            label="CASE-FIN-2026-9921"
            sx={{
              fontFamily: 'JetBrains Mono, monospace',
              backgroundColor: 'rgba(124, 58, 237, 0.2)',
              border: '1px solid #7c3aed',
              color: '#c4b5fd',
              fontWeight: 700,
            }}
          />
        </Box>

        <Box
          component="pre"
          sx={{
            m: 0,
            p: 2.5,
            borderRadius: '12px',
            backgroundColor: 'rgba(0, 0, 0, 0.45)',
            border: '1px solid rgba(255, 255, 255, 0.08)',
            color: '#a78bfa',
            fontFamily: 'JetBrains Mono, monospace',
            fontSize: '0.82rem',
            lineHeight: 1.6,
            overflowX: 'auto',
          }}
        >
          {JSON.stringify(mockCaseState, null, 2)}
        </Box>
      </Card>
    </Box>
  );
}
