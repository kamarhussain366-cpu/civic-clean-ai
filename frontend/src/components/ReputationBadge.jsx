import React from 'react';

const ReputationBadge = ({ score, tier }) => {
  const getBadgeStyle = () => {
    switch (tier) {
      case 'Trusted':
        return { backgroundColor: '#d4edda', color: '#155724', border: '1px solid #c3e6cb' };
      case 'Regular':
        return { backgroundColor: '#cce5ff', color: '#004085', border: '1px solid #b8daff' };
      case 'Low Trust':
        return { backgroundColor: '#f8d7da', color: '#721c24', border: '1px solid #f5c6cb' };
      default:
        return { backgroundColor: '#e2e3e5', color: '#383d41', border: '1px solid #d6d8db' };
    }
  };

  return (
    <span style={{
      display: 'inline-flex',
      alignItems: 'center',
      padding: '4px 8px',
      borderRadius: '12px',
      fontSize: '12px',
      fontWeight: 'bold',
      ...getBadgeStyle()
    }}>
      ⭐ {tier} ({score})
    </span>
  );
};

export default ReputationBadge;