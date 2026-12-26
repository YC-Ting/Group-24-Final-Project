import React, {useEffect, useLayoutEffect, useRef} from 'react';

// 介面動畫。樣式在 site.css 最後的「動畫」一節；系統設定「減少動態效果」時一律不播。
export const reducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
// 新內容從哪一側滑進來：1 從右邊（往後）、-1 從左邊（往前）
export const setDirection = value => document.documentElement.style.setProperty('--dir', value < 0 ? -1 : 1);

// ── 頁籤：選取的底塊滑到新位置 ─────────────────────────────
const THUMB_GROUPS = '.tabs, .segmented, .tabbar, .welcome-switch';
const GROUPS = THUMB_GROUPS + ', .folder-tab-list';
const isSelected = item => ['aria-pressed', 'aria-current', 'aria-selected']
  .some(name => item.hasAttribute(name) && item.getAttribute(name) !== 'false');

function placeThumb(group) {
  const [item, extra] = [...group.children].filter(isSelected);
  if (!item || extra || !item.offsetWidth) {
    delete group.dataset.thumb;   // 沒有底塊時，退回按鈕自己的底色
    return;
  }
  for (const [name, value] of [['x', item.offsetLeft], ['y', item.offsetTop], ['w', item.offsetWidth], ['h', item.offsetHeight]]) {
    group.style.setProperty('--thumb-' + name, value + 'px');
  }
  if (group.dataset.thumb) return;
  group.dataset.thumb = 'still';  // 第一次直接就位，之後才滑動
  requestAnimationFrame(() => {if (group.dataset.thumb) group.dataset.thumb = 'on';});
}

// 直接觀察 aria 狀態，所有頁籤元件都不必改寫就有同樣的動作
export function watchTabs(root) {
  const last = new WeakMap();  // 群組 -> 上次選取第幾個
  const sizes = new ResizeObserver(entries => entries.forEach(entry => placeThumb(entry.target)));
  const add = group => {
    last.set(group, [...group.children].findIndex(isSelected));
    if (!group.matches(THUMB_GROUPS)) return;
    placeThumb(group);
    sizes.observe(group);
  };
  const observer = new MutationObserver(records => {
    const changed = new Set();
    for (const {type, target, addedNodes} of records) {
      if (type === 'attributes') {
        if (target.parentElement?.matches(GROUPS)) changed.add(target.parentElement);
        continue;
      }
      for (const node of addedNodes) {
        if (node.nodeType !== 1) continue;
        if (node.matches(GROUPS)) add(node);
        node.querySelectorAll(GROUPS).forEach(add);
      }
    }
    for (const group of changed) {
      const index = [...group.children].findIndex(isSelected);
      const before = last.get(group) ?? -1;
      if (index >= 0 && before >= 0 && index !== before) setDirection(index - before);
      if (index >= 0) last.set(group, index);
      if (group.matches(THUMB_GROUPS)) placeThumb(group);
    }
  });
  observer.observe(root, {subtree: true, childList: true, attributes: true,
    attributeFilter: ['aria-pressed', 'aria-current', 'aria-selected']});
}

// 同一個元件只換資料（例如換週）時，讓內容滑進來；第一次出現不播
export function useSwitchMotion(ref, value) {
  const shown = useRef(value);
  useLayoutEffect(() => {
    if (shown.current === value) return;
    shown.current = value;
    if (reducedMotion()) return;
    const from = getComputedStyle(document.documentElement).getPropertyValue('--dir') < 0 ? -1 : 1;
    ref.current?.animate([{opacity: 0, translate: from * 20 + 'px 0'}, {opacity: 1, translate: '0 0'}],
      {duration: 320, easing: 'cubic-bezier(.25, 1, .5, 1)'});
  }, [value]);
}

// ── 下拉刷新 ─────────────────────────────────────────────
// 時間與比例取自 Figma「Riff 34 Pull to Refresh」（936 px 寬換算成手機約 0.4 倍），
// 不做原稿最後那個放大蓋滿畫面的色塊。
const MAX_PULL = 97;
const HOLD = 68;       // 讀取中停住的高度
const TRIGGER = 58;    // 拉超過這裡放手才會刷新
const RISE = 28;       // 新卡片從下方多遠升上來
const RISE_MS = 533;
const STAGGER_MS = 67;
const COLLAPSE_MS = 300;
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

