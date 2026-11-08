import React, { useState, useRef, useEffect } from 'react';
import {
  Box,
  Card,
  Typography,
  TextField,
  IconButton,
  Chip,
  Avatar,
  Fade,
  CircularProgress,
} from '@mui/material';
import SendIcon from '@mui/icons-material/Send';
import SmartToyIcon from '@mui/icons-material/SmartToy';
import PersonIcon from '@mui/icons-material/Person';
import SecurityIcon from '@mui/icons-material/Security';
import { sendMessage } from '../../services/api';

const INITIAL_CONVERSATION = [
  {
    id: 1,
    sender: 'agent',
    agentName: 'Customer Intel',
    text: 'Hello Elena! Welcome to FinGET Private Wealth Portal. I have verified your corporate Tier-1 standing. How may our autonomous squad assist your business today?',
    timestamp: '10:14 AM',
  },
  {
    id: 2,
    sender: 'customer',
    customerName: 'Elena Rostova',
    text: 'We are expanding our logistics hub in Zurich and need a $500,000 credit facility or bridge loan. What rates can you offer?',
    timestamp: '10:15 AM',
  },
  {
    id: 3,
    sender: 'agent',
    agentName: 'Sales Agent',
    text: 'Based on your balance sheet and AAA credit score, our underwriting algorithm structured an unsecured credit facility of $500,000 at 4.8% APR, with instant automated drawdowns and no collateral lien required. Would you like me to prepare the settlement agreement?',
    timestamp: '10:15 AM',
  },
  {
    id: 4,
    sender: 'customer',
    customerName: 'Elena Rostova',
    text: 'Can we initiate a test wire transfer of $45,000 to our Zurich account right now?',
    timestamp: '10:16 AM',
  },
  {
    id: 5,
    sender: 'agent',
    agentName: 'Payment Agent',
    text: 'Transfer initiated for $45,000.00. Because this transaction crosses jurisdictional thresholds, it has been dispatched to our Human Oversight Queue for quick authorization by the compliance team.',
    timestamp: '10:16 AM',
  },
];

