import React, { useState, useEffect } from 'react';
import { Box, Card, Typography } from '@mui/material';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';

export default function KpiCard({
  title,
  value,
  unit = '',
  icon: Icon,
  color = '#7c3aed',
  trend = 'up',
  trendValue = 0,
}) {
  const [displayValue, setDisplayValue] = useState(0);

  // Smooth Count-Up Animation on Mount or value change
  useEffect(() => {
    if (typeof value !== 'number') {
      setDisplayValue(value);
      return;
    }

    const duration = 1200; // ms
    const steps = 40;
    const stepTime = duration / steps;
    let currentStep = 0;

    const timer = setInterval(() => {
      currentStep++;
      const progress = currentStep / steps;
      // Ease out cubic
      const easedProgress = 1 - Math.pow(1 - progress, 3);
      const val = Math.round(value * easedProgress * 10) / 10;

      setDisplayValue(val);

      if (currentStep >= steps) {
        setDisplayValue(value);
        clearInterval(timer);
      }
    }, stepTime);

    return () => clearInterval(timer);
  }, [value]);

  const formattedDisplay =
    typeof displayValue === 'number'
      ? displayValue.toLocaleString('en-US')
      : displayValue;

  const isUp = trend === 'up';

  return (
    <Card
      className="glass-panel"
      sx={{
        p: 2.75,
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        position: 'relative',
        overflow: 'hidden',
        border: '1px solid rgba(255, 255, 255, 0.08)',
        background: 'linear-gradient(145deg, rgba(255, 255, 255, 0.04) 0%, rgba(255, 255, 255, 0.01) 100%)',
        transition: 'all 0.3s cubic-bezier(0.4, 0, 0.2, 1)',
        '&:hover': {
          transform: 'translateY(-3px)',
          borderColor: color,
          boxShadow: `0 12px 30px -5px ${color}33`,
        },
      }}
    >
      {/* Ambient background glow near the icon */}
      <Box
        sx={{
          position: 'absolute',
          top: -20,
          right: -20,
          width: 90,
          height: 90,
          borderRadius: '50%',
          background: color,
          filter: 'blur(45px)',
          opacity: 0.18,
          pointerEvents: 'none',
        }}
      />

      {/* Top Header: Metric Title + Colored Icon */}
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
        <Typography
          variant="subtitle2"
          sx={{
            color: '#94a3b8',
            fontWeight: 600,
            fontSize: '0.82rem',
            textTransform: 'uppercase',
            letterSpacing: '0.06em',
          }}
        >
          {title}
        </Typography>

        <Box
          sx={{
            width: 42,
            height: 42,
            borderRadius: '12px',
            backgroundColor: `${color}18`,
            border: `1px solid ${color}44`,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: color,
            boxShadow: `0 0 12px ${color}25`,
          }}
        >
          {Icon && <Icon sx={{ fontSize: 22 }} />}
        </Box>
      </Box>

      {/* Value Counter */}
      <Box sx={{ my: 0.5 }}>
        <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 0.75 }}>
          {unit && unit === '$' && (
            <Typography
              component="span"
              sx={{
                fontSize: '1.4rem',
                fontWeight: 700,
                color: color,
              }}
            >
              $
            </Typography>
          )}

          <Typography
            variant="h4"
            sx={{
              fontWeight: 800,
              fontSize: { xs: '1.75rem', lg: '2.1rem' },
              letterSpacing: '-0.03em',
              color: '#f8fafc',
            }}
          >
            {formattedDisplay}
          </Typography>

          {unit && unit !== '$' && (
            <Typography
              component="span"
              sx={{
                fontSize: '1rem',
                fontWeight: 700,
                color: '#94a3b8',
              }}
            >
              {unit}
            </Typography>
          )}
        </Box>
      </Box>

      {/* Trend & Context Footer */}
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mt: 1.5 }}>
        <Box
          sx={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 0.3,
            px: 1,
            py: 0.25,
            borderRadius: '6px',
            backgroundColor: isUp ? 'rgba(16, 185, 129, 0.12)' : 'rgba(239, 68, 68, 0.12)',
            border: `1px solid ${isUp ? 'rgba(16, 185, 129, 0.3)' : 'rgba(239, 68, 68, 0.3)'}`,
            color: isUp ? '#34d399' : '#f87171',
            fontSize: '0.75rem',
            fontWeight: 700,
          }}
        >
          {isUp ? <TrendingUpIcon sx={{ fontSize: 14 }} /> : <TrendingDownIcon sx={{ fontSize: 14 }} />}
          {isUp ? `+${trendValue}%` : `-${trendValue}%`}
        </Box>
        <Typography variant="caption" sx={{ color: '#64748b', fontSize: '0.72rem' }}>
          vs previous cycle
        </Typography>
      </Box>
    </Card>
  );
}
