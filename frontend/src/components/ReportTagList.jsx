import { Tag } from 'lucide-react';

function getTagVariant(tag) {
  const normalized = String(tag || '').toLowerCase();
  if (['completed', 'success', 'verified'].includes(normalized)) return 'badge-success';
  if (['failed', 'error'].includes(normalized)) return 'badge-danger';
  if (['pdf-summary', 'pdf-collection', 'document-ai', 'gemini'].includes(normalized)) {
    return 'badge-info';
  }
  if (['execution-report', 'file-report', 'duplicates'].includes(normalized)) {
    return 'badge-warning';
  }
  return 'badge-neutral';
}

export default function ReportTagList({ tags = [], activeTag = '', onTagClick = null }) {
  if (!Array.isArray(tags) || tags.length === 0) return null;

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
      {tags.map((tag) => {
        const variant = getTagVariant(tag);
        const isActive = activeTag && activeTag === tag;
        if (onTagClick) {
          return (
            <button
              key={tag}
              type="button"
              className={`badge ${variant} mono`}
              onClick={() => onTagClick(isActive ? '' : tag)}
              style={{
                border: isActive ? '1px solid var(--accent-cyan)' : '1px solid transparent',
                cursor: 'pointer',
                textTransform: 'none',
              }}
            >
              <Tag size={11} />
              <span>{tag}</span>
            </button>
          );
        }
        return (
          <span
            key={tag}
            className={`badge ${variant} mono`}
            style={{ textTransform: 'none' }}
          >
            <Tag size={11} />
            <span>{tag}</span>
          </span>
        );
      })}
    </div>
  );
}
