// Logo KB Assistant: buku terbuka + kaca pembesar (menemukan pengetahuan) + kilau kecil (AI).
export function Logo({ size = 40 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" fill="none" aria-label="KB Assistant">
      <defs>
        <linearGradient id="kb-bg" x1="4" y1="2" x2="44" y2="46" gradientUnits="userSpaceOnUse">
          <stop stopColor="#bfd5f6" />
          <stop offset="1" stopColor="#5b88d0" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="44" height="44" rx="13" fill="url(#kb-bg)" />
      {/* buku terbuka */}
      <path d="M10 15.5c3.6-1.6 7.4-1.6 11 .6v17.4c-3.6-2.2-7.4-2.2-11-.6V15.5Z" fill="#fff" fillOpacity=".95" />
      <path d="M21 16.1c2.2-1.3 4.6-1.9 7-1.8v10.1" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M13.5 20h4.2M13.5 24h4.2" stroke="#9dbdee" strokeWidth="1.8" strokeLinecap="round" />
      {/* kaca pembesar */}
      <circle cx="30.5" cy="28.5" r="5.6" fill="#eef4fd" stroke="#fff" strokeWidth="2.4" />
      <path d="M34.6 32.6 38.5 36.5" stroke="#fff" strokeWidth="2.8" strokeLinecap="round" />
      {/* kilau AI */}
      <path d="M36 9.5l.9 2.4 2.4.9-2.4.9-.9 2.4-.9-2.4-2.4-.9 2.4-.9.9-2.4Z" fill="#fff" />
    </svg>
  );
}
