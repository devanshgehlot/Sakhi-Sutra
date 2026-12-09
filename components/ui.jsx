export function Banner({ tone = 'info', children }) {
  return <div className={`banner banner-${tone}`} role={tone === 'error' ? 'alert' : 'status'}>{children}</div>;
}

export function Button({ variant, children, ...props }) {
  return <button className={`button ${variant || ''}`} {...props}>{children}</button>;
}

export function Card({ children }) {
  return <section className="card">{children}</section>;
}

export function StatusChip({ tone = 'info', children }) {
  return <span className={`status-chip status-${tone}`}>{children}</span>;
}
