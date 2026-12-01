import React from 'react';
import { Box, Card, Typography, Chip } from '@mui/material';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';

const dailyRevenue = [
  { day: 'Mon', revenue: 48200 },
  { day: 'Tue', revenue: 54100 },
  { day: 'Wed', revenue: 62400 },
  { day: 'Thu', revenue: 58900 },
  { day: 'Fri', revenue: 79250 },
  { day: 'Sat', revenue: 61800 },
  { day: 'Sun', revenue: 64300 },
];

const CustomBarTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    return (
      <Box
        sx={{
          backgroundColor: 'rgba(6, 8, 24, 0.95)',
          backdropFilter: 'blur(16px)',
          border: '1px solid rgba(124, 58, 237, 0.3)',
          borderRadius: '12px',
          p: 1.5,
          boxShadow: '0 8px 32px rgba(124, 58, 237, 0.25)',
        }}
      >
        <Typography variant="caption" sx={{ color: '#94a3b8', display: 'block' }}>
          {label} Settlement
        </Typography>
        <Typography variant="subtitle1" sx={{ fontWeight: 800, color: '#a78bfa' }}>
          ${payload[0].value.toLocaleString()}
        </Typography>
      </Box>
    );
  }
  return null;
};

export default function RevenueChart({ totalRevenue = 428950 }) {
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
      {/* Prominent Revenue Header */}
      <Box sx={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', mb: 2 }}>
        <Box>
          <Typography
            variant="caption"
            sx={{
              color: '#94a3b8',
              fontSize: '0.72rem',
              fontWeight: 700,
              textTransform: 'uppercase',
              letterSpacing: '0.08em',
            }}
          >
            Simulated Escrow Volume
          </Typography>
          <Typography
            variant="h4"
            sx={{
              fontWeight: 800,
              fontSize: '1.9rem',
              letterSpacing: '-0.02em',
              background: 'linear-gradient(135deg, #ffffff 0%, #a78bfa 60%, #7c3aed 100%)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              mt: 0.3,
            }}
          >
            ${totalRevenue.toLocaleString()}
          </Typography>
        </Box>

        <Chip
          size="small"
          label="+18.7% Velocity"
          sx={{
            backgroundColor: 'rgba(16, 185, 129, 0.12)',
            border: '1px solid rgba(16, 185, 129, 0.3)',
            color: '#34d399',
            fontWeight: 700,
            fontSize: '0.7rem',
          }}
        />
      </Box>

      {/* Bar Chart Canvas */}
      <Box sx={{ width: '100%', height: 230, mt: 'auto' }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={dailyRevenue} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <defs>
              <linearGradient id="purpleBarGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#a78bfa" stopOpacity={0.95} />
                <stop offset="100%" stopColor="#7c3aed" stopOpacity={0.35} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255, 255, 255, 0.05)" vertical={false} />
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
              tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`}
            />
            <Tooltip content={<CustomBarTooltip />} cursor={{ fill: 'rgba(124, 58, 237, 0.06)' }} />
            <Bar
              dataKey="revenue"
              fill="url(#purpleBarGradient)"
              radius={[6, 6, 0, 0]}
              maxBarSize={40}
            />
          </BarChart>
        </ResponsiveContainer>
      </Box>
    </Card>
  );
}
