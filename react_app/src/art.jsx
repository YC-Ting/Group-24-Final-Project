import React from 'react';

// 手繪風圖示與插圖。線條都是 SVG，再套一層輕微抖動的濾鏡，看起來像用筆畫的。

const ICONS = {
  map: <>
    <path d="M3.6 6.3 8.9 4.1l6.2 2.3 5.3-2.1v13.4l-5.3 2.2-6.2-2.3-5.3 2.1Z"/>
    <path d="M8.9 4.2c.2 4.5-.1 9 .1 13.5M15.1 6.4c-.1 4.5.1 9 0 13.4"/>
  </>,
  calendar: <>
    <path d="M4.1 6.6c.1-.9.7-1.4 1.6-1.5 4.2-.3 8.4-.3 12.6 0 .9.1 1.5.7 1.6 1.6.3 4.2.3 8.5 0 12.7-.1.9-.7 1.4-1.6 1.5-4.2.3-8.4.3-12.6 0-.9-.1-1.5-.7-1.6-1.6-.3-4.2-.3-8.5 0-12.7Z"/>
    <path d="M4.3 9.7c5.2-.3 10.3.2 15.5-.1M8.4 3.3v3.6M15.6 3.2v3.7M8 13.4h.1M12 13.2h.1M16 13.4h.1M8.1 17h.1M12 17.1h.1"/>
  </>,
  wallet: <>
    <path d="M4.2 7.6c4.8-.5 10.6-.3 15.4.1.5 3.7.4 8.2-.1 11.8-4.8.5-10.5.4-15.3 0-.4-3.9-.4-8 0-11.9Z"/>
    <path d="M5 7.4 14.5 4.1c.8-.3 1.6.3 1.7 1.1l.2 2.3M15.9 12.6c1.5-.2 3.1-.1 3.9.1v3.2c-.9.2-2.5.3-3.9.1a1.7 1.7 0 0 1 0-3.4Z"/>
  </>,
  bus: <>
    <path d="M5.3 4.7c4.5-.9 9-.8 13.4 0 .6 4.3.6 8.8 0 13.1-4.4.6-8.9.6-13.3 0-.7-4.3-.7-8.8-.1-13.1Z"/>
    <path d="M5.5 11.2c4.3.4 8.7.3 13.1 0M7.6 20.7v-2.6M16.4 20.6v-2.7M8.3 14.8h.1M15.6 14.7h.1M9.5 7.6c1.7-.2 3.4-.2 5 0"/>
  </>,
  friends: <>
    <path d="M9 11.6c1.8 0 3.2-1.4 3.2-3.2S10.8 5.1 9 5.1 5.8 6.6 5.8 8.4s1.4 3.2 3.2 3.2Z"/>
    <path d="M3.4 19.5c.5-3.8 2.8-5.8 5.6-5.8s5.1 2 5.6 5.8M15.3 5.5c1.6-.3 3.3.8 3.4 2.6.1 1.7-1.2 3.1-2.8 3.2M16.6 13.9c2.3.4 3.7 2.2 4 5.3"/>
  </>,
  person: <>
    <path d="M12 11.9c2 0 3.6-1.6 3.6-3.7S14 4.6 12 4.6 8.4 6.2 8.4 8.2s1.6 3.7 3.6 3.7Z"/>
    <path d="M5 20.2c.7-4.1 3.5-6.4 7-6.4s6.3 2.3 7 6.4"/>
  </>,
  close: <path d="M6.2 6.4c3.9 3.6 7.7 7.4 11.6 11.3M17.6 6.2c-3.8 3.9-7.6 7.8-11.4 11.6"/>,
  hang: <>
    <path d="M2.5 5.2c6.2 2.6 12.8 2.6 19 0"/>
    <path d="M6.6 7.4 5.4 15.6l5.5.8 1.2-8.2M13.4 7.6l.7 8.3 5.5-.5-.7-8.2"/>
    <path d="M8.9 6.3v2.6M15.7 6.5v2.6"/>
  </>,
  pin: <>
    <path d="M12 21.2c-3.6-4-6.4-7.3-6.4-10.6a6.4 6.4 0 0 1 12.8 0c0 3.3-2.8 6.6-6.4 10.6Z"/>
    <path d="M12 12.7c1.2 0 2.2-1 2.2-2.2s-1-2.2-2.2-2.2-2.2 1-2.2 2.2 1 2.2 2.2 2.2Z"/>
  </>,
  wave: <>
    <path d="M12 14.6c1.3 0 2.3-1 2.3-2.3S13.3 10 12 10s-2.3 1-2.3 2.3 1 2.3 2.3 2.3Z"/>
    <path d="M7.7 8.1a6 6 0 0 0 0 8.4M16.3 8.1a6 6 0 0 1 0 8.4M4.9 5.3a10 10 0 0 0 0 14M19.1 5.3a10 10 0 0 1 0 14"/>
  </>,
};

export function Icon({name, size = 24}) {
  return <svg className="hand" viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" fill="none"
    stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{ICONS[name]}</svg>;
}

// 放在畫面最上層一次，讓 .hand 元素共用同一個抖動濾鏡。
export function HandFilter() {
  return <svg className="hand-filter" width="0" height="0" aria-hidden="true">
    <filter id="hand-drawn" x="-10%" y="-10%" width="120%" height="120%">
      <feTurbulence type="fractalNoise" baseFrequency="0.045" numOctaves="2" seed="7"/>
      <feDisplacementMap in="SourceGraphic" scale="1.5"/>
    </filter>
    {/* 粉筆／蠟筆筆觸：用細碎雜訊把線條咬出顆粒與斷點，再輕微扭曲，線條不是實心的 */}
    <filter id="crayon" x="-6%" y="-6%" width="112%" height="112%">
      <feTurbulence type="fractalNoise" baseFrequency="1.15" numOctaves="2" seed="3" result="grain"/>
      <feColorMatrix in="grain" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -2.3 1.85" result="mask"/>
      <feComposite in="SourceGraphic" in2="mask" operator="in" result="textured"/>
      <feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="2" seed="11" result="warp"/>
      <feDisplacementMap in="textured" in2="warp" scale="2.2" xChannelSelector="R" yChannelSelector="G"/>
    </filter>
    {/* 用斜線排線代替實心塗色 */}
    <pattern id="hatch" width="3.2" height="3.2" patternUnits="userSpaceOnUse" patternTransform="rotate(38)">
      <path d="M0 0v3.2" stroke="#2a2a28" strokeWidth=".9"/>
    </pattern>
  </svg>;
}

