import React from 'react';
import { NavLink, useNavigate, useLocation } from 'react-router-dom';
import {
  Box,
  Typography,
  List,
  ListItem,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Badge,
  Avatar,
  IconButton,
  Tooltip,
  Divider,
} from '@mui/material';
import DashboardIcon from '@mui/icons-material/Dashboard';
import SmartToyIcon from '@mui/icons-material/SmartToy';
import PaymentIcon from '@mui/icons-material/Payment';
import SecurityIcon from '@mui/icons-material/Security';
import ChatIcon from '@mui/icons-material/Chat';
import ArticleIcon from '@mui/icons-material/Article';
import LogoutIcon from '@mui/icons-material/Logout';
import FiberManualRecordIcon from '@mui/icons-material/FiberManualRecord';

const navItems = [
  { text: 'Dashboard', path: '/dashboard', icon: <DashboardIcon /> },
  {
    text: 'Agents',
    path: '/agents',
    icon: <SmartToyIcon />,
    hasDot: true,
  },
  { text: 'Payments', path: '/payments', icon: <PaymentIcon /> },
  {
    text: 'Security',
    path: '/security',
    icon: <SecurityIcon />,
    badgeCount: 3,
  },
  { text: 'Chat', path: '/chat', icon: <ChatIcon /> },
  { text: 'Audit Log', path: '/audit', icon: <ArticleIcon /> },
];

