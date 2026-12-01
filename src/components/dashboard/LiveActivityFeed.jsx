import React, { useState, useRef, useEffect } from 'react';
import { Box, Card, Typography, Button, ButtonGroup, Chip, Fade } from '@mui/material';
import CircleIcon from '@mui/icons-material/Circle';
import FilterListIcon from '@mui/icons-material/FilterList';

const agentColors = {
  sales: { main: '#a78bfa', badge: 'rgba(124, 58, 237, 0.2)' },
  security: { main: '#ef4444', badge: 'rgba(239, 68, 68, 0.2)' },
  payment: { main: '#06b6d4', badge: 'rgba(6, 182, 212, 0.2)' },
  analyst: { main: '#10b981', badge: 'rgba(16, 185, 129, 0.2)' },
  strategy: { main: '#f59e0b', badge: 'rgba(245, 158, 11, 0.2)' },
  intel: { main: '#38bdf8', badge: 'rgba(56, 189, 248, 0.2)' },
};

export default function LiveActivityFeed({ events = [] }) {
  const [filter, setFilter] = useState('All');
  const scrollRef = useRef(null);

  // Auto-scroll to top when new events arrive
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = 0;
    }
  }, [events]);

  const filteredEvents = events.filter((ev) => {
    if (filter === 'All') return true;
    const key = (ev.agentKey || ev.type || '').toLowerCase();
    return key.includes(filter.toLowerCase());
  });

  return (
    <Card
      className="glass-panel"
      sx={{
        p: 2.75,
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      {/* Header & Filter Controls */}
      <Box
        sx={{
          display: 'flex',
          flexDirection: { xs: 'column', sm: 'row' },
          alignItems: { xs: 'flex-start', sm: 'center' },
          justifyContent: 'space-between',
          gap: 1.5,
          mb: 2,
        }}
      >
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.2 }}>
          <Box className="pulse-purple-dot" />
          <Typography variant="h6" sx={{ fontWeight: 700, fontSize: '1.05rem', color: '#f8fafc' }}>
            Live Multi-Agent Activity Stream
          </Typography>
          <Chip
            size="small"
            label={`${filteredEvents.length} Events`}
            sx={{
              backgroundColor: 'rgba(255, 255, 255, 0.05)',
              border: '1px solid rgba(255, 255, 255, 0.1)',
              color: '#94a3b8',
              fontSize: '0.68rem',
            }}
          />
        </Box>

        {/* Filter Buttons */}
        <ButtonGroup
          size="small"
          sx={{
            backgroundColor: 'rgba(255, 255, 255, 0.03)',
            borderRadius: '10px',
            border: '1px solid rgba(255, 255, 255, 0.08)',
            p: 0.3,
            '& .MuiButtonGroup-grouped': {
              border: 'none',
              borderRadius: '8px !important',
              px: 1.5,
              py: 0.4,
              fontSize: '0.72rem',
              fontWeight: 600,
              textTransform: 'capitalize',
            },
          }}
        >
          {['All', 'Sales', 'Security', 'Payment'].map((category) => {
            const isSelected = filter === category;
            return (
              <Button
                key={category}
                onClick={() => setFilter(category)}
                sx={{
                  backgroundColor: isSelected ? 'rgba(124, 58, 237, 0.3)' : 'transparent',
                  color: isSelected ? '#a78bfa' : '#94a3b8',
                  boxShadow: isSelected ? '0 0 10px rgba(124, 58, 237, 0.3)' : 'none',
                  '&:hover': {
                    backgroundColor: isSelected ? 'rgba(124, 58, 237, 0.4)' : 'rgba(255, 255, 255, 0.05)',
                  },
                }}
              >
                {category}
              </Button>
            );
          })}
        </ButtonGroup>
      </Box>

      {/* Scrolling Events Feed (Max height with custom scroll) */}
      <Box
        ref={scrollRef}
        sx={{
          flexGrow: 1,
          maxHeight: 380,
          overflowY: 'auto',
          pr: 1,
          display: 'flex',
          flexDirection: 'column',
          gap: 1.2,
        }}
      >
        {filteredEvents.length === 0 ? (
          <Box sx={{ p: 4, textAlign: 'center', color: '#64748b' }}>
            <Typography variant="body2">No live activities matching selected filter</Typography>
          </Box>
        ) : (
          filteredEvents.slice(0, 50).map((item, idx) => {
            const colorCfg = agentColors[item.agentKey || item.type] || agentColors.sales;

            return (
              <Fade in key={item.id || idx} timeout={300}>
                <Box
                  sx={{
                    p: 1.6,
                    borderRadius: '12px',
                    backgroundColor: 'rgba(255, 255, 255, 0.02)',
                    border: '1px solid rgba(255, 255, 255, 0.05)',
                    display: 'flex',
                    alignItems: 'flex-start',
                    justifyContent: 'space-between',
                    gap: 1.5,
                    transition: 'all 0.2s ease',
                    '&:hover': {
                      backgroundColor: 'rgba(255, 255, 255, 0.04)',
                      borderColor: 'rgba(255, 255, 255, 0.1)',
                      transform: 'translateX(3px)',
                    },
                  }}
                >
                  <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 1.4 }}>
                    {/* Colored dot according to agent */}
                    <Box
                      sx={{
                        width: 10,
                        height: 10,
                        borderRadius: '50%',
                        backgroundColor: colorCfg.main,
                        boxShadow: `0 0 10px ${colorCfg.main}`,
                        mt: 0.6,
                        flexShrink: 0,
                      }}
                    />

                    <Box>
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 0.3 }}>
                        <Typography
                          variant="subtitle2"
                          sx={{
                            fontWeight: 700,
                            fontSize: '0.82rem',
                            color: colorCfg.main,
                          }}
                        >
                          {item.agent || 'Agent Execution'}
                        </Typography>

                        <Typography
                          variant="caption"
                          sx={{
                            fontFamily: 'JetBrains Mono, monospace',
                            fontSize: '0.68rem',
                            color: '#64748b',
                          }}
                        >
                          {item.timestamp || 'Just now'}
                        </Typography>
                      </Box>

                      <Typography
                        variant="body2"
                        sx={{
                          color: '#e2e8f0',
                          fontSize: '0.8rem',
                          lineHeight: 1.4,
                        }}
                      >
                        {item.action}
                      </Typography>
                    </Box>
                  </Box>
                </Box>
              </Fade>
            );
          })
        )}
      </Box>
    </Card>
  );
}
