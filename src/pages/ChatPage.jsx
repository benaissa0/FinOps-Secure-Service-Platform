import React from 'react';
import { Box, Typography, Chip, Grid } from '@mui/material';
import CustomerChat from '../components/chat/CustomerChat';
import SmartToyIcon from '@mui/icons-material/SmartToy';

export default function ChatPage() {
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 3, pb: 4 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <Box>
          <Typography variant="h5" sx={{ fontWeight: 800, color: '#f8fafc' }}>
            Interactive Client & Agent Copilot Session
          </Typography>
          <Typography variant="caption" sx={{ color: '#94a3b8' }}>
            Live testbed for conversational negotiation, loan inquiries, and prompt injection defense verification
          </Typography>
        </Box>

        <Chip
          icon={<SmartToyIcon sx={{ fontSize: '16px !important', color: '#a78bfa' }} />}
          label="REALTIME STREAMING READY"
          sx={{
            backgroundColor: 'rgba(124, 58, 237, 0.15)',
            border: '1px solid rgba(124, 58, 237, 0.4)',
            color: '#c4b5fd',
            fontWeight: 700,
            fontSize: '0.72rem',
          }}
        />
      </Box>

      {/* Embedded Customer Chat Window */}
      <Box sx={{ width: '100%', maxWidth: '1200px', mx: 'auto' }}>
        <CustomerChat />
      </Box>
    </Box>
  );
}
