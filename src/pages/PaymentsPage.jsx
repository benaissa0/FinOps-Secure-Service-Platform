import React, { useState, useEffect } from 'react';
import {
  Box,
  Card,
  Typography,
  Chip,
  Button,
  Grid,
  ButtonGroup,
  LinearProgress,
  IconButton,
  Tooltip,
} from '@mui/material';
import { DataGrid } from '@mui/x-data-grid';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import BlockIcon from '@mui/icons-material/Block';
import toast from 'react-hot-toast';

import PaymentTracker from '../components/dashboard/PaymentTracker';
import HumanApprovalQueue from '../components/dashboard/HumanApprovalQueue';
import { getPayments, getHumanQueue, approvePayment, rejectPayment } from '../services/api';

const statusPalette = {
  Success: { color: '#10b981', bg: 'rgba(16, 185, 129, 0.15)', border: '#10b981' },
  Pending: { color: '#f59e0b', bg: 'rgba(245, 158, 11, 0.15)', border: '#f59e0b' },
  Failed: { color: '#ef4444', bg: 'rgba(239, 68, 68, 0.15)', border: '#ef4444' },
  Blocked: { color: '#dc2626', bg: 'rgba(220, 38, 38, 0.2)', border: '#dc2626' },
};

export default function PaymentsPage() {
  const [payments, setPayments] = useState([]);
  const [queue, setQueue] = useState([]);
  const [filterStatus, setFilterStatus] = useState('ALL');

  useEffect(() => {
    const fetchData = async () => {
      const [payRes, qRes] = await Promise.all([getPayments(), getHumanQueue()]);
      setPayments(payRes);
      setQueue(qRes);
    };
    fetchData();
  }, []);

  const handleApprove = async (id, amount) => {
    await approvePayment(id);
    toast.success(`Transaction ${id} approved!`, {
      style: { background: '#0d1117', color: '#10b981', border: '1px solid #10b981' },
    });
    setPayments((prev) =>
      prev.map((p) => (p.id === id ? { ...p, status: 'Success' } : p))
    );
    setQueue((prev) => prev.filter((item) => item.paymentId !== id));
  };

  const handleReject = async (id) => {
    await rejectPayment(id);
    toast.error(`Transaction ${id} blocked & flagged`, {
      style: { background: '#0d1117', color: '#ef4444', border: '1px solid #ef4444' },
    });
    setPayments((prev) =>
      prev.map((p) => (p.id === id ? { ...p, status: 'Blocked' } : p))
    );
    setQueue((prev) => prev.filter((item) => item.paymentId !== id));
  };

  const handleQueueUpdated = (paymentId, decision) => {
    setQueue((prev) => prev.filter((item) => item.paymentId !== paymentId));
    setPayments((prev) =>
      prev.map((p) =>
        p.id === paymentId
          ? { ...p, status: decision === 'approved' ? 'Success' : 'Blocked' }
          : p
      )
    );
  };

  const filteredPayments = payments.filter((p) => {
    if (filterStatus === 'ALL') return true;
    return p.status.toUpperCase() === filterStatus.toUpperCase();
  });

  const columns = [
    {
      field: 'id',
      headerName: 'TRANSACTION ID',
      width: 150,
      renderCell: (params) => (
        <Typography
          sx={{
            fontFamily: 'JetBrains Mono, monospace',
            fontSize: '0.78rem',
            color: '#a78bfa',
            fontWeight: 700,
          }}
        >
          {params.value}
        </Typography>
      ),
    },
    {
      field: 'customer',
      headerName: 'COUNTERPARTY',
      width: 200,
      renderCell: (params) => (
        <Typography sx={{ fontWeight: 600, fontSize: '0.82rem', color: '#f8fafc' }}>
          {params.value}
        </Typography>
      ),
    },
    {
      field: 'amount',
      headerName: 'AMOUNT (USD)',
      width: 150,
      renderCell: (params) => (
        <Typography sx={{ fontWeight: 800, fontSize: '0.88rem', color: '#ffffff' }}>
          ${Number(params.value).toLocaleString(undefined, { minimumFractionDigits: 2 })}
        </Typography>
      ),
    },
    {
      field: 'status',
      headerName: 'STATUS',
      width: 130,
      renderCell: (params) => {
        const cfg = statusPalette[params.value] || statusPalette.Success;
        return (
          <Chip
            size="small"
            label={params.value}
            sx={{
              backgroundColor: cfg.bg,
              color: cfg.color,
              border: `1px solid ${cfg.border}`,
              fontWeight: 700,
              fontSize: '0.7rem',
              height: 24,
            }}
          />
        );
      },
    },
    {
      field: 'riskScore',
      headerName: 'AI RISK SCORE',
      width: 190,
      renderCell: (params) => {
        const score = params.value;
        const color = score > 70 ? '#ef4444' : score > 45 ? '#f59e0b' : '#10b981';
        return (
          <Box sx={{ width: '100%', pr: 2 }}>
            <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 0.4 }}>
              <Typography variant="caption" sx={{ color, fontWeight: 700, fontSize: '0.72rem' }}>
                {score}%
              </Typography>
              <Typography variant="caption" sx={{ color: '#64748b', fontSize: '0.68rem' }}>
                {score > 70 ? 'High' : score > 45 ? 'Med' : 'Low'}
              </Typography>
            </Box>
            <LinearProgress
              variant="determinate"
              value={score}
              sx={{
                height: 6,
                borderRadius: 3,
                backgroundColor: 'rgba(255, 255, 255, 0.08)',
                '& .MuiLinearProgress-bar': {
                  backgroundColor: color,
                  borderRadius: 3,
                },
              }}
            />
          </Box>
        );
      },
    },
    {
      field: 'timestamp',
      headerName: 'TIMESTAMP',
      width: 130,
      renderCell: (params) => (
        <Typography variant="caption" sx={{ color: '#94a3b8', fontSize: '0.72rem' }}>
          {params.value}
        </Typography>
      ),
    },
    {
      field: 'actions',
      headerName: 'GATEWAY ACTIONS',
      width: 140,
      sortable: false,
      renderCell: (params) => {
        const isPending = params.row.status === 'Pending';
        if (!isPending) {
          return (
            <Typography variant="caption" sx={{ color: '#64748b', fontStyle: 'italic' }}>
              Settled
            </Typography>
          );
        }
        return (
          <Box sx={{ display: 'flex', gap: 0.5 }}>
            <Tooltip title="Approve Transaction">
              <IconButton
                size="small"
                onClick={() => handleApprove(params.row.id, params.row.amount)}
                sx={{
                  color: '#10b981',
                  backgroundColor: 'rgba(16, 185, 129, 0.1)',
                  '&:hover': { backgroundColor: 'rgba(16, 185, 129, 0.3)' },
                }}
              >
                <CheckCircleIcon fontSize="small" />
              </IconButton>
            </Tooltip>
            <Tooltip title="Block Transaction">
              <IconButton
                size="small"
                onClick={() => handleReject(params.row.id)}
                sx={{
                  color: '#ef4444',
                  backgroundColor: 'rgba(239, 68, 68, 0.1)',
                  '&:hover': { backgroundColor: 'rgba(239, 68, 68, 0.3)' },
                }}
              >
                <BlockIcon fontSize="small" />
              </IconButton>
            </Tooltip>
          </Box>
        );
      },
    },
  ];

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 3.5, pb: 4 }}>
      {/* Header & Filter Controls */}
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 2 }}>
        <Box>
          <Typography variant="h5" sx={{ fontWeight: 800, color: '#f8fafc' }}>
            Escrow Settlement & Transactions Ledger
          </Typography>
          <Typography variant="caption" sx={{ color: '#94a3b8' }}>
            Real-time ACH, Wire, and Instant Collateral Escrows Monitored by Payment Agent
          </Typography>
        </Box>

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
              fontWeight: 700,
            },
          }}
        >
          {['ALL', 'SUCCESS', 'PENDING', 'BLOCKED', 'FAILED'].map((st) => (
            <Button
              key={st}
              onClick={() => setFilterStatus(st)}
              sx={{
                backgroundColor: filterStatus === st ? 'rgba(124, 58, 237, 0.3)' : 'transparent',
                color: filterStatus === st ? '#a78bfa' : '#94a3b8',
                '&:hover': {
                  backgroundColor: filterStatus === st ? 'rgba(124, 58, 237, 0.4)' : 'rgba(255, 255, 255, 0.05)',
                },
              }}
            >
              {st}
            </Button>
          ))}
        </ButtonGroup>
      </Box>

      {/* Main Grid: DataGrid (65%) + Side Payment Tracker Donut (35%) */}
      <Grid container spacing={3}>
        <Grid item xs={12} lg={8}>
          <Card
            className="glass-panel"
            sx={{
              p: 2,
              height: 480,
              width: '100%',
              display: 'flex',
              flexDirection: 'column',
            }}
          >
            <DataGrid
              rows={filteredPayments}
              columns={columns}
              pageSizeOptions={[5, 10]}
              initialState={{
                pagination: { paginationModel: { pageSize: 6 } },
              }}
              disableRowSelectionOnClick
              sx={{
                border: 'none',
                color: '#f8fafc',
                '& .MuiDataGrid-cell': {
                  borderBottom: '1px solid rgba(255, 255, 255, 0.05)',
                },
                '& .MuiDataGrid-columnHeaders': {
                  backgroundColor: 'rgba(13, 17, 23, 0.9)',
                  borderBottom: '1px solid rgba(255, 255, 255, 0.1)',
                  color: '#94a3b8',
                  fontSize: '0.75rem',
                  fontWeight: 700,
                  letterSpacing: '0.04em',
                },
                '& .MuiDataGrid-footerContainer': {
                  borderTop: '1px solid rgba(255, 255, 255, 0.08)',
                  color: '#94a3b8',
                },
                '& .MuiTablePagination-root': {
                  color: '#94a3b8',
                },
              }}
            />
          </Card>
        </Grid>

        <Grid item xs={12} lg={4}>
          <PaymentTracker payments={payments} />
        </Grid>
      </Grid>

      {/* Bottom Component: Prominent Human Approval Queue */}
      <Box>
        <HumanApprovalQueue queue={queue} onQueueUpdated={handleQueueUpdated} />
      </Box>
    </Box>
  );
}
