import {useEffect, useLayoutEffect, useRef, useState} from 'react';

// 兩指縮放可捲動的區塊（行事曆週格、課表）。
// 用 touch 事件讀兩根手指的距離；只有兩指時才擋掉 Safari 預設的整頁縮放，一指照常捲動。
// 電腦上的觸控板縮放（Ctrl + 滾輪）也支援。縮放時手指中間那一點維持在原位。
export default function usePinchZoom(ref, {min = 1, max = 3} = {}) {
  const [zoom, setZoom] = useState(1);
  const zoomRef = useRef(1);
  const anchor = useRef(null);

  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    let gesture = null;
    const clamp = value => Math.min(max, Math.max(min, value));

    function apply(next, clientX, clientY) {
      const value = clamp(next);
      if (Math.abs(value - zoomRef.current) < 0.005) return;
      const box = element.getBoundingClientRect();
      const x = clientX - box.left;
      const y = clientY - box.top;
      // 記下手指中間點在內容裡的位置，換算新倍率後再把它捲回同一個螢幕位置
      anchor.current = {x, y, contentX: element.scrollLeft + x, contentY: element.scrollTop + y,
        ratio: value / zoomRef.current};
      zoomRef.current = value;
      setZoom(value);
    }

    const distance = touches => Math.hypot(touches[0].clientX - touches[1].clientX, touches[0].clientY - touches[1].clientY);
    const middle = touches => [(touches[0].clientX + touches[1].clientX) / 2, (touches[0].clientY + touches[1].clientY) / 2];

    function touchStart(event) {
      if (event.touches.length === 2) gesture = {distance: distance(event.touches), zoom: zoomRef.current};
    }
    function touchMove(event) {
      if (event.touches.length !== 2 || !gesture) return;
      event.preventDefault();
      apply(gesture.zoom * distance(event.touches) / gesture.distance, ...middle(event.touches));
    }
    function touchEnd(event) {
      if (event.touches.length < 2) gesture = null;
    }
    function wheel(event) {
      if (!event.ctrlKey) return;
      event.preventDefault();
      apply(zoomRef.current * Math.exp(-event.deltaY * 0.01), event.clientX, event.clientY);
    }
    // iOS Safari 另外有 gesture 事件會觸發整頁縮放，在這個區塊裡擋掉
    const block = event => event.preventDefault();

    element.addEventListener('touchstart', touchStart, {passive: true});
    element.addEventListener('touchmove', touchMove, {passive: false});
    element.addEventListener('touchend', touchEnd);
    element.addEventListener('touchcancel', touchEnd);
    element.addEventListener('wheel', wheel, {passive: false});
    element.addEventListener('gesturestart', block);
    element.addEventListener('gesturechange', block);
    return () => {
      element.removeEventListener('touchstart', touchStart);
      element.removeEventListener('touchmove', touchMove);
      element.removeEventListener('touchend', touchEnd);
      element.removeEventListener('touchcancel', touchEnd);
      element.removeEventListener('wheel', wheel);
      element.removeEventListener('gesturestart', block);
      element.removeEventListener('gesturechange', block);
    };
  }, [ref, min, max]);

  useLayoutEffect(() => {
    const element = ref.current;
    const point = anchor.current;
    if (!element || !point) return;
    anchor.current = null;
    element.scrollLeft = point.contentX * point.ratio - point.x;
    element.scrollTop = point.contentY * point.ratio - point.y;
  }, [ref, zoom]);

  return zoom;
}
