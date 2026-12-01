import React, { useState } from 'react';
import {
  Box,
  Card,
  Typography,
  Button,
  LinearProgress,
  Chip,
  Fade,
  Tooltip,
} from '@mui/material';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import CancelIcon from '@mui/icons-material/Cancel';
import VerifiedUserIcon from '@mui/icons-material/VerifiedUser';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import LocationOnIcon from '@mui/icons-material/LocationOn';
import toast from 'react-hot-toast';
import { approvePayment, rejectPayment } from '../../services/api';

const getRiskDetails = (score) => {
  if (score < 50) {
    return { color: '#10b981', label: 'Low Risk', bg: 'rgba(16, 185, 129, 0.15)' };
  } else if (score <= 70) {
    return { color: '#f59e0b', label: 'Elevated Risk', bg: 'rgba(245, 158, 11, 0.15)' };
  } else {
    return { color: '#ef4444', label: 'High Risk (Flagged)', bg: 'rgba(239, 68, 68, 0.15)' };
  }
};

export default function HumanApprovalQueue({ queue = [], onQueueUpdated }) {
  const [loadingId, setLoadingId] = useState(null);

  const handleApprove = async (item) => {
    setLoadingId(item.paymentId);
    try {
      await approvePayment(item.paymentId);
      toast.success(`Transaction ${item.paymentId} ($${item.amount.toLocaleString()}) APPROVED & Executed!`, {
        icon: '✅',
        style: {
          borderRadius: '12px',
          background: '#0d1117',
          color: '#10b981',
          border: '1px solid #10b981',
        },
      });
      if (onQueueUpdated) onQueueUpdated(item.paymentId, 'approved');
    } catch (e) {
      toast.error('Failed to dispatch approval');
    } finally {
      setLoadingId(null);
    }
  };

  const handleReject = async (item) => {
    setLoadingId(item.paymentId);
    try {
      await rejectPayment(item.paymentId);
      toast.error(`Transaction ${item.paymentId} REJECTED & Flagged to AML unit`, {
        icon: '❌',
        style: {
          borderRadius: '12px',
          background: '#0d1117',
          color: '#ef4444',
          border: '1px solid #ef4444',
        },
      });
      if (onQueueUpdated) onQueueUpdated(item.paymentId, 'rejected');
    } catch (e) {
      toast.error('Failed to dispatch rejection');
    } finally {
      setLoadingId(null);
    }
  };

  const hasItems = queue && queue.length > 0;

  return (
    <Card
      className={hasItems ? 'glass-panel pulse-amber-border' : 'glass-panel'}
      sx={{
        p: 2.75,
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        position: 'relative',
        border: hasItems ? '1px solid rgba(245, 158, 11, 0.6)' : '1px solid rgba(255, 255, 255, 0.08)',
        background: hasItems
          ? 'linear-gradient(145deg, rgba(245, 158, 11, 0.05) 0%, rgba(6, 8, 24, 0.8) 100%)'
          : 'rgba(255, 255, 255, 0.03)',
      }}
    >
      {/* Header */}
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.2 }}>
          <Box
            sx={{
              width: 32,
              height: 32,
              borderRadius: '8px',
              backgroundColor: 'rgba(245, 158, 11, 0.2)',
              border: '1px solid #f59e0b',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <WarningAmberIcon sx={{ color: '#fbbf24', fontSize: 20 }} />
          </Box>
          <Box>
            <Typography variant="h6" sx={{ fontWeight: 800, fontSize: '1.05rem', color: '#f8fafc' }}>
              Human Oversight & Approval Gate
            </Typography>
            <Typography variant="caption" sx={{ color: '#fbbf24', fontWeight: 600 }}>
              Tier-3 Autonomous Safeguard Layer
            </Typography>
          </Box>
        </Box>

        <Chip
          size="small"
          label={hasItems ? `${queue.length} PENDING DECISION` : 'QUEUE EMPTY'}
          sx={{
            backgroundColor: hasItems ? 'rgba(245, 158, 11, 0.2)' : 'rgba(16, 185, 129, 0.15)',
            border: `1px solid ${hasItems ? '#f59e0b' : '#10b981'}`,
            color: hasItems ? '#fbbf24' : '#34d399',
            fontWeight: 800,
            fontSize: '0.68rem',
          }}
        />
      </Box>

      {/* Queue items or Empty State */}
      <Box sx={{ flexGrow: 1, display: 'flex', flexDirection: 'column', gap: 2 }}>
        {!hasItems ? (
          <Box
            sx={{
              py: 5,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 1.5,
              color: '#10b981',
            }}
          >
            <VerifiedUserIcon sx={{ fontSize: 48 }} />
            <Typography variant="subtitle1" sx={{ fontWeight: 700, color: '#f8fafc' }}>
              No Pending Human Approvals
            </Typography>
            <Typography variant="caption" sx={{ color: '#94a3b8', textAlign: 'center', maxWidth: 300 }}>
              All routine transactions auto-cleared by Payment Agent. System within normal risk parameters.
            </Typography>
          </Box>
        ) : (
          queue.map((item) => {
            const risk = getRiskDetails(item.riskScore);
            const isProcessing = loadingId === item.paymentId;

            return (
              <Fade in key={item.id} timeout={300}>
                <Box
                  sx={{
                    p: 2.2,
                    borderRadius: '14px',
                    backgroundColor: 'rgba(255, 255, 255, 0.03)',
                    border: '1px solid rgba(255, 255, 255, 0.08)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 1.5,
                    transition: 'all 0.2s',
                    '&:hover': {
                      borderColor: 'rgba(245, 158, 11, 0.4)',
                      boxShadow: '0 8px 24px rgba(245, 158, 11, 0.1)',
                    },
                  }}
                >
                  {/* Customer & Amount Row */}
                  <Box sx={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
                    <Box>
                      <Typography variant="subtitle1" sx={{ fontWeight: 800, color: '#f8fafc', fontSize: '1rem' }}>
                        {item.customer}
                      </Typography>
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.2, mt: 0.3 }}>
                        <Typography
                          variant="caption"
                          sx={{
                            fontFamily: 'JetBrains Mono, monospace',
                            color: '#a78bfa',
                            fontWeight: 600,
                            fontSize: '0.72rem',
                          }}
                        >
                          {item.paymentId}
                        </Typography>
                        {item.location && (
                          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.3 }}>
                            <LocationOnIcon sx={{ fontSize: 13, color: '#64748b' }} />
                            <Typography variant="caption" sx={{ color: '#94a3b8', fontSize: '0.7rem' }}>
                              {item.location}
                            </Typography>
                          </Box>
                        )}
                      </Box>
                    </Box>

                    <Box sx={{ textAlign: 'right' }}>
                      <Typography
                        variant="h5"
                        sx={{
                          fontWeight: 900,
                          color: '#ffffff',
                          letterSpacing: '-0.02em',
                        }}
                      >
                        ${item.amount.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                      </Typography>
                      <Typography variant="caption" sx={{ color: '#94a3b8', fontSize: '0.68rem' }}>
                        Escrow Request · {item.timestamp}
                      </Typography>
                    </Box>
                  </Box>

                  {/* Flag Reason */}
                  <Box
                    sx={{
                      p: 1.2,
                      borderRadius: '8px',
                      backgroundColor: 'rgba(245, 158, 11, 0.08)',
                      border: '1px solid rgba(245, 158, 11, 0.2)',
                    }}
                  >
                    <Typography variant="caption" sx={{ color: '#fbbf24', fontWeight: 600, display: 'block' }}>
                      ⚠️ Flagged: {item.reason}
                    </Typography>
                  </Box>

                  {/* Risk Score Progress Bar */}
                  <Box>
                    <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 0.6 }}>
                      <Typography variant="caption" sx={{ color: '#94a3b8', fontSize: '0.72rem', fontWeight: 600 }}>
                        AI Risk Assessment:
                      </Typography>
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.6 }}>
                        <Typography
                          variant="caption"
                          sx={{
                            color: risk.color,
                            fontWeight: 800,
                            fontSize: '0.75rem',
                          }}
                        >
                          {item.riskScore}% — {risk.label}
                        </Typography>
                      </Box>
                    </Box>

                    <LinearProgress
                      variant="determinate"
                      value={item.riskScore}
                      sx={{
                        height: 8,
                        borderRadius: 4,
                        backgroundColor: 'rgba(255, 255, 255, 0.08)',
                        '& .MuiLinearProgress-bar': {
                          backgroundColor: risk.color,
                          borderRadius: 4,
                          boxShadow: `0 0 10px ${risk.color}`,
                        },
                      }}
                    />
                  </Box>

                  {/* Large Action Buttons: APPROVE / REJECT */}
                  <Box sx={{ display: 'flex', gap: 1.5, mt: 0.8 }}>
                    <Button
                      fullWidth
                      variant="contained"
                      disabled={isProcessing}
                      startIcon={<CheckCircleIcon />}
                      onClick={() => handleApprove(item)}
                      sx={{
                        py: 1.1,
                        background: 'linear-gradient(135deg, #10b981 0%, #059669 100%) !important',
                        boxShadow: '0 4px 15px rgba(16, 185, 129, 0.35)',
                        fontWeight: 800,
                        letterSpacing: '0.04em',
                        '&:hover': {
                          background: 'linear-gradient(135deg, #34d399 0%, #10b981 100%) !important',
                          boxShadow: '0 6px 20px rgba(16, 185, 129, 0.55)',
                        },
                      }}
                    >
                      APPROVE
                    </Button>

                    <Button
                      fullWidth
                      variant="outlined"
                      disabled={isProcessing}
                      startIcon={<CancelIcon />}
                      onClick={() => handleReject(item)}
                      sx={{
                        py: 1.1,
                        borderColor: '#ef4444 !important',
                        color: '#f87171 !important',
                        fontWeight: 800,
                        letterSpacing: '0.04em',
                        backgroundColor: 'rgba(239, 68, 68, 0.08)',
                        '&:hover': {
                          backgroundColor: 'rgba(239, 68, 68, 0.25) !important',
                          boxShadow: '0 4px 15px rgba(239, 68, 68, 0.4)',
                        },
                      }}
                    >
                      REJECT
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
