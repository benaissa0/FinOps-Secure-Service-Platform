import React from 'react';
import { Box } from '@mui/material';
import Sidebar from './Sidebar';
import Topbar from './Topbar';

export default function Layout({ children, alertCount = 3, pendingApprovalsCount = 2 }) {
  return (
    <Box
      sx={{
        display: 'flex',
        minHeight: '100vh',
        backgroundColor: '#060818',
        color: '#f8fafc',
        overflowX: 'hidden',
      }}
    >
      {/* Fixed Left Navigation Sidebar */}
      <Sidebar />

      {/* Main Container Offset by Sidebar Width (280px) */}
      <Box
        sx={{
          marginLeft: '280px',
          width: 'calc(100% - 280px)',
          minHeight: '100vh',
          display: 'flex',
          flexDirection: 'column',
          position: 'relative',
        }}
      >
        {/* Sticky Header Topbar */}
        <Topbar alertCount={alertCount} pendingApprovalsCount={pendingApprovalsCount} />

        {/* Scrollable Viewport Content */}
        <Box
          component="main"
          sx={{
            flexGrow: 1,
            p: { xs: 2.5, md: 3.5 },
            maxWidth: '1800px',
            width: '100%',
            mx: 'auto',
          }}
        >
          {children}
        </Box>
      </Box>
    </Box>
  );
}
