import React from 'react';

// 功能選單紙卡的手繪插圖，參考提供素材的特徵：
// ・蠟筆／粉筆般有顆粒、會斷的線（#crayon 濾鏡），並重描一次略微錯開，像鉛筆來回描過
// ・大面積不塗實色，改用斜線排線（#hatch）
// ・貓咪是蓬鬆的毛邊輪廓、點點眼、ω 嘴、斜線腮紅、長鬍鬚
// ・物件周圍有四角閃光、小星星、亮光短線，紙面上灑一些小墨點
// ・中間大量留白放文字；全部只有墨線，不上色
// 每張卡的畫布都是 100 × 116，文字區大約在 y 50–76。
const INK = {fill: 'none', stroke: 'currentColor', strokeWidth: 1.9, strokeLinecap: 'round', strokeLinejoin: 'round'};
const THIN = {...INK, strokeWidth: 1.3};
const PAPER = '#fffefa';
const HATCH = 'url(#hatch)';

function Cat({x, y, s = 1, flip = false}) {
  return <g transform={`translate(${x} ${y}) scale(${flip ? -s : s} ${s})`}>
    {/* 蓬鬆毛邊的頭與尖耳朵 */}
    <path {...INK} fill={PAPER} d="M-10 -8-8.2-18.5-2.2-11.8C-.2-12.4 1.8-12.4 3.8-11.8L9.6-18.6 10.4-7.6 13.4-6.4 11.2-4.2 14.8-2.2 11.6-.4 14.2 2.6 10.6 3.6C9.2 9 5 11.2 0 11.2-5 11.2-9.2 9-10.6 4L-14.2 3-11.2 1-14.8-1.4-11.6-3.4-13.8-6Z"/>
    <path {...THIN} d="M-7.6-14.6-5.4-11.6M-6.3-15.6-4.2-12.6M6.4-15.2 5-12M7.6-14.2 6.2-11.2"/>
    <circle cx="-4.6" cy=".6" r="1.25" fill="currentColor"/>
    <circle cx="4.6" cy=".6" r="1.25" fill="currentColor"/>
    <path {...THIN} d="M-1.9 4q.95 1.4 1.9 0 .95 1.4 1.9 0"/>
    <path {...THIN} strokeWidth="1" d="M-11.5 2.2-19 .4M-11.2 5-18.6 6.6M11.5 2.2 19 .4M11.2 5 18.6 6.6"/>
    <path {...THIN} strokeWidth=".9" d="M-8.8 6.6l1.5-1.9M-7 7l1.5-1.9M-5.2 7.2l1.3-1.6M5.6 5.2l1.5-1.9M7.4 5.6l1.5-1.9"/>
  </g>;
}

function Sparkle({x, y, r}) {
  const k = r * 0.16;
  return <path {...THIN} d={`M${x} ${y - r}C${x + k} ${y - k} ${x + k} ${y - k} ${x + r} ${y}C${x + k} ${y + k} ${x + k} ${y + k} ${x} ${y + r}C${x - k} ${y + k} ${x - k} ${y + k} ${x - r} ${y}C${x - k} ${y - k} ${x - k} ${y - k} ${x} ${y - r}Z`}/>;
}

function Star({x, y, r, hatch = false}) {
  const points = Array.from({length: 10}, (_, i) => {
    const angle = -Math.PI / 2 + (i * Math.PI) / 5 + (i % 3) * .04;
    const radius = i % 2 ? r * 0.44 : r * (1 - (i % 4) * .05);
    return `${(x + radius * Math.cos(angle)).toFixed(1)},${(y + radius * Math.sin(angle)).toFixed(1)}`;
  }).join(' ');
  return <polygon points={points} {...INK} strokeWidth="1.5" fill={hatch ? HATCH : PAPER}/>;
}

