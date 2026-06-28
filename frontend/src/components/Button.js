import React from 'react';

/**
 * Button - Reusable button component with accessibility
 * Supports multiple variants (primary, secondary, danger, etc.)
 */
export function Button({
  children,
  variant = 'primary',
  size = 'md',
  disabled = false,
  isLoading = false,
  onClick,
  type = 'button',
  className = '',
  title,
  ariaLabel,
  ...props
}) {
  const baseClass = 'ag-btn';
  const variantClass = {
    primary: 'ag-btn--primary',
    secondary: 'ag-btn-secondary',
    danger: 'ag-btn--danger',
    success: 'ag-btn--success',
  }[variant] || '';

  const sizeClass = {
    sm: 'ag-btn--sm',
    md: '',
    lg: 'ag-btn--lg',
  }[size] || '';

  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled || isLoading}
      className={`${baseClass} ${variantClass} ${sizeClass} ${className}`.trim()}
      title={title}
      aria-label={ariaLabel}
      aria-busy={isLoading}
      {...props}
    >
      {isLoading ? (
        <>
          <span className="ag-btn-spinner" aria-hidden="true">⏳</span>
          {children}
        </>
      ) : (
        children
      )}
    </button>
  );
}

export default Button;
