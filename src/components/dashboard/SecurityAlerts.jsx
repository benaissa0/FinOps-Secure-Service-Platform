import React from 'react';
import { Box, Card, Typography, Chip, Button, Fade } from '@mui/material';
import SecurityIcon from '@mui/icons-material/Security';
import WarningIcon from '@mui/icons-material/Warning';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import BugReportIcon from '@mui/icons-material/BugReport';
import ShieldIcon from '@mui/icons-material/Shield';
import DoneIcon from '@mui/icons-material/Done';

const severityPalette = {
  Critical: { color: '#ef4444', bg: 'rgba(239, 68, 68, 0.15)', border: 'rgba(239, 68, 68, 0.4)' },
  High: { color: '#f59e0b', bg: 'rgba(245, 158, 11, 0.15)', border: 'rgba(245, 158, 11, 0.4)' },
  Medium: { color: '#06b6d4', bg: 'rgba(6, 182, 212, 0.15)', border: 'rgba(6, 182, 212, 0.4)' },
};

export default function SecurityAlerts({ alerts = [], onResolveAlert }) {
  const activeAlerts = alerts.filter((a) => !a.resolved);

  return (
    <Card
      className="glass-panel"
      sx={{
        p: 2.75,
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        border: '1px solid rgba(239, 68, 68, 0.25)',
        position: 'relative',
        overflow: 'hidden',
      }}
    >
      {/* Top Red Glow Accent */}
      <Box
        sx={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          height: '3px',
          background: 'linear-gradient(90deg, #ef4444 0%, #f59e0b 50%, #ef4444 100%)',
        }}
      />

      {/* Header */}
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.2 }}>
          <ShieldIcon sx={{ color: '#ef4444', fontSize: 24 }} />
          <Typography variant="h6" sx={{ fontWeight: 700, fontSize: '1.05rem', color: '#f8fafc' }}>
            Security Gateway & Defense
          </Typography>
        </Box>

        <Chip
          size="small"
          label={activeAlerts.length > 0 ? `${activeAlerts.length} THREATS DETECTED` : 'ALL CLEAR'}
          sx={{
            backgroundColor: activeAlerts.length > 0 ? 'rgba(239, 68, 68, 0.2)' : 'rgba(16, 185, 129, 0.2)',
            border: `1px solid ${activeAlerts.length > 0 ? '#ef4444' : '#10b981'}`,
            color: activeAlerts.length > 0 ? '#f87171' : '#34d399',
            fontWeight: 800,
            fontSize: '0.68rem',
          }}
        />
      </Box>

      {/* Alerts List or Empty State */}
      <Box sx={{ flexGrow: 1, display: 'flex', flexDirection: 'column', gap: 1.5, maxHeight: 380, overflowY: 'auto' }}>
        {activeAlerts.length === 0 ? (
          <Box
            sx={{
              py: 6,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 1.5,
              color: '#10b981',
            }}
          >
            <CheckCircleOutlineIcon sx={{ fontSize: 52 }} />
            <Typography variant="h6" sx={{ fontWeight: 700, color: '#f8fafc', fontSize: '1rem' }}>
              Zero-Trust AI Perimeter Nominal
            </Typography>
            <Typography variant="caption" sx={{ color: '#94a3b8', textAlign: 'center', maxWidth: 300 }}>
              All 6 autonomous agents operating within authorized RBAC boundary. No prompt injections detected.
            </Typography>
          </Box>
        ) : (
          activeAlerts.map((alert) => {
            const sev = severityPalette[alert.severity] || severityPalette.Medium;
            const isInjection = alert.isInjection || alert.type.toLowerCase().includes('injection');

            return (
              <Fade in key={alert.id} timeout={400}>
                <Box
                  sx={{
                    p: 1.8,
                    borderRadius: '12px',
                    backgroundColor: isInjection ? 'rgba(239, 68, 68, 0.08)' : 'rgba(255, 255, 255, 0.02)',
                    border: `1px solid ${isInjection ? 'rgba(239, 68, 68, 0.45)' : 'rgba(255, 255, 255, 0.07)'}`,
                    boxShadow: isInjection ? '0 0 15px rgba(239, 68, 68, 0.15)' : 'none',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 1,
                    transition: 'all 0.2s ease',
                  }}
                >
                  <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      {isInjection ? (
                        <BugReportIcon sx={{ color: '#ef4444', fontSize: 18 }} />
                      ) : (
                        <WarningIcon sx={{ color: sev.color, fontSize: 18 }} />
                      )}

                      <Typography variant="subtitle2" sx={{ fontWeight: 700, fontSize: '0.85rem', color: '#f8fafc' }}>
                        {alert.title || alert.type}
                      </Typography>
                    </Box>

                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <Chip
                        size="small"
                        label={alert.severity}
                        sx={{
                          backgroundColor: sev.bg,
                          border: `1px solid ${sev.border}`,
                          color: sev.color,
                          fontWeight: 800,
                          fontSize: '0.65rem',
                          height: 20,
                        }}
                      />
                      <Typography variant="caption" sx={{ color: '#64748b', fontSize: '0.68rem' }}>
                        {alert.timestamp}
                      </Typography>
                    </Box>
                  </Box>

                  <Typography
                    variant="body2"
                    sx={{
                      color: isInjection ? '#fecaca' : '#cbd5e1',
                      fontSize: '0.78rem',
                      lineHeight: 1.4,
                      fontFamily: isInjection ? 'JetBrains Mono, monospace' : 'inherit',
                    }}
                  >
                    {alert.description}
                  </Typography>

                  <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mt: 0.5 }}>
                    <Typography variant="caption" sx={{ color: '#64748b', fontSize: '0.7rem' }}>
                      Source: {alert.source || 'Firewall'}
                    </Typography>

                    <Button
                      size="small"
                      startIcon={<DoneIcon sx={{ fontSize: 14 }} />}
                      onClick={() => onResolveAlert && onResolveAlert(alert.id)}
                      sx={{
                        fontSize: '0.7rem',
                        py: 0.3,
                        px: 1.2,
                        backgroundColor: 'rgba(255, 255, 255, 0.05)',
                        color: '#94a3b8',
                        border: '1px solid rgba(255, 255, 255, 0.1)',
                        '&:hover': {
                          backgroundColor: 'rgba(16, 185, 129, 0.2)',
                          color: '#34d399',
                          borderColor: '#10b981',
                        },
                      }}
                    >
                      Resolve Incident
                    </Button>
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