function Asterisk({x, y, r}) {
  const d = r * .7;
  return <path {...THIN} strokeWidth="1.1"
    d={`M${x} ${y - r}V${y + r}M${x - r} ${y}H${x + r}M${x - d} ${y - d}L${x + d} ${y + d}M${x + d} ${y - d}L${x - d} ${y + d}`}/>;
}

// 物件旁的亮光短線（三條放射狀短線）
function Shine({x, y, a = 0}) {
  return <path {...THIN} transform={`translate(${x} ${y}) rotate(${a})`} d="M0-4.5v-2.5M3.2-3.2l1.8-1.8M4.5 0h2.5"/>;
}

// 紙面上的小墨點，位置固定、避開中間的文字區
function Specks({seed}) {
  let value = seed;
  const next = () => (value = (value * 9301 + 49297) % 233280) / 233280;
  const dots = [];
  while (dots.length < 9) {
    const x = 6 + next() * 88;
    const y = 4 + next() * 108;
    if (y > 46 && y < 80 && x > 18 && x < 82) continue;
    dots.push(<circle key={dots.length} cx={x.toFixed(1)} cy={y.toFixed(1)} r={(.45 + next() * .6).toFixed(2)} fill="currentColor"/>);
  }
  return <g opacity=".75">{dots}</g>;
}

