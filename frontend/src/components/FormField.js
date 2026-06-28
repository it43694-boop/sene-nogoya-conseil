import React from 'react';

/**
 * FormField - Reusable form field component with accessibility
 * Automatically includes label, aria-label, error handling
 */
export function FormField({
  id,
  label,
  type = 'text',
  value,
  onChange,
  onBlur,
  error,
  required = false,
  placeholder,
  disabled = false,
  className = '',
  autoComplete,
  pattern,
  minLength,
  maxLength,
  children,
  ...props
}) {
  const fieldId = id || `field-${Math.random().toString(36).substr(2, 9)}`;
  const errorId = error ? `${fieldId}-error` : undefined;

  return (
    <div className={`ag-form-field ${error ? 'is-invalid' : ''}`}>
      {label && (
        <label htmlFor={fieldId} className="ag-form-label">
          {label}
          {required && <span className="ag-required" aria-label="requis">*</span>}
        </label>
      )}
      {type === 'select' ? (
        <select
          id={fieldId}
          value={value}
          onChange={onChange}
          onBlur={onBlur}
          disabled={disabled}
          aria-invalid={!!error}
          aria-describedby={errorId}
          className={`ag-form-input ${className}`}
          {...props}
        >
          {children}
        </select>
      ) : type === 'textarea' ? (
        <textarea
          id={fieldId}
          value={value}
          onChange={onChange}
          onBlur={onBlur}
          disabled={disabled}
          placeholder={placeholder}
          required={required}
          aria-invalid={!!error}
          aria-describedby={errorId}
          className={`ag-form-input ${className}`}
          minLength={minLength}
          maxLength={maxLength}
          {...props}
        />
      ) : (
        <input
          id={fieldId}
          type={type}
          value={value}
          onChange={onChange}
          onBlur={onBlur}
          disabled={disabled}
          placeholder={placeholder}
          required={required}
          autoComplete={autoComplete}
          pattern={pattern}
          minLength={minLength}
          maxLength={maxLength}
          aria-invalid={!!error}
          aria-describedby={errorId}
          className={`ag-form-input ${className}`}
          {...props}
        />
      )}
      {error && (
        <span id={errorId} className="ag-form-error" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}

export default FormField;
