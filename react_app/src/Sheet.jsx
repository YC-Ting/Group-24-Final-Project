import React, {useCallback, useEffect, useLayoutEffect, useRef, useState} from 'react';

// 浮在地圖上的可上拉面板。手機上有 peek / half / full 三段高度，可拖曳握把切換；
// 寬螢幕時由 CSS 改成固定在左側的側欄。
const SNAPS = ['peek', 'half', 'full'];

export default function Sheet({header, children, snap: controlled, onSnap, defaultSnap = 'half', label, className = ''}) {
  const [own, setOwn] = useState(defaultSnap);
  const snap = controlled ?? own;
  const setSnap = useCallback(value => {
    setOwn(value);
    onSnap?.(value);
  }, [onSnap]);
  const ref = useRef(null);
  const probe = useRef(null);
  const topProbe = useRef(null);
  const drag = useRef(null);
  const [heights, setHeights] = useState(null);
  const [dragHeight, setDragHeight] = useState(null);

  // 依可用空間計算三段高度；旋轉螢幕或鍵盤開合時重新計算。
  useLayoutEffect(() => {
    const element = ref.current;
    const measure = () => {
      const max = element.parentElement.clientHeight - topProbe.current.offsetHeight;
      const peek = Math.min(max, probe.current.offsetHeight);
      setHeights({peek, half: Math.max(peek, Math.round(max * 0.52)), full: max});
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element.parentElement);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (drag.current) return;
    setDragHeight(null);
  }, [snap]);

  function start(event) {
    if (!heights || event.button > 0) return;
    drag.current = {y: event.clientY, height: heights[snap], moved: false};
    event.currentTarget.setPointerCapture(event.pointerId);
  }

  function move(event) {
    const state = drag.current;
    if (!state) return;
    const delta = state.y - event.clientY;
    if (Math.abs(delta) > 6) state.moved = true;
    if (state.moved) setDragHeight(Math.max(heights.peek * 0.6, Math.min(heights.full, state.height + delta)));
  }

  function end() {
    const state = drag.current;
    drag.current = null;
    if (!state) return;
    if (!state.moved) {
      setSnap(snap === 'full' ? 'half' : snap === 'half' ? 'full' : 'half');
      return;
    }
    const current = dragHeight ?? state.height;
    const nearest = SNAPS.reduce((best, name) =>
      Math.abs(heights[name] - current) < Math.abs(heights[best] - current) ? name : best, snap);
    setDragHeight(null);
    setSnap(nearest);
  }

  const height = dragHeight ?? heights?.[snap];
  return <section ref={ref} className={('sheet ' + className).trim()} data-snap={snap} data-dragging={dragHeight != null || undefined}
    aria-label={label} style={height ? {'--sheet-height': height + 'px'} : undefined}>
    <div ref={probe} className="sheet-probe sheet-peek-probe" aria-hidden="true"/>
    <div ref={topProbe} className="sheet-probe sheet-top-probe" aria-hidden="true"/>
    <div className="sheet-grip" onPointerDown={start} onPointerMove={move} onPointerUp={end} onPointerCancel={end}>
      <button type="button" className="sheet-handle" aria-label={snap === 'full' ? '收合' : '展開'}
        onClick={event => {
          // 滑鼠與觸控由 pointer 事件處理；鍵盤操作（detail 為 0）在這裡切換。
          if (event.detail === 0) setSnap(snap === 'full' ? 'half' : 'full');
        }}/>
      {header}
    </div>
    <div className="sheet-body">{children}</div>
  </section>;
}