const ART = {
  map: <>
    <g transform="translate(0 -8)">
      <path {...INK} fill={PAPER} d="M20 41l18.5-5.2L58 41l19.5-5.6V53l-19.5 5.4L38.5 53 20 58.4Z"/>
      <path {...INK} fill={HATCH} d="M38.5 35.8 58 41v17.4L38.5 53Z"/>
      <path {...THIN} strokeDasharray="1.6 3" d="M24 52c5-6 9-5 12-2M60 50c4-5 8-6 14-2"/>
      <Cat x={30} y={30} s={.92}/>
      <path {...INK} fill={PAPER} d="M23.4 38.6q0 3.2 3 3.2 3 0 3-3.2M32.6 38.2q0 3.2 3 3.2 3 0 3-3.2"/>
      <path {...INK} fill={HATCH} d="M71 31.5c-4-4.4-6.2-7.4-6.2-10.3a6.2 6.2 0 0 1 12.4 0c0 2.9-2.2 5.9-6.2 10.3Z"/>
      <circle cx="71" cy="21.2" r="2.1" {...INK} fill={PAPER}/>
      <Shine x={80} y={18} a={10}/>
    </g>
    <path {...THIN} strokeDasharray="2.2 3.4" d="M10 106c9-9 18 3 27-4s17-8 25-2 14 2 20-5"/>
    <path {...INK} d="M86 107v-6"/>
    <path {...INK} fill={HATCH} d="M86 82l-6.5 9.5h3.8l-4.8 7.4h15l-4.8-7.4h3.8Z"/>
    <Sparkle x={12} y={14} r={5}/>
    <Sparkle x={89} y={9} r={3.4}/>
    <Asterisk x={18} y={88} r={2.8}/>
    <Specks seed={3}/>
  </>,
  schedule: <>
    <path {...INK} fill={PAPER} d="M28.5 13.5c14-.8 28-.8 43 0 .8 10.5.8 21 0 31.5-14.5.8-29 .8-43 0-.8-10.5-.8-21 0-31.5Z"/>
    <path {...INK} fill={HATCH} d="M28.6 13.6c14-.8 28-.8 42.8 0l.1 7.4H28.5Z"/>
    <path {...INK} d="M38 9v7.5M62 9v7.5"/>
    <path {...INK} strokeWidth="2.4" d="M36 28h.1M43 28h.1M57 28h.1M64 28h.1M36 36h.1M43 36h.1M57 36h.1M64 36h.1"/>
    <path {...INK} d="M47 34.5l3 3 5.2-6"/>
    <Shine x={74} y={10} a={20}/>
    <path {...INK} fill={PAPER} d="M12 109l19-19 4.6 4.6-19 19-6 1.3Z"/>
    <path {...INK} fill={HATCH} d="M27.5 93.5l4.6 4.6 3.5-3.5-4.6-4.6Z"/>
    <path {...THIN} d="M11.6 108.6l3.8 3.8"/>
    <Cat x={74} y={94} s={1}/>
    <path {...INK} d="M64 105c0 3 3 4.5 6 4.5h8c3.5 0 5.5-1.6 5.5-4.5M84.5 105c6 1 9.5-3 7-7.5"/>
    <Sparkle x={16} y={22} r={4.6}/>
    <Sparkle x={86} y={26} r={3.6}/>
    <Asterisk x={48} y={104} r={2.8}/>
    <Specks seed={11}/>
  </>,
  expense: <>
    <path {...INK} fill={HATCH} d="M37 10h26v4H37Z"/>
    <path {...INK} fill={PAPER} d="M39.5 14c-1 2-1 3.2.2 4.4C34.5 21.5 33 34 35 40c6.5 3 23.5 3 30 0 2-6 .5-18.5-4.7-21.6 1.2-1.2 1.2-2.4.2-4.4"/>
    <circle cx="45" cy="32" r="4.8" {...INK} fill={HATCH}/>
    <circle cx="55.6" cy="34.4" r="4.2" {...INK} fill={PAPER}/>
    <path {...THIN} d="M55.6 32.4v4"/>
    <Shine x={67} y={16} a={15}/>
    <ellipse cx="26" cy="107" rx="9.5" ry="3.2" {...INK} fill={PAPER}/>
    <ellipse cx="26" cy="102" rx="9.5" ry="3.2" {...INK} fill={HATCH}/>
    <ellipse cx="26" cy="97" rx="9.5" ry="3.2" {...INK} fill={PAPER}/>
    <circle cx="71" cy="99" r="7" {...INK} fill={PAPER}/>
    <path {...THIN} d="M71 95.2v7.6M68.6 97h4.8"/>
    <Sparkle x={86} y={92} r={3.6}/>
    <Sparkle x={18} y={18} r={3.6}/>
    <Specks seed={7}/>
  </>,
  transport: <>
    <path {...INK} fill={PAPER} d="M16 23h52c7 0 10.5 5.4 11 13v8H16Z"/>
    <path {...THIN} fill={HATCH} d="M21 27h12v8.5H21ZM37 27h12v8.5H37ZM53 27h10.5l2.6 8.5H53Z"/>
    <circle cx="28" cy="45" r="5" {...INK} fill={HATCH}/>
    <circle cx="66" cy="45" r="5" {...INK} fill={HATCH}/>
    <path {...THIN} d="M3 28h8M1.5 34h10M5 40h6"/>
    <Cat x={58} y={14} s={.6}/>
    <path {...THIN} strokeDasharray="5 4" d="M6 107h88"/>
    <path {...INK} d="M84 107V87"/>
    <path {...INK} fill={PAPER} d="M77.5 78.5h13v8.5h-13Z"/>
    <path {...THIN} d="M80.5 82.7h7"/>
    <path {...THIN} d="M14 107c0-3 2-5 4.2-6.6M18.4 107c0-2.6 1.3-4.6 3.4-5.6M10 107c0-2-.9-3.6-2.3-4.6"/>
    <Sparkle x={30} y={92} r={4}/>
    <Asterisk x={90} y={12} r={2.8}/>
    <Specks seed={5}/>
  </>,
  friends: <>
    <path {...INK} d="M6 46c22-3 54-3.4 88-1"/>
    <path {...INK} fill={PAPER} d="M30 44c-9.4 0-12.6-8.4-10.4-15.6 2-7.4 8.4-10.4 14.6-9.4 7.2 1 11.4 7.4 10.4 14.6-1 6.4-6.2 10.4-14.6 10.4Z"/>
    <path {...THIN} fill={HATCH} d="M24.6 33.6c3.2 3.6 8 3.8 11 1-2.4-3.6-7.6-4.4-11-1Z"/>
    <path {...THIN} d="M44 31l5.4 1-4.2 3.2M28 44v4.4M33 44v4.4"/>
    <circle cx="37.4" cy="28.4" r="1.2" fill="currentColor"/>
    <path {...INK} fill={PAPER} d="M70 44c9.4 0 12.6-8.4 10.4-15.6-2-7.4-8.4-10.4-14.6-9.4-7.2 1-11.4 7.4-10.4 14.6 1 6.4 6.2 10.4 14.6 10.4Z"/>
    <path {...THIN} fill={HATCH} d="M75.4 33.6c-3.2 3.6-8 3.8-11 1 2.4-3.6 7.6-4.4 11-1Z"/>
    <path {...THIN} d="M56 31l-5.4 1 4.2 3.2M67 44v4.4M72 44v4.4"/>
    <circle cx="62.6" cy="28.4" r="1.2" fill="currentColor"/>
    <path {...INK} fill={HATCH} strokeWidth="1.5" d="M50 14c1-2.8 5-2.8 5 .2 0 3-5 5.8-5 5.8s-5-2.8-5-5.8c0-3 4-3 5-.2Z"/>
    <Shine x={58} y={11} a={0}/>
    <Star x={78} y={95} r={7.5}/>
    <Sparkle x={22} y={96} r={4.6}/>
    <Asterisk x={50} y={107} r={2.8}/>
    <Specks seed={13}/>
  </>,
  profile: <>
    <path {...THIN} d="M50 4 34 12M50 4l16 8"/>
    <circle cx="50" cy="4" r="1.6" fill="currentColor"/>
    <path {...INK} fill={HATCH} d="M29.5 10.5h41v36h-41Z"/>
    <path {...INK} fill={PAPER} d="M34.5 15.5h31v26h-31Z"/>
    <Cat x={50} y={31} s={.8}/>
    <path {...THIN} d="M30 99h40M36 107h28"/>
    <Sparkle x={82} y={92} r={4}/>
    <Shine x={74} y={10} a={20}/>
    <Asterisk x={18} y={95} r={2.8}/>
    <Specks seed={17}/>
  </>,
};

