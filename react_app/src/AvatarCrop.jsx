import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';

// 頭像裁切視窗：圓形取景框，可拖曳移動、滑桿／雙指／滑鼠滾輪縮放，方向鍵與 +/- 也能操作。
// 按「套用」後輸出 256×256 的 JPEG data URL（伺服器會再縮成 96×96）。
const OUTPUT = 256;
const MAX_ZOOM = 4;
const PREVIEW_SIDE = 1200;

export default function AvatarCrop({file, t, onApply, onCancel}) {
  const dialog = useRef(null);
  const stage = useRef(null);
  const pointers = useRef(new Map());
  const gesture = useRef(null);
  const [image, setImage] = useState(null);
  const [failed, setFailed] = useState(false);
  const [size, setSize] = useState(280);
  const [view, setView] = useState({zoom: 1, x: 0, y: 0});

  useEffect(() => {dialog.current.showModal();}, []);

  // 手機照片常有 4000 px 以上，直接拿來拖曳縮放會很卡（甚至轉不出來）。
  // 先縮成長邊 1200 px 的副本，裁切品質不受影響（最後只輸出 256 px）。
  useEffect(() => {
    let alive = true;
    const urls = [];
    const show = url => {
      const source = new Image();
      source.onload = () => {if (alive) setImage(source);};
      source.onerror = () => {if (alive) setFailed(true);};
      source.src = url;
    };
    (async () => {
      const original = URL.createObjectURL(file);
      urls.push(original);
      try {
        const bitmap = await createImageBitmap(file, {imageOrientation: 'from-image'});
        const scale = Math.min(1, PREVIEW_SIDE / Math.max(bitmap.width, bitmap.height));
        if (scale === 1) {bitmap.close?.(); show(original); return;}
        const canvas = document.createElement('canvas');
        canvas.width = Math.round(bitmap.width * scale);
        canvas.height = Math.round(bitmap.height * scale);
        canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
        bitmap.close?.();
        const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', .92));
        if (!blob) throw new Error('canvas');
        const small = URL.createObjectURL(blob);
        urls.push(small);
        if (alive) show(small);
      } catch {
        // 舊瀏覽器沒有 createImageBitmap：退回直接讀原圖
        if (alive) show(original);
      }
    })();
    return () => {
      alive = false;
      urls.forEach(url => URL.revokeObjectURL(url));
    };
  }, [file]);

  useLayoutEffect(() => {
    if (!stage.current) return;
    const measure = () => setSize(stage.current.clientWidth);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(stage.current);
    return () => observer.disconnect();
  }, [image]);

  // 縮放倍率 1 時，圖片剛好蓋滿取景框的短邊
  const base = image ? size / Math.min(image.naturalWidth, image.naturalHeight) : 1;
  const width = image ? image.naturalWidth * base * view.zoom : 0;
  const height = image ? image.naturalHeight * base * view.zoom : 0;

  function clamp({zoom, x, y}) {
    zoom = Math.min(MAX_ZOOM, Math.max(1, zoom));
    const w = image.naturalWidth * base * zoom;
    const h = image.naturalHeight * base * zoom;
    const limitX = (w - size) / 2;
    const limitY = (h - size) / 2;
    return {zoom, x: Math.max(-limitX, Math.min(limitX, x)), y: Math.max(-limitY, Math.min(limitY, y))};
  }

  // 以取景框中心為基準縮放，畫面中央的內容保持不動
  function zoomTo(next, current = view) {
    const ratio = Math.min(MAX_ZOOM, Math.max(1, next)) / current.zoom;
    setView(clamp({zoom: current.zoom * ratio, x: current.x * ratio, y: current.y * ratio}));
  }

  function pointerDown(event) {
    if (event.button > 0) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    pointers.current.set(event.pointerId, {x: event.clientX, y: event.clientY});
    startGesture();
  }

  function startGesture() {
    const points = [...pointers.current.values()];
    gesture.current = {view, points: points.map(point => ({...point}))};
  }

  function pointerMove(event) {
    if (!pointers.current.has(event.pointerId)) return;
    pointers.current.set(event.pointerId, {x: event.clientX, y: event.clientY});
    const start = gesture.current;
    const points = [...pointers.current.values()];
    if (points.length === 1 && start.points.length === 1) {
      setView(clamp({...start.view, x: start.view.x + points[0].x - start.points[0].x, y: start.view.y + points[0].y - start.points[0].y}));
    } else if (points.length >= 2 && start.points.length >= 2) {
      const distance = pair => Math.hypot(pair[0].x - pair[1].x, pair[0].y - pair[1].y);
      zoomTo(start.view.zoom * distance(points) / distance(start.points), start.view);
    }
  }

  function pointerUp(event) {
    pointers.current.delete(event.pointerId);
    startGesture();
  }

  function keyDown(event) {
    const step = {ArrowLeft: [8, 0], ArrowRight: [-8, 0], ArrowUp: [0, 8], ArrowDown: [0, -8]}[event.key];
    if (step) {
      event.preventDefault();
      setView(clamp({...view, x: view.x + step[0], y: view.y + step[1]}));
    } else if (event.key === '+' || event.key === '=') {
      event.preventDefault();
      zoomTo(view.zoom * 1.1);
    } else if (event.key === '-') {
      event.preventDefault();
      zoomTo(view.zoom / 1.1);
    }
  }

  function apply() {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = OUTPUT;
    const context = canvas.getContext('2d');
    const k = OUTPUT / size;
    context.fillStyle = '#fff';
    context.fillRect(0, 0, OUTPUT, OUTPUT);
    context.imageSmoothingQuality = 'high';
    context.drawImage(image, (size / 2 - width / 2 + view.x) * k, (size / 2 - height / 2 + view.y) * k, width * k, height * k);
    onApply(canvas.toDataURL('image/jpeg', .9));
    close();
  }

  // 關閉時直接通知外層，不只靠 dialog 的 close 事件（有些瀏覽器不會觸發，下次選照片就打不開）
  function close() {
    dialog.current?.close();
    onCancel();
  }

  return <dialog ref={dialog} className="card crop-dialog" aria-label={t('裁切頭像')} onClose={onCancel}>
    <h2>{t('裁切頭像')}</h2>
    {failed ? <p role="alert">{t('無法讀取這張圖片，請重新選擇。')}</p> : !image ? <p role="status">{t('載入圖片中…')}</p> : <>
      <div ref={stage} className="crop-stage" tabIndex={0} role="img" aria-label={t('拖曳圖片或使用方向鍵調整裁切位置。')}
        onPointerDown={pointerDown} onPointerMove={pointerMove} onPointerUp={pointerUp} onPointerCancel={pointerUp}
        onWheel={event => zoomTo(view.zoom * Math.exp(-event.deltaY * .0015))} onKeyDown={keyDown}>
        <img src={image.src} alt="" draggable="false"
          style={{width, height, left: size / 2 - width / 2 + view.x, top: size / 2 - height / 2 + view.y}}/>
        <span className="crop-mask" aria-hidden="true"/>
      </div>
      <label className="crop-zoom">{t('縮放')}
        <input type="range" min="1" max={MAX_ZOOM} step=".01" value={view.zoom}
          onChange={event => zoomTo(Number(event.target.value))}/>
      </label>
    </>}
    <div className="dialog-actions">
      <button type="button" className="secondary" onClick={close}>{t('取消')}</button>
      <button type="button" disabled={!image} onClick={apply}>{t('套用')}</button>
    </div>
  </dialog>;
}
