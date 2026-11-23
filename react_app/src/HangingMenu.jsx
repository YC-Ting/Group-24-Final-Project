import React, {useEffect, useRef, useState} from 'react';
import {Icon} from './art';
import {CardArt, Ornament, Pin} from './menuArt';

// 功能選單：按下底部中央的按鈕後，三條繩子從上方垂下，紙卡用夾子夾著。
// 越常用的功能紙卡越大；位置與角度刻意不整齊，像隨手夾上去的。
// 每條繩子是二次貝茲曲線，紙卡掛點的高度跟著繩子的弧度。
const ROWS = [
  {height: 'var(--row-large)', sag: 20, cards: [['map', 'large', .27, -3], ['schedule', 'large', .74, 3.5]]},
  {height: 'var(--row-medium)', sag: 14, cards: [['transport', 'medium', .18, 4], ['friends', 'medium', .52, -2.5], ['expense', 'small', .85, 5]]},
  {height: 'var(--row-small)', sag: 10, cards: [['profile', 'small', .32, -4], ['ornament', 'ornament', .72, 6]]},
];
const ROPE_Y = 10;

function ropeY(t, sag) {
  return ROPE_Y + 4 * sag * t * (1 - t);
}

export default function HangingMenu({items, page, t}) {
  const [state, setState] = useState('closed');
  const button = useRef(null);
  const open = state === 'open' || state === 'closing';
  const labels = Object.fromEntries(items.map(([key, label]) => [key, label]));

  function close() {
    if (state === 'open') setState('closing');
  }

  useEffect(() => {
    if (state !== 'closing') return;
    const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const timer = setTimeout(() => {
      setState('closed');
      button.current?.focus();
    }, reduce ? 0 : 380);
    return () => clearTimeout(timer);
  }, [state]);

  useEffect(() => {
    if (state !== 'open') return;
    const current = document.querySelector('.hang-card[aria-current]') || document.querySelector('.hang-card');
    current?.focus({preventScroll: true});
    const onKey = event => {if (event.key === 'Escape') setState('closing');};
    addEventListener('keydown', onKey);
    return () => removeEventListener('keydown', onKey);
  }, [state]);

  let order = 0;
  return <>
    {open && <div className="hanging-menu" data-state={state} role="dialog" aria-modal="true" aria-label={t('功能')}
      onClick={event => {if (event.target === event.currentTarget || event.target.classList.contains('rope-row')) close();}}>
      {ROWS.map((row, rowIndex) => <div className="rope-row" key={rowIndex} style={{'--row': rowIndex, height: row.height}}>
        <svg className="rope crayon" viewBox="0 0 100 50" preserveAspectRatio="none" aria-hidden="true">
          <path d={`M-2 ${ROPE_Y} Q50 ${ROPE_Y + 2 * row.sag} 102 ${ROPE_Y}`}/>
        </svg>
        {row.cards.map(([key, size, spot, tilt]) => {
          const style = {left: spot * 100 + '%', top: ropeY(spot, row.sag) - 5, '--tilt': tilt + 'deg', '--order': order++};
          if (key === 'ornament') return <span key={key} className="hang-ornament" style={style}><Ornament/></span>;
          return <a key={key} href={'#' + key} className={'hang-card ' + size} style={style}
            aria-current={page === key ? 'page' : undefined} onClick={close}>
            <Pin/>
            <CardArt name={key}/>
            <span className="hang-label">{t(labels[key])}</span>
          </a>;
        })}
      </div>)}
    </div>}
    <button ref={button} type="button" className="menu-button" aria-expanded={state === 'open'}
      aria-label={t('功能')} onClick={() => state === 'open' ? close() : setState('open')}>
      <Icon name={state === 'open' ? 'close' : 'hang'} size={28}/>
    </button>
  </>;
}
