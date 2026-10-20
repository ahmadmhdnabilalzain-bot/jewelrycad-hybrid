export function Logo({ className = "brand-mark" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 32 32" aria-hidden="true">
      <defs>
        <linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#e9c46a" />
          <stop offset="1" stopColor="#9a6f1c" />
        </linearGradient>
      </defs>
      <circle cx="16" cy="19" r="9" fill="none" stroke="url(#lg)" strokeWidth="3" />
      <path d="M11 9 L16 3 L21 9 L16 12 Z" fill="#dbe9f6" stroke="#8aa1b5" strokeWidth="1" />
    </svg>
  );
}
