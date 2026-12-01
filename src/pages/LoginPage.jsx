import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box,
  Card,
  Typography,
  TextField,
  Button,
  InputAdornment,
  IconButton,
  Alert,
} from '@mui/material';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import PersonOutlineIcon from '@mui/icons-material/PersonOutline';
import Visibility from '@mui/icons-material/Visibility';
import VisibilityOff from '@mui/icons-material/VisibilityOff';
import ShieldIcon from '@mui/icons-material/Shield';
import toast from 'react-hot-toast';

export default function LoginPage() {
  const navigate = useNavigate();
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('admin123');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');

  const handleLogin = (e) => {
    e.preventDefault();
    if (username === 'admin' && password === 'admin123') {
      localStorage.setItem('finfox_auth', JSON.stringify({ user: 'admin', role: 'admin' }));
      toast.success('Access Granted · Welcome to FinGET Command', {
        icon: '🦊',
        style: {
          borderRadius: '12px',
          background: '#0d1117',
          color: '#a78bfa',
          border: '1px solid #7c3aed',
        },
      });
      navigate('/dashboard');
    } else {
      setError('Invalid operator credentials. Use demo: admin / admin123');
    }
  };

  return (
    <Box
      sx={{
        minHeight: '100vh',
        width: '100vw',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        position: 'relative',
        overflow: 'hidden',
        background: 'radial-gradient(ellipse at 20% 20%, rgba(124, 58, 237, 0.2) 0%, transparent 50%), radial-gradient(ellipse at 80% 80%, rgba(6, 182, 212, 0.15) 0%, transparent 50%), #060818',
      }}
    >
      {/* Floating Particles Animation */}
      <Box className="particles-container">
        {[...Array(16)].map((_, i) => (
          <Box
            key={i}
            className="particle"
            sx={{
              width: `${Math.random() * 8 + 4}px`,
              height: `${Math.random() * 8 + 4}px`,
              left: `${Math.random() * 100}%`,
              animationDuration: `${12 + Math.random() * 14}s`,
              animationDelay: `${Math.random() * 5}s`,
            }}
          />
        ))}
      </Box>

      {/* Login Card */}
      <Card
        className="glass-panel"
        sx={{
          p: { xs: 3.5, sm: 5 },
          width: '100%',
          maxWidth: 460,
          position: 'relative',
          zIndex: 10,
          border: '1px solid rgba(255, 255, 255, 0.1)',
          background: 'rgba(13, 17, 23, 0.75)',
          backdropFilter: 'blur(30px)',
          borderRadius: '24px',
          boxShadow: '0 20px 60px rgba(0, 0, 0, 0.7), 0 0 40px rgba(124, 58, 237, 0.2)',
        }}
      >
        {/* Logo & Header */}
        <Box sx={{ textAlign: 'center', mb: 3.5 }}>
          <Box
            sx={{
              width: 64,
              height: 64,
              mx: 'auto',
              mb: 2,
              borderRadius: '20px',
              background: 'linear-gradient(135deg, rgba(124, 58, 237, 0.35) 0%, rgba(6, 182, 212, 0.35) 100%)',
              border: '1px solid rgba(124, 58, 237, 0.6)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: '2.4rem',
              boxShadow: '0 0 25px rgba(124, 58, 237, 0.45)',
            }}
          >
            🦊
          </Box>

          <Typography
            variant="h4"
            sx={{
              fontWeight: 900,
              letterSpacing: '-0.03em',
              background: 'linear-gradient(135deg, #ffffff 0%, #c4b5fd 40%, #06b6d4 100%)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              mb: 0.5,
            }}
          >
            FinGET Squad
          </Typography>

          <Typography
            variant="body2"
            sx={{
              color: '#94a3b8',
              fontSize: '0.85rem',
            }}
          >
            Autonomous Multi-Agent FinTech Platform
          </Typography>
        </Box>

        {error && (
          <Alert severity="error" sx={{ mb: 2.5, borderRadius: '12px' }}>
            {error}
          </Alert>
        )}

        {/* Login Form */}
        <Box component="form" onSubmit={handleLogin} sx={{ display: 'flex', flexDirection: 'column', gap: 2.2 }}>
          <Box>
            <Typography variant="caption" sx={{ color: '#94a3b8', fontWeight: 600, mb: 0.8, display: 'block' }}>
              OPERATOR ID / USERNAME
            </Typography>
            <TextField
              fullWidth
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              InputProps={{
                startAdornment: (
                  <InputAdornment position="start">
                    <PersonOutlineIcon sx={{ color: '#7c3aed' }} />
                  </InputAdornment>
                ),
              }}
            />
          </Box>

          <Box>
            <Typography variant="caption" sx={{ color: '#94a3b8', fontWeight: 600, mb: 0.8, display: 'block' }}>
              AUTHENTICATION KEY
            </Typography>
            <TextField
              fullWidth
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              InputProps={{
                startAdornment: (
                  <InputAdornment position="start">
                    <LockOutlinedIcon sx={{ color: '#7c3aed' }} />
                  </InputAdornment>
                ),
                endAdornment: (
                  <InputAdornment position="end">
                    <IconButton
                      onClick={() => setShowPassword(!showPassword)}
                      edge="end"
                      sx={{ color: '#64748b' }}
                    >
                      {showPassword ? <VisibilityOff /> : <Visibility />}
                    </IconButton>
                  </InputAdornment>
                ),
              }}
            />
          </Box>

          {/* Submit Button */}
          <Button
            type="submit"
            fullWidth
            variant="contained"
            size="large"
            sx={{
              mt: 1.5,
              py: 1.5,
              fontSize: '0.95rem',
              fontWeight: 800,
              background: 'linear-gradient(135deg, #7c3aed 0%, #6366f1 50%, #06b6d4 100%)',
              boxShadow: '0 8px 25px rgba(124, 58, 237, 0.45)',
              borderRadius: '14px',
              transition: 'all 0.3s ease',
              '&:hover': {
                transform: 'translateY(-2px)',
                boxShadow: '0 12px 30px rgba(124, 58, 237, 0.65)',
              },
            }}
          >
            ENTER COMMAND DECK
          </Button>

          {/* Demo Credentials Box */}
          <Box
            sx={{
              mt: 2,
              p: 1.8,
              borderRadius: '12px',
              backgroundColor: 'rgba(255, 255, 255, 0.02)',
              border: '1px solid rgba(255, 255, 255, 0.06)',
              textAlign: 'center',
            }}
          >
            <Typography variant="caption" sx={{ color: '#64748b', display: 'block', mb: 0.5, textTransform: 'uppercase' }}>
              Hackathon Demo Credentials
            </Typography>
            <Typography variant="body2" sx={{ fontFamily: 'JetBrains Mono, monospace', color: '#06b6d4', fontWeight: 600 }}>
              User: <span style={{ color: '#ffffff' }}>admin</span> &nbsp;|&nbsp; Pass: <span style={{ color: '#ffffff' }}>admin123</span>
            </Typography>
          </Box>
        </Box>
      </Card>
    </Box>
  );
}
