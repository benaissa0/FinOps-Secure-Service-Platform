import React from 'react';
import { Box, Card, Typography, Chip, Tooltip } from '@mui/material';
import { PieChart, Pie, Cell, ResponsiveContainer } from 'recharts';

const statusPalette = {
  Success: { color: '#10b981', bg: 'rgba(16, 185, 129, 0.12)' },
  Pending: { color: '#f59e0b', bg: 'rgba(245, 158, 11, 0.12)' },
  Failed: { color: '#ef4444', bg: 'rgba(239, 68, 68, 0.12)' },
  Blocked: { color: '#991b1b', bg: 'rgba(153, 27, 27, 0.2)' },
};

export default function PaymentTracker({ payments = [] }) {
  // Aggregate payment distribution
  const counts = {
    Success: 0,
    Pending: 0,
    Failed: 0,
    Blocked: 0,
  };

  payments.forEach((p) => {
    if (counts[p.status] !== undefined) {
      counts[p.status]++;
    } else {
      counts.Success++;
    }
  });

  const chartData = [
    { name: 'Success', value: counts.Success || 24, color: '#10b981' },
    { name: 'Pending', value: counts.Pending || 5, color: '#f59e0b' },
    { name: 'Failed', value: counts.Failed || 2, color: '#ef4444' },
    { name: 'Blocked', value: counts.Blocked || 3, color: '#991b1b' },
  ];

  const totalPayments = chartData.reduce((acc, curr) => acc + curr.value, 0);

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
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 1.5 }}>
        <Typography variant="h6" sx={{ fontWeight: 700, fontSize: '1.05rem', color: '#f8fafc' }}>
          Payment & Settlement Tracker
        </Typography>
        <Chip
          size="small"
          label="Multi-Rail Settlement"
          sx={{
            backgroundColor: 'rgba(6, 182, 212, 0.15)',
            border: '1px solid rgba(6, 182, 212, 0.3)',
            color: '#06b6d4',
            fontSize: '0.68rem',
            fontWeight: 700,
          }}
        />
      </Box>

      {/* Donut Chart with Center Text */}
      <Box sx={{ position: 'relative', width: '100%', height: 180 }}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={chartData}
              innerRadius={55}
              outerRadius={75}
              paddingAngle={5}
              dataKey="value"
              stroke="none"
            >
              {chartData.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={entry.color} />
              ))}
            </Pie>
          </PieChart>
        </ResponsiveContainer>

        {/* Center Text Overlay */}
        <Box
          sx={{
            position: 'absolute',
            top: '50%',
            left: '50%',
            transform: 'translate(-50%, -50%)',
            textAlign: 'center',
            pointerEvents: 'none',
          }}
        >
          <Typography
            variant="h5"
            sx={{
              fontWeight: 800,
              fontSize: '1.4rem',
              color: '#f8fafc',
              lineHeight: 1,
            }}
          >
            {totalPayments}
          </Typography>
          <Typography variant="caption" sx={{ color: '#64748b', fontSize: '0.68rem', textTransform: 'uppercase' }}>
            Transfers
          </Typography>
        </Box>
      </Box>

      {/* Legend */}
      <Box sx={{ display: 'flex', justifyContent: 'center', gap: 2, flexWrap: 'wrap', mb: 2 }}>
        {chartData.map((item) => (
          <Box key={item.name} sx={{ display: 'flex', alignItems: 'center', gap: 0.6 }}>
            <Box sx={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: item.color }} />
            <Typography variant="caption" sx={{ color: '#94a3b8', fontSize: '0.72rem', fontWeight: 600 }}>
              {item.name} ({item.value})
            </Typography>
          </Box>
        ))}
      </Box>

      {/* Recent Payments Micro-List */}
      <Typography
        variant="caption"
        sx={{
          color: '#64748b',
          fontSize: '0.68rem',
          fontWeight: 700,
          textTransform: 'uppercase',
          letterSpacing: '0.05em',
          mb: 1,
          display: 'block',
        }}
      >
        Recent Settlements
      </Typography>

      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
        {payments.slice(0, 4).map((p) => {
          const cfg = statusPalette[p.status] || statusPalette.Success;

          return (
            <Box
              key={p.id}
              sx={{
                p: 1.2,
                borderRadius: '10px',
                backgroundColor: 'rgba(255, 255, 255, 0.02)',
                border: '1px solid rgba(255, 255, 255, 0.05)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
            >
              <Box>
                <Typography
                  variant="body2"
                  sx={{
                    fontFamily: 'JetBrains Mono, monospace',
                    fontWeight: 600,
                    fontSize: '0.75rem',
                    color: '#f8fafc',
                  }}
                >
                  {p.id.length > 10 ? `${p.id.substring(0, 10)}...` : p.id}
                </Typography>
                <Typography variant="caption" sx={{ color: '#64748b', fontSize: '0.68rem' }}>
                  {p.customer} · {p.timestamp}
                </Typography>
              </Box>

              <Box sx={{ textAlign: 'right', display: 'flex', alignItems: 'center', gap: 1 }}>
                <Typography variant="body2" sx={{ fontWeight: 700, fontSize: '0.82rem', color: '#f8fafc' }}>
                  ${p.amount.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                </Typography>

                <Chip
                  size="small"
                  label={p.status}
                  sx={{
                    backgroundColor: cfg.bg,
                    color: cfg.color,
                    border: `1px solid ${cfg.color}40`,
                    fontSize: '0.65rem',
                    fontWeight: 700,
                    height: 22,
                  }}
                />
              </Box>
            </Box>
          );
        })}
      </Box>
    </Card>
  );
}
