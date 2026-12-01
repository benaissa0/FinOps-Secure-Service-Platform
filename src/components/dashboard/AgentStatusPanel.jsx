import React from 'react';
import { Box, Card, Typography, Chip, Grid, LinearProgress } from '@mui/material';
import SpeedIcon from '@mui/icons-material/Speed';
import ChatBubbleOutlineIcon from '@mui/icons-material/ChatBubbleOutline';

const statusConfig = {
  Running: {
    color: '#10b981',
    bg: 'rgba(16, 185, 129, 0.12)',
    border: 'rgba(16, 185, 129, 0.35)',
    dotClass: 'pulse-green-dot',
  },
  Waiting: {
    color: '#f59e0b',
    bg: 'rgba(245, 158, 11, 0.12)',
    border: 'rgba(245, 158, 11, 0.35)',
    dotClass: 'pulse-amber-border',
  },
  Blocked: {
    color: '#ef4444',
    bg: 'rgba(239, 68, 68, 0.12)',
    border: 'rgba(239, 68, 68, 0.35)',
    dotClass: '',
  },
  Idle: {
    color: '#94a3b8',
    bg: 'rgba(148, 163, 184, 0.12)',
    border: 'rgba(148, 163, 184, 0.25)',
    dotClass: '',
  },
};

export default function AgentStatusPanel({ agents = [] }) {
  return (
    <Box>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.2 }}>
          <Typography variant="h6" sx={{ fontWeight: 700, fontSize: '1.05rem', color: '#f8fafc' }}>
            Multi-Agent Neural Mesh
          </Typography>
          <Chip
            size="small"
            label="6 AGENTS ONLINE"
            sx={{
              backgroundColor: 'rgba(124, 58, 237, 0.15)',
              border: '1px solid rgba(124, 58, 237, 0.3)',
              color: '#a78bfa',
              fontWeight: 700,
              fontSize: '0.68rem',
            }}
          />
        </Box>
        <Typography variant="caption" sx={{ color: '#64748b' }}>
          Autonomous Execution Engine
        </Typography>
      </Box>

      <Grid container spacing={2}>
        {agents.map((agent) => {
          const cfg = statusConfig[agent.status] || statusConfig.Idle;

          return (
            <Grid item xs={12} sm={6} md={4} lg={4} key={agent.id}>
              <Card
                className="glass-panel"
                sx={{
                  p: 2.25,
                  height: '100%',
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  borderRadius: '14px',
                  background: 'rgba(255, 255, 255, 0.025)',
                  border: '1px solid rgba(255, 255, 255, 0.07)',
                  transition: 'all 0.25s ease',
                  '&:hover': {
                    borderColor: 'rgba(124, 58, 237, 0.4)',
                    transform: 'translateY(-2px)',
                    boxShadow: '0 8px 24px rgba(124, 58, 237, 0.15)',
                  },
                }}
              >
                {/* Agent Header */}
                <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 1.5 }}>
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.2 }}>
                    <Box
                      sx={{
                        width: 36,
                        height: 36,
                        borderRadius: '10px',
                        backgroundColor: 'rgba(255, 255, 255, 0.05)',
                        border: '1px solid rgba(255, 255, 255, 0.1)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: '1.25rem',
                      }}
                    >
                      {agent.emoji}
                    </Box>
                    <Box>
                      <Typography variant="subtitle2" sx={{ fontWeight: 700, fontSize: '0.9rem', color: '#f8fafc' }}>
                        {agent.name}
                      </Typography>
                      <Typography variant="caption" sx={{ color: '#06b6d4', fontSize: '0.7rem' }}>
                        {agent.role}
                      </Typography>
                    </Box>
                  </Box>

                  {/* Status Badge */}
                  <Box
                    sx={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 0.6,
                      px: 1.2,
                      py: 0.4,
                      borderRadius: '8px',
                      backgroundColor: cfg.bg,
                      border: `1px solid ${cfg.border}`,
                      color: cfg.color,
                      fontSize: '0.72rem',
                      fontWeight: 700,
                    }}
                  >
                    {agent.status === 'Running' ? (
                      <span className="pulse-green-dot" style={{ width: 6, height: 6 }} />
                    ) : (
                      <Box
                        sx={{
                          width: 6,
                          height: 6,
                          borderRadius: '50%',
                          backgroundColor: cfg.color,
                        }}
                      />
                    )}
                    {agent.status}
                  </Box>
                </Box>

                {/* Last Action */}
                <Box
                  sx={{
                    my: 1.2,
                    p: 1.2,
                    borderRadius: '8px',
                    backgroundColor: 'rgba(0, 0, 0, 0.25)',
                    border: '1px solid rgba(255, 255, 255, 0.04)',
                  }}
                >
                  <Typography variant="caption" sx={{ color: '#64748b', fontSize: '0.65rem', textTransform: 'uppercase', display: 'block', mb: 0.3 }}>
                    Current Action
                  </Typography>
                  <Typography
                    variant="body2"
                    sx={{
                      color: '#cbd5e1',
                      fontSize: '0.78rem',
                      lineHeight: 1.35,
                      display: '-webkit-box',
                      WebkitLineClamp: 2,
                      WebkitBoxOrient: 'vertical',
                      overflow: 'hidden',
                    }}
                  >
                    {agent.lastAction}
                  </Typography>
                </Box>

                {/* Metrics Footer: Processing Time + Processed Messages */}
                <Box
                  sx={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    pt: 1,
                    borderTop: '1px solid rgba(255, 255, 255, 0.05)',
                  }}
                >
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.6 }}>
                    <SpeedIcon sx={{ fontSize: 14, color: '#06b6d4' }} />
                    <Typography variant="caption" sx={{ color: '#94a3b8', fontSize: '0.72rem', fontWeight: 600 }}>
                      {agent.processingTime}
                    </Typography>
                  </Box>

                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.6 }}>
                    <ChatBubbleOutlineIcon sx={{ fontSize: 14, color: '#a78bfa' }} />
                    <Typography variant="caption" sx={{ color: '#94a3b8', fontSize: '0.72rem', fontWeight: 600 }}>
                      {agent.messagesProcessed?.toLocaleString()} events
                    </Typography>
                  </Box>
                </Box>
              </Card>
            </Grid>
          );
        })}
      </Grid>
    </Box>
  );
}