// 標題與頁籤留在原地，只有內容卡片重新升上來
function riseCards(inner) {
  if (reducedMotion()) return;
  [...inner.children].flatMap(item => item.classList.contains('stack') ? [...item.children] : [item])
    .filter(item => !item.matches('.sheet-title, .tabs'))
    .forEach((item, index) => {
      const delay = Math.min(index, 5) * STAGGER_MS;
      item.animate([{translate: `0 ${RISE}px`}, {translate: '0 0'}],
        {duration: RISE_MS, delay, easing: 'cubic-bezier(.25, 1, .5, 1)', fill: 'backwards'});
      item.animate([{opacity: 0}, {opacity: 1}], {duration: 100, delay, fill: 'backwards'});
    });
}

// 手指下方有自己處理拖曳的元件（路線圖），或已經往下捲的區塊時，不搶手勢
function ownsGesture(target, scroller) {
  for (let node = target; node && node !== scroller; node = node.parentElement) {
    if (node.scrollTop > 0 || getComputedStyle(node).touchAction === 'none') return true;
  }
  return false;
}

export function PullRefresh({onRefresh, label, children}) {
  const scroller = useRef(null);
  const status = useRef(null);
  const action = useRef(onRefresh);
  action.current = onRefresh;

  useEffect(() => {
    const element = scroller.current;
    const inner = element.querySelector('.page-inner');
    let start = null, pull = 0, busy = false, alive = true;
    const show = (value, phase) => {
      pull = value;
      element.style.setProperty('--pull', value + 'px');
      element.style.setProperty('--grow', Math.min(1, value / 38));
      element.style.setProperty('--turn', value * 2.5 + 'deg');
      if (phase) element.dataset.pull = phase;
      else delete element.dataset.pull;
    };
    const settle = async () => {
      show(0, 'closing');
      await wait(COLLAPSE_MS);
      if (alive && !start?.pulling && !busy) show(0, '');
    };
    const begin = event => {
      const touch = event.touches[0];
      start = !busy && event.touches.length === 1 && element.scrollTop <= 0 && !ownsGesture(event.target, element)
        ? {x: touch.clientX, y: touch.clientY, pulling: false} : null;
    };
    const move = event => {
      if (!start) return;
      const dx = event.touches[0].clientX - start.x;
      const dy = event.touches[0].clientY - start.y;
      if (event.touches.length > 1 || (!start.pulling && (dy < 0 || Math.abs(dx) > Math.abs(dy) || !event.cancelable))) {
        const pulling = start.pulling;
        start = null;
        if (pulling) settle();
        return;
      }
      if (!start.pulling && dy < 6) return;
      start.pulling = true;
      if (event.cancelable) event.preventDefault();
      show(MAX_PULL * (1 - Math.exp(-Math.max(0, dy - 6) / 130)), 'pulling');  // 越拉越緊
    };
    const end = async event => {
      const pulling = start?.pulling;
      start = null;
      if (!pulling) return;
      if (event.type === 'touchcancel' || pull < TRIGGER) {
        settle();
        return;
      }
      busy = true;
      show(HOLD, 'loading');
      status.current.textContent = label;
      try {
        await Promise.all([action.current(), wait(700)]);  // 太快回來也至少轉一圈，才看得出有刷新
      } finally {
        busy = false;
        if (alive) {
          status.current.textContent = '';
          settle();
          riseCards(inner);
        }
      }
    };
    element.addEventListener('touchstart', begin, {passive: true});
    element.addEventListener('touchmove', move, {passive: false});
    element.addEventListener('touchend', end);
    element.addEventListener('touchcancel', end);
    return () => {
      alive = false;
      element.removeEventListener('touchstart', begin);
      element.removeEventListener('touchmove', move);
      element.removeEventListener('touchend', end);
      element.removeEventListener('touchcancel', end);
    };
  }, [label]);

  return <div className="page-scroll" ref={scroller}>
    <span className="sr-only" role="status" ref={status}/>
    <div className="pull-spinner" aria-hidden="true"><div className="pull-dots">
      {Array.from({length: 8}, (_, index) => <i key={index} style={{'--i': index}}/>)}
    </div></div>
    <div className="page-inner">{children}</div>
  </div>;
}
