import React, { useState, useEffect } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  Box,
  Typography,
  IconButton,
  Badge,
  Avatar,
  Chip,
  Tooltip,
} from '@mui/material';
import NotificationsIcon from '@mui/icons-material/Notifications';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import ShieldOutlinedIcon from '@mui/icons-material/ShieldOutlined';
import TuneIcon from '@mui/icons-material/Tune';

const titleMap = {
  '/dashboard': 'Executive Command Center',
  '/agents': 'Autonomous Multi-Agent Mesh',
  '/payments': 'Financial Escrow & Liquidity Ledger',
  '/security': 'Zero-Trust AI Gateway & Defense',
  '/chat': 'Client Conversational Copilot',
  '/audit': 'Cryptographic Audit Trail',
};

export default function Topbar({ alertCount = 3, pendingApprovalsCount = 2 }) {
  const location = useLocation();
  const navigate = useNavigate();
  const [timeStr, setTimeStr] = useState('');

  useEffect(() => {
    const updateTime = () => {
      const now = new Date();
      setTimeStr(
        now.toLocaleTimeString('en-US', {
          hour12: false,
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        }) + ' UTC'
      );
    };
    updateTime();
    const timer = setInterval(updateTime, 1000);
    return () => clearInterval(timer);
  }, []);

  const pageTitle = titleMap[location.pathname] || 'FinGET Squad FinTech';

  return (
    <Box
      sx={{
        height: 70,
        position: 'sticky',
        top: 0,
        zIndex: 1100,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        px: 3.5,
        backgroundColor: 'rgba(6, 8, 24, 0.75)',
        backdropFilter: 'blur(20px)',
        WebkitBackdropFilter: 'blur(20px)',
        borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
      }}
    >
      {/* Dynamic Page Title & Route Breadcrumb */}
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
        <Box>
          <Typography
            variant="h5"
            sx={{
              fontWeight: 800,
              fontSize: '1.25rem',
              letterSpacing: '-0.02em',
              color: '#f8fafc',
            }}
          >
            {pageTitle}
          </Typography>
          <Typography variant="caption" sx={{ color: '#64748b', fontSize: '0.72rem' }}>
            Financial Graphical Expansive Toran - Powered By Ai ✨
          </Typography>
        </Box>
      </Box>

      {/* Center/Right Status Indicators */}
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 2.5 }}>
        {/* Real-time Clock */}
        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            gap: 1,
            px: 1.8,
            py: 0.6,
            borderRadius: '10px',
            backgroundColor: 'rgba(255, 255, 255, 0.03)',
            border: '1px solid rgba(255, 255, 255, 0.06)',
          }}
        >
          <Box
            sx={{
              width: 8,
              height: 8,
              borderRadius: '50%',
              backgroundColor: '#06b6d4',
              boxShadow: '0 0 8px #06b6d4',
            }}
          />
          <Typography
            variant="body2"
            sx={{
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: '0.8rem',
              fontWeight: 600,
              color: '#94a3b8',
              letterSpacing: '0.05em',
            }}
          >
            {timeStr || '00:00:00 UTC'}
          </Typography>
        </Box>

        {/* System Health Status Indicator */}
        <Tooltip title="All AI Sub-Agents Operational & Balanced" placement="bottom">
          <Chip
            icon={<span className="pulse-green-dot" style={{ marginLeft: 8 }} />}
            label="SYSTEM HEALTH: 100%"
            sx={{
              backgroundColor: 'rgba(16, 185, 129, 0.1)',
              border: '1px solid rgba(16, 185, 129, 0.3)',
              color: '#34d399',
              fontWeight: 700,
              fontSize: '0.72rem',
              letterSpacing: '0.04em',
              height: 32,
            }}
          />
        </Tooltip>

        {/* Human Approval Queue Pulsing Badge */}
        {pendingApprovalsCount > 0 && (
          <Tooltip title={`${pendingApprovalsCount} High-Risk Payments require Human Sign-off`} placement="bottom">
            <Box
              onClick={() => navigate('/payments')}
              className="pulse-amber-border"
              sx={{
                display: 'flex',
                alignItems: 'center',
                gap: 1,
                px: 1.7,
                py: 0.55,
                borderRadius: '10px',
                backgroundColor: 'rgba(245, 158, 11, 0.12)',
                border: '1px solid #f59e0b',
                cursor: 'pointer',
                transition: 'transform 0.2s',
                '&:hover': {
                  transform: 'scale(1.03)',
                },
              }}
            >
              <WarningAmberIcon sx={{ color: '#fbbf24', fontSize: 18 }} />
              <Typography
                variant="body2"
                sx={{
                  color: '#fbbf24',
                  fontWeight: 700,
                  fontSize: '0.75rem',
                  letterSpacing: '0.04em',
                }}
              >
                HUMAN QUEUE: {pendingApprovalsCount}
              </Typography>
            </Box>
          </Tooltip>
        )}

        {/* Security Notification Bell */}
        <Tooltip title="View Security Gateway Incidents" placement="bottom">
          <IconButton
            onClick={() => navigate('/security')}
            sx={{
              backgroundColor: 'rgba(255, 255, 255, 0.03)',
              border: '1px solid rgba(255, 255, 255, 0.08)',
              color: '#f8fafc',
              '&:hover': {
                backgroundColor: 'rgba(239, 68, 68, 0.15)',
                borderColor: 'rgba(239, 68, 68, 0.4)',
                color: '#ef4444',
              },
            }}
          >
            <Badge
              badgeContent={alertCount}
              color="error"
              sx={{
                '& .MuiBadge-badge': {
                  backgroundColor: '#ef4444',
                  boxShadow: '0 0 10px rgba(239, 68, 68, 0.8)',
                  fontWeight: 800,
                  fontSize: '0.68rem',
                },
              }}
            >
              <NotificationsIcon sx={{ fontSize: 20 }} />
            </Badge>
          </IconButton>
        </Tooltip>

        {/* Admin Avatar */}
        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            gap: 1.2,
            pl: 1,
            cursor: 'pointer',
          }}
        >
          <Avatar
            sx={{
              width: 36,
              height: 36,
              background: 'linear-gradient(135deg, #7c3aed 0%, #06b6d4 100%)',
              fontWeight: 800,
              fontSize: '0.85rem',
              boxShadow: '0 0 12px rgba(124, 58, 237, 0.4)',
            }}
          >
            AD
          </Avatar>
        </Box>
      </Box>
    </Box>
  );
}