const INK = {fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round'};

// 各頁標題旁的小插圖。
const DOODLES = {
  map: <>
    <path d="M30 70c8-1 52-2 62 0" {...INK}/>
    <path d="M40 69V58M40 22 28 40h7l-9 11h8l-10 12h33l-10-12h8l-9-11h7Z" {...INK} fill="url(#hatch)"/>
    <path d="M80 50c-6-7-10-12-10-17a10 10 0 0 1 20 0c0 5-4 10-10 17Z" {...INK} fill="var(--paper)"/>
    <circle cx="80" cy="33" r="3.5" {...INK}/>
    <path d="M96 22c2-2 5-2 7 0M99 16c4-3 9-3 12 1" {...INK} strokeWidth="1.6"/>
  </>,
  schedule: <>
    <path d="M34 18c13-1 27-1 40 0 1 17 1 35 0 52-13 1-27 1-40 0-1-17-1-35 0-52Z" {...INK} fill="var(--paper)"/>
    <path d="M40 14v8M50 13v8M60 13v8M70 14v8M41 34h26M41 43h20M41 52h24" {...INK}/>
    <path d="m82 64 16-30 6 3-16 30-7 3Z" {...INK} fill="url(#hatch)"/>
    <path d="m95 40 6 3" {...INK}/>
    <path d="M16 62c4-6 10-8 14-5-3 5-8 7-14 5ZM22 60l8-4" {...INK} strokeWidth="1.6" fill="url(#hatch)"/>
  </>,
  expense: <>
    <path d="M42 30c-3 0-4-8 0-8h32c4 0 3 8 0 8M42 30c-6 6-8 30-2 38 9 4 27 4 36 0 6-8 4-32-2-38Z" {...INK} fill="var(--paper)"/>
    <circle cx="52" cy="54" r="7" {...INK} fill="url(#hatch)"/>
    <circle cx="65" cy="58" r="6" {...INK} fill="url(#hatch)"/>
    <path d="M52 51v6M65 55v6" {...INK} strokeWidth="1.6"/>
    <circle cx="92" cy="22" r="7" {...INK} fill="url(#hatch)"/>
    <path d="M92 19v6M84 32l-4 4M100 32l3 4" {...INK} strokeWidth="1.6"/>
  </>,
  transport: <>
    <path d="M8 72c30-2 74-2 104 0" {...INK}/>
    <path d="M18 34c0-5 3-8 8-8h50c8 0 13 8 15 20l1 14H18Z" {...INK} fill="var(--paper)"/>
    <path d="M25 34h14v10H25ZM45 34h14v10H45ZM65 34h12l3 10H65Z" {...INK} fill="url(#hatch)"/>
    <circle cx="32" cy="62" r="6" {...INK} fill="var(--paper)"/>
    <circle cx="78" cy="62" r="6" {...INK} fill="var(--paper)"/>
    <path d="M104 70V58M104 30 95 44h5l-7 9h22l-7-9h5Z" {...INK} fill="url(#hatch)"/>
  </>,
  friends: <>
    <path d="M10 66c30-3 70-4 100-1" {...INK}/>
    <path d="M30 64c-10 0-14-9-12-18 2-8 9-13 17-12 9 1 14 9 12 18-1 7-8 12-17 12Z" {...INK} fill="var(--paper)"/>
    <path d="M45 40l8 2-7 4M30 44h.1M24 64v6M33 64v6" {...INK}/>
    <path d="M78 64c-9 0-15-7-14-16 1-8 7-14 15-14 9 0 15 7 14 16-1 8-7 14-15 14Z" {...INK} fill="url(#hatch)"/>
    <path d="M64 44l-8 2 7 4M78 44h.1M74 64v6M83 64v6" {...INK}/>
    <path d="M52 22c2-4 6-4 6 0 0-4 4-4 6 0 1 4-6 8-6 8s-7-4-6-8Z" {...INK} strokeWidth="1.6" fill="url(#hatch)"/>
  </>,
  profile: <>
    <path d="M24 24c24-2 48-2 72 0 2 14 2 30 0 44-24 2-48 2-72 0-2-14-2-30 0-44Z" {...INK} fill="var(--paper)"/>
    <circle cx="44" cy="44" r="10" {...INK} fill="url(#hatch)"/>
    <path d="M40 43h.1M48 43h.1M41 48c2 2 4 2 6 0M62 38h22M62 46h16M62 54h20" {...INK}/>
    <path d="M52 16c4 0 8 0 16 0v10H52Z" {...INK} fill="url(#hatch)"/>
  </>,
};

export function Doodle({name}) {
  const art = DOODLES[name] || DOODLES.map;
  return <svg className="doodle crayon" viewBox="0 0 120 84" aria-hidden="true">
    <g className="sketch-pass">{art}</g>{art}
  </svg>;
}

// 登入頁的層疊山林（取自霧中松林的色調）。用固定亂數種子，每次畫出來都一樣。
function random(seed) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function pine(x, base, height) {
  const tiers = 5;
  const right = [];
  for (let i = 1; i <= tiers; i++) {
    const y = base - height + (height * 0.9 * i) / tiers;
    const w = height * 0.1 * i + 2;
    right.push([w, y]);
    if (i < tiers) right.push([w * 0.4, y - height * 0.03]);
  }
  const trunk = height * 0.035;
  const bottom = right.at(-1)[1];
  const points = [[x, base - height], ...right.map(([w, y]) => [x + w, y]),
    [x + trunk, bottom], [x + trunk, base], [x - trunk, base], [x - trunk, bottom],
    ...[...right].reverse().map(([w, y]) => [x - w, y])];
  return points.map(point => point.map(value => value.toFixed(1)).join(',')).join(' ');
}

function forest(seed, count, base, minHeight, maxHeight, width = 400) {
  const next = random(seed);
  return Array.from({length: count}, (_, i) => {
    const x = (i + next() * 0.8) * (width / count);
    const height = minHeight + next() * (maxHeight - minHeight);
    return pine(x, base + next() * 8, height);
  });
}

const ROWS = [
  {seed: 3, count: 26, base: 196, min: 28, max: 46, fill: '#9ab4a6'},
  {seed: 11, count: 20, base: 236, min: 46, max: 74, fill: '#6f9583'},
  {seed: 23, count: 14, base: 290, min: 80, max: 126, fill: '#4a6b5f'},
];

export function Landscape() {
  return <svg className="landscape" viewBox="0 0 400 300" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
    <defs>
      <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor="#e7e9da"/><stop offset="1" stopColor="#d9e3d8"/>
      </linearGradient>
      <linearGradient id="mist" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor="#eef0e6" stopOpacity="0"/><stop offset="1" stopColor="#eef0e6" stopOpacity=".75"/>
      </linearGradient>
    </defs>
    <rect width="400" height="300" fill="url(#sky)"/>
    <path d="M0 150 60 96l40 30 62-62 54 50 40-24 64 56 44-30 36 26v158H0Z" fill="#c9d6cb"/>
    <path d="M0 176 50 140l46 22 58-40 70 52 54-30 62 40 60-26v162H0Z" fill="#b4c7ba"/>
    <rect y="150" width="400" height="60" fill="url(#mist)"/>
    {ROWS.map(row => <g key={row.seed} fill={row.fill}>
      {forest(row.seed, row.count, row.base, row.min, row.max).map((points, i) => <polygon key={i} points={points}/>)}
    </g>)}
    <rect y="248" width="400" height="52" fill="#3f5c52"/>
  </svg>;
}