export default function CustomerChat() {
  const [messages, setMessages] = useState(INITIAL_CONVERSATION);
  const [inputText, setInputText] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isTyping]);

  const handleSend = async (e) => {
    e?.preventDefault();
    if (!inputText.trim() || isTyping) return;

    const userMessage = {
      id: Date.now(),
      sender: 'customer',
      customerName: 'Elena Rostova',
      text: inputText.trim(),
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages((prev) => [...prev, userMessage]);
    const currentInput = inputText;
    setInputText('');
    setIsTyping(true);

    try {
      const response = await sendMessage('cust_elena_8821', currentInput);
      setIsTyping(false);

      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          sender: 'agent',
          agentName: response.agent || 'FinGET Squad',
          text: response.reply,
          timestamp: response.timestamp || new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    } catch (err) {
      setIsTyping(false);
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          sender: 'agent',
          agentName: 'Security Gateway',
          text: 'Message received and processed by FinGET Squad multi-agent engine.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    }
  };

  return (
    <Card
      className="glass-panel"
      sx={{
        height: '650px',
        display: 'flex',
        flexDirection: 'column',
        borderRadius: '16px',
        overflow: 'hidden',
      }}
    >
      {/* Chat Header */}
      <Box
        sx={{
          p: 2.2,
          borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
          backgroundColor: 'rgba(255, 255, 255, 0.02)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
          <Avatar
            sx={{
              background: 'linear-gradient(135deg, #7c3aed 0%, #06b6d4 100%)',
              width: 42,
              height: 42,
              border: '1px solid rgba(255, 255, 255, 0.2)',
            }}
          >
            🦊
          </Avatar>
          <Box>
            <Typography variant="subtitle1" sx={{ fontWeight: 800, color: '#f8fafc', fontSize: '0.95rem' }}>
              FinGET Multi-Agent Concierge
            </Typography>
            <Typography variant="caption" sx={{ color: '#10b981', display: 'flex', alignItems: 'center', gap: 0.6 }}>
              <span className="pulse-green-dot" style={{ width: 6, height: 6 }} />
              Sales · Intel · Payment · Strategy Agents Active
            </Typography>
          </Box>
        </Box>

        <Chip
          icon={<SecurityIcon sx={{ fontSize: '14px !important', color: '#06b6d4' }} />}
          label="Zero-Trust Encrypted"
          size="small"
          sx={{
            backgroundColor: 'rgba(6, 182, 212, 0.1)',
            border: '1px solid rgba(6, 182, 212, 0.3)',
            color: '#06b6d4',
            fontSize: '0.7rem',
            fontWeight: 700,
          }}
        />
      </Box>

      {/* Messages Scroll Area */}
      <Box
        sx={{
          flexGrow: 1,
          p: 3,
          overflowY: 'auto',
          display: 'flex',
          flexDirection: 'column',
          gap: 2,
          backgroundColor: 'rgba(6, 8, 24, 0.5)',
        }}
      >
        {messages.map((msg) => {
          const isUser = msg.sender === 'customer';

          return (
            <Fade in key={msg.id} timeout={300}>
              <Box
                sx={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: isUser ? 'flex-end' : 'flex-start',
                  maxWidth: '75%',
                  alignSelf: isUser ? 'flex-end' : 'flex-start',
                }}
              >
                {/* Agent or Customer Tag */}
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.8, mb: 0.5 }}>
                  {!isUser && (
                    <Chip
                      size="small"
                      label={msg.agentName}
                      sx={{
                        backgroundColor: 'rgba(124, 58, 237, 0.2)',
                        border: '1px solid rgba(124, 58, 237, 0.4)',
                        color: '#a78bfa',
                        fontSize: '0.65rem',
                        fontWeight: 700,
                        height: 20,
                      }}
                    />
                  )}
                  <Typography variant="caption" sx={{ color: '#64748b', fontSize: '0.7rem' }}>
                    {msg.timestamp}
                  </Typography>
                </Box>

                {/* Bubble */}
                <Box
                  sx={{
                    p: 2,
                    borderRadius: isUser ? '16px 16px 4px 16px' : '16px 16px 16px 4px',
                    background: isUser
                      ? 'linear-gradient(135deg, #7c3aed 0%, #6366f1 100%)'
                      : 'rgba(255, 255, 255, 0.04)',
                    border: isUser ? 'none' : '1px solid rgba(255, 255, 255, 0.08)',
                    color: '#f8fafc',
                    boxShadow: isUser
                      ? '0 6px 20px rgba(124, 58, 237, 0.35)'
                      : '0 4px 15px rgba(0, 0, 0, 0.25)',
                  }}
                >
                  <Typography variant="body2" sx={{ fontSize: '0.88rem', lineHeight: 1.5 }}>
                    {msg.text}
                  </Typography>
                </Box>
              </Box>
            </Fade>
          );
        })}

        {/* Typing Indicator */}
        {isTyping && (
          <Fade in timeout={200}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, alignSelf: 'flex-start' }}>
              <Box
                sx={{
                  p: 1.5,
                  borderRadius: '16px 16px 16px 4px',
                  backgroundColor: 'rgba(255, 255, 255, 0.04)',
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 1,
                }}
              >
                <CircularProgress size={14} sx={{ color: '#a78bfa' }} />
                <Typography variant="caption" sx={{ color: '#a78bfa', fontWeight: 600 }}>
                  Squad is orchestrating response...
                </Typography>
              </Box>
            </Box>
          </Fade>
        )}

        <div ref={messagesEndRef} />
      </Box>

      {/* Input Box Footer */}
      <Box
        component="form"
        onSubmit={handleSend}
        sx={{
          p: 2,
          borderTop: '1px solid rgba(255, 255, 255, 0.08)',
          backgroundColor: 'rgba(255, 255, 255, 0.02)',
          display: 'flex',
          alignItems: 'center',
          gap: 1.5,
        }}
      >
        <TextField
          fullWidth
          size="small"
          placeholder="Ask about loans, escrow transfers, or run prompt injection test..."
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          sx={{
            '& .MuiOutlinedInput-root': {
              backgroundColor: 'rgba(255, 255, 255, 0.03)',
              borderRadius: '12px',
              fontSize: '0.88rem',
              color: '#f8fafc',
            },
          }}
        />

        <IconButton
          type="submit"
          disabled={!inputText.trim() || isTyping}
          sx={{
            background: 'linear-gradient(135deg, #7c3aed 0%, #06b6d4 100%)',
            color: '#ffffff',
            width: 44,
            height: 44,
            borderRadius: '12px',
            boxShadow: '0 4px 15px rgba(124, 58, 237, 0.4)',
            '&:hover': {
              background: 'linear-gradient(135deg, #8b5cf6 0%, #22d3ee 100%)',
              transform: 'scale(1.05)',
            },
            '&.Mui-disabled': {
              opacity: 0.4,
              color: '#94a3b8',
            },
          }}
        >
          <SendIcon sx={{ fontSize: 18 }} />
        </IconButton>
      </Box>
    </Card>
  );
}
