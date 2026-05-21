export default function ProductCardSkeleton() {
  return (
    <article className="product-card skeleton-card" aria-hidden="true">
      <div className="skeleton-block skeleton-image" />
      <div className="product-body">
        <div className="skeleton-block skeleton-line skeleton-line-store" />
        <div className="skeleton-block skeleton-line skeleton-line-title" />
        <div className="skeleton-block skeleton-line skeleton-line-title short" />
        <div className="skeleton-block skeleton-line skeleton-line-muted" />
        <div className="skeleton-block skeleton-price" />
        <div className="skeleton-detail-grid">
          <div className="skeleton-block skeleton-line" />
          <div className="skeleton-block skeleton-line" />
          <div className="skeleton-block skeleton-line" />
          <div className="skeleton-block skeleton-line" />
        </div>
        <div className="skeleton-actions">
          <div className="skeleton-block skeleton-button" />
          <div className="skeleton-block skeleton-button short" />
        </div>
      </div>
    </article>
  );
}