// 重描一次、稍微錯開，模擬鉛筆來回描的痕跡
function Sketch({children}) {
  return <><g className="sketch-pass">{children}</g>{children}</>;
}

export function CardArt({name}) {
  return <svg className="card-art crayon" viewBox="0 0 100 116" aria-hidden="true"><Sketch>{ART[name]}</Sketch></svg>;
}

// 第三條繩子上的裝飾小星星（不是按鈕）
export function Ornament() {
  return <svg className="ornament crayon" viewBox="0 0 60 64" aria-hidden="true"><Sketch>
    <path {...THIN} d="M30 0v14"/>
    <Star x={30} y={30} r={15}/>
    <circle cx="25.5" cy="28" r="1.2" fill="currentColor"/>
    <circle cx="34.5" cy="28" r="1.2" fill="currentColor"/>
    <path {...THIN} d="M28 32q2 2 4 0M22.5 32.5l1.2-1.4M24 33l1.2-1.4M35 31.5l1.2-1.4M36.5 32l1.2-1.4"/>
    <Sparkle x={52} y={50} r={4.4}/>
    <Asterisk x={8} y={48} r={2.8}/>
  </Sketch></svg>;
}

export function Pin() {
  return <svg className="hang-pin crayon" viewBox="0 0 14 28" aria-hidden="true">
    <rect x="3" y="1" width="8" height="26" rx="2" {...INK} fill={PAPER} strokeWidth="1.5"/>
    <path {...THIN} d="M7 3v8M7 17v8"/>
    <circle cx="7" cy="14" r="2.3" {...THIN}/>
  </svg>;
}