export default function Sidebar() {
  const navigate = useNavigate();
  const location = useLocation();

  const handleLogout = () => {
    localStorage.removeItem('finfox_auth');
    navigate('/login');
  };

  return (
    <Box
      sx={{
        width: 280,
        height: '100vh',
        position: 'fixed',
        left: 0,
        top: 0,
        backgroundColor: 'rgba(6, 8, 24, 0.85)',
        backdropFilter: 'blur(24px)',
        WebkitBackdropFilter: 'blur(24px)',
        borderRight: '1px solid rgba(255, 255, 255, 0.08)',
        display: 'flex',
        flexDirection: 'column',
        zIndex: 1200,
        transition: 'width 0.3s ease',
      }}
    >
      {/* Brand Header */}
      <Box
        sx={{
          p: 3,
          display: 'flex',
          alignItems: 'center',
          gap: 1.5,
          borderBottom: '1px solid rgba(255, 255, 255, 0.06)',
          cursor: 'pointer',
        }}
        onClick={() => navigate('/dashboard')}
      >
        <Box
          sx={{
            width: 44,
            height: 44,
            borderRadius: '12px',
            background: 'linear-gradient(135deg, rgba(124, 58, 237, 0.3) 0%, rgba(6, 182, 212, 0.3) 100%)',
            border: '1px solid rgba(124, 58, 237, 0.5)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: '1.75rem',
            boxShadow: '0 0 16px rgba(124, 58, 237, 0.3)',
          }}
        >
          🦊
        </Box>
        <Box>
          <Typography
            variant="h6"
            sx={{
              fontWeight: 800,
              letterSpacing: '-0.02em',
              background: 'linear-gradient(135deg, #ffffff 0%, #a78bfa 50%, #06b6d4 100%)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              lineHeight: 1.1,
            }}
          >
            FinGET
          </Typography>
          <Typography
            variant="caption"
            sx={{
              color: '#06b6d4',
              fontWeight: 600,
              fontSize: '0.7rem',
              letterSpacing: '0.08em',
              textTransform: 'uppercase',
            }}
          >
            Powered By Ai ✨
          </Typography>
        </Box>
      </Box>

      {/* Navigation Links */}
      <Box sx={{ flexGrow: 1, py: 2.5, px: 2 }}>
        <Typography
          variant="caption"
          sx={{
            px: 2,
            mb: 1.5,
            display: 'block',
            color: '#64748b',
            fontWeight: 700,
            textTransform: 'uppercase',
            letterSpacing: '0.1em',
            fontSize: '0.68rem',
          }}
        >
          Operations & Intelligence
        </Typography>

        <List sx={{ p: 0, display: 'flex', flexDirection: 'column', gap: 0.8 }}>
          {navItems.map((item) => {
            const isActive = location.pathname === item.path;
            return (
              <ListItem key={item.text} disablePadding>
                <ListItemButton
                  component={NavLink}
                  to={item.path}
                  sx={{
                    borderRadius: '12px',
                    py: 1.25,
                    px: 2,
                    position: 'relative',
                    transition: 'all 0.25s ease',
                    background: isActive
                      ? 'linear-gradient(90deg, rgba(124, 58, 237, 0.25) 0%, rgba(124, 58, 237, 0.05) 100%)'
                      : 'transparent',
                    borderLeft: isActive ? '3px solid #7c3aed' : '3px solid transparent',
                    color: isActive ? '#f8fafc' : '#94a3b8',
                    '&:hover': {
                      background: 'rgba(255, 255, 255, 0.04)',
                      color: '#ffffff',
                      transform: 'translateX(4px)',
                    },
                  }}
                >
                  <ListItemIcon
                    sx={{
                      minWidth: 40,
                      color: isActive ? '#a78bfa' : '#64748b',
                      transition: 'color 0.2s',
                    }}
                  >
                    {item.badgeCount ? (
                      <Badge
                        badgeContent={item.badgeCount}
                        color="error"
                        sx={{
                          '& .MuiBadge-badge': {
                            fontSize: '0.65rem',
                            height: 18,
                            minWidth: 18,
                            backgroundColor: '#ef4444',
                            boxShadow: '0 0 8px rgba(239, 68, 68, 0.6)',
                          },
                        }}
                      >
                        {item.icon}
                      </Badge>
                    ) : item.hasDot ? (
                      <Badge
                        variant="dot"
                        color="success"
                        sx={{
                          '& .MuiBadge-dot': {
                            backgroundColor: '#10b981',
                            boxShadow: '0 0 8px #10b981',
                          },
                        }}
                      >
                        {item.icon}
                      </Badge>
                    ) : (
                      item.icon
                    )}
                  </ListItemIcon>

                  <ListItemText
                    primary={item.text}
                    primaryTypographyProps={{
                      fontSize: '0.92rem',
                      fontWeight: isActive ? 700 : 500,
                    }}
                  />

                  {isActive && (
                    <Box
                      sx={{
                        width: 6,
                        height: 6,
                        borderRadius: '50%',
                        backgroundColor: '#06b6d4',
                        boxShadow: '0 0 8px #06b6d4',
                      }}
                    />
                  )}
                </ListItemButton>
              </ListItem>
            );
          })}
        </List>
      </Box>

      {/* Network & Relay Status Badge */}
      <Box sx={{ px: 3, py: 1.5 }}>
        <Box
          sx={{
            p: 1.5,
            borderRadius: '12px',
            backgroundColor: 'rgba(16, 185, 129, 0.05)',
            border: '1px solid rgba(16, 185, 129, 0.2)',
            display: 'flex',
            alignItems: 'center',
            gap: 1.5,
          }}
        >
          <Box className="pulse-green-dot" />
          <Box>
            <Typography variant="body2" sx={{ fontSize: '0.75rem', fontWeight: 700, color: '#34d399' }}>
              AGENTS ACTIVE (6/6)
            </Typography>
            <Typography variant="caption" sx={{ fontSize: '0.65rem', color: '#94a3b8' }}>
              Latency 12ms · Mesh Online
            </Typography>
          </Box>
        </Box>
      </Box>

      <Divider sx={{ borderColor: 'rgba(255, 255, 255, 0.06)' }} />

      {/* User Info & Logout Footer */}
      <Box
        sx={{
          p: 2.5,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          backgroundColor: 'rgba(0, 0, 0, 0.2)',
        }}
      >
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
          <Avatar
            sx={{
              width: 38,
              height: 38,
              background: 'linear-gradient(135deg, #7c3aed 0%, #06b6d4 100%)',
              fontWeight: 700,
              fontSize: '0.85rem',
              border: '1px solid rgba(255, 255, 255, 0.2)',
            }}
          >
            AD
          </Avatar>
          <Box>
            <Typography variant="subtitle2" sx={{ fontWeight: 700, fontSize: '0.85rem', color: '#f8fafc' }}>
              Admin Operator
            </Typography>
            <Typography variant="caption" sx={{ color: '#06b6d4', fontSize: '0.7rem', fontWeight: 600 }}>
              Superuser · Tier 0
            </Typography>
          </Box>
        </Box>

        <Tooltip title="Log Out" placement="top">
          <IconButton
            onClick={handleLogout}
            sx={{
              color: '#94a3b8',
              '&:hover': {
                color: '#ef4444',
                backgroundColor: 'rgba(239, 68, 68, 0.1)',
              },
            }}
          >
            <LogoutIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      </Box>
    </Box>
  );
}
