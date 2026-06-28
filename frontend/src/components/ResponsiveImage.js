import React from 'react';

/**
 * ResponsiveImage - Reusable image component with lazy-loading
 * Supports srcset, sizes, and native loading="lazy"
 */
export function ResponsiveImage({
  src,
  alt,
  className = '',
  width,
  height,
  sizes = '(max-width: 900px) 100vw, (max-width: 1200px) 50vw, 33vw',
  placeholder = 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"%3E%3Crect fill="%23e5e7eb" width="400" height="300"/%3E%3C/svg%3E',
  ...props
}) {
  const [imageSrc, setImageSrc] = React.useState(src || placeholder);
  const [isLoading, setIsLoading] = React.useState(true);

  const handleImageLoad = () => {
    setIsLoading(false);
  };

  const handleImageError = () => {
    setImageSrc(placeholder);
    setIsLoading(false);
  };

  return (
    <img
      src={imageSrc}
      alt={alt}
      className={`${className} ${isLoading ? 'loading' : 'loaded'}`}
      loading="lazy"
      decoding="async"
      width={width}
      height={height}
      sizes={sizes}
      onLoad={handleImageLoad}
      onError={handleImageError}
      {...props}
    />
  );
}

export default ResponsiveImage;
