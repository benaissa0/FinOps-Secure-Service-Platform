import React from 'react';
import { Box, Card, Typography, Chip } from '@mui/material';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';

const data = [
  { day: 'Mon', interactions: 1820, conversions: 1240, payments: 980 },
  { day: 'Tue', interactions: 2150, conversions: 1480, payments: 1120 },
  { day: 'Wed', interactions: 1980, conversions: 1390, payments: 1050 },
  { day: 'Thu', interactions: 2400, conversions: 1720, payments: 1340 },
  { day: 'Fri', interactions: 2890, conversions: 2100, payments: 1680 },
  { day: 'Sat', interactions: 2350, conversions: 1650, payments: 1290 },
  { day: 'Sun', interactions: 3120, conversions: 2310, payments: 1840 },
];

const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    return (
      <Box
        sx={{
          backgroundColor: 'rgba(6, 8, 24, 0.92)',
          backdropFilter: 'blur(16px)',
          border: '1px solid rgba(255, 255, 255, 0.12)',
          borderRadius: '12px',
          p: 1.5,
          boxShadow: '0 8px 32px rgba(0, 0, 0, 0.5)',
        }}
      >
        <Typography variant="subtitle2" sx={{ fontWeight: 700, color: '#f8fafc', mb: 0.5 }}>
          {label} Performance
        </Typography>
        {payload.map((entry, index) => (
          <Box key={`item-${index}`} sx={{ display: 'flex', alignItems: 'center', gap: 1, my: 0.3 }}>
            <Box sx={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: entry.color }} />
            <Typography variant="caption" sx={{ color: '#94a3b8', fontSize: '0.72rem', textTransform: 'capitalize' }}>
              {entry.name}:
            </Typography>
            <Typography variant="caption" sx={{ color: '#f8fafc', fontWeight: 700, fontSize: '0.75rem' }}>
              {entry.value.toLocaleString()}
            </Typography>
          </Box>
        ))}
      </Box>
    );
  }
  return null;
};

export default function ConversionChart() {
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
      {/* Header */}
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
        <Box>
          <Typography variant="h6" sx={{ fontWeight: 700, fontSize: '1.05rem', color: '#f8fafc' }}>
            Multi-Agent Conversion Funnel
          </Typography>
          <Typography variant="caption" sx={{ color: '#64748b' }}>
            Interaction to Escrow Settlement Conversion Velocity (7 Days)
          </Typography>
        </Box>

        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <Chip
            size="small"
            label="Avg Conv: 68.4%"
            sx={{
              backgroundColor: 'rgba(6, 182, 212, 0.12)',
              border: '1px solid rgba(6, 182, 212, 0.3)',
              color: '#06b6d4',
              fontWeight: 700,
              fontSize: '0.7rem',
            }}
          />
        </Box>
      </Box>

      {/* Chart Canvas */}
      <Box sx={{ width: '100%', height: 280, mt: 1 }}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <defs>
              <linearGradient id="colorInteractions" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#7c3aed" stopOpacity={0.35} />
                <stop offset="95%" stopColor="#7c3aed" stopOpacity={0.0} />
              </linearGradient>
              <linearGradient id="colorConversions" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.35} />
                <stop offset="95%" stopColor="#06b6d4" stopOpacity={0.0} />
              </linearGradient>
              <linearGradient id="colorPayments" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#10b981" stopOpacity={0.35} />
                <stop offset="95%" stopColor="#10b981" stopOpacity={0.0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255, 255, 255, 0.05)" />
            <XAxis
              dataKey="day"
              stroke="#64748b"
              fontSize={12}
              tickLine={false}
              axisLine={{ stroke: 'rgba(255, 255, 255, 0.08)' }}
            />
            <YAxis
              stroke="#64748b"
              fontSize={12}
              tickLine={false}
              axisLine={{ stroke: 'rgba(255, 255, 255, 0.08)' }}
              tickFormatter={(v) => `${(v / 1000).toFixed(1)}k`}
            />
            <Tooltip content={<CustomTooltip />} />
            <Legend
              wrapperStyle={{ paddingTop: 10 }}
              formatter={(value) => (
                <span style={{ color: '#94a3b8', fontSize: '0.78rem', textTransform: 'capitalize' }}>
                  {value}
                </span>
              )}
            />
            <Area
              type="monotone"
              dataKey="interactions"
              name="Interactions"
              stroke="#a78bfa"
              strokeWidth={2.5}
              fillOpacity={1}
              fill="url(#colorInteractions)"
            />
            <Area
              type="monotone"
              dataKey="conversions"
              name="Conversions"
              stroke="#06b6d4"
              strokeWidth={2.5}
              fillOpacity={1}
              fill="url(#colorConversions)"
            />
            <Area
              type="monotone"
              dataKey="payments"
              name="Payments"
              stroke="#10b981"
              strokeWidth={2.5}
              fillOpacity={1}
              fill="url(#colorPayments)"
            />
          </AreaChart>
        </ResponsiveContainer>
      </Box>
    </Card>
  );
}
