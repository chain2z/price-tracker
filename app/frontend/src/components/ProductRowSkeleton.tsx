export default function ProductRowSkeleton() {
  return (
    <tr className="skeleton-row" aria-hidden="true">
      <td><div className="skeleton-block skeleton-line skeleton-line-store" /></td>
      <td>
        <div className="skeleton-block skeleton-line skeleton-line-title" />
        <div className="skeleton-block skeleton-line skeleton-line-title short" />
      </td>
      <td className="td-right"><div className="skeleton-block skeleton-line skeleton-line-cell" /></td>
      <td className="td-right"><div className="skeleton-block skeleton-line skeleton-line-cell" /></td>
      <td className="td-right"><div className="skeleton-block skeleton-line skeleton-line-cell" /></td>
      <td><div className="skeleton-block skeleton-line skeleton-line-cell" /></td>
      <td className="td-right"><div className="skeleton-block skeleton-line skeleton-line-cell" /></td>
      <td>
        <div className="skeleton-actions">
          <div className="skeleton-block skeleton-button short" />
          <div className="skeleton-block skeleton-button short" />
        </div>
      </td>
    </tr>
  );
}
