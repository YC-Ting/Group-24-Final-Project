import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';

const SIZE = 256;

export default function AvatarCrop({file, canvasRef, t}) {
  const [image, setImage] = useState(null);
  const [failed, setFailed] = useState(false);
  const [position, setPosition] = useState({x: 0, y: 0});
  const drag = useRef(null);
  useEffect(() => {
    const url = URL.createObjectURL(file);
    const source = new Image();
    source.onload = () => setImage(source);
    source.onerror = () => setFailed(true);
    source.src = url;
    return () => {
      source.onload = source.onerror = null;
      URL.revokeObjectURL(url);
    };
  }, [file]);

  const scale = image ? SIZE / Math.min(image.naturalWidth, image.naturalHeight) : 1;
  const width = image?.naturalWidth * scale;
  const height = image?.naturalHeight * scale;

  function move(x, y) {
    const limit = (value, size) => Math.max((SIZE - size) / 2, Math.min((size - SIZE) / 2, value));
    setPosition({x: limit(x, width), y: limit(y, height)});
  }

  useLayoutEffect(() => {
    if (!image) return;
    const context = canvasRef.current.getContext('2d');
    context.fillStyle = '#fff';
    context.fillRect(0, 0, SIZE, SIZE);
    context.drawImage(image, (SIZE - width) / 2 + position.x, (SIZE - height) / 2 + position.y, width, height);
  }, [canvasRef, image, width, height, position]);

  if (failed) return <p role="alert">{t('無法讀取這張圖片，請重新選擇。')}</p>;
  if (!image) return <p role="status">{t('載入圖片中…')}</p>;
  return <div className="avatar-crop">
    <p>{t('拖曳圖片或使用方向鍵調整裁切位置。')}</p>
    <canvas ref={canvasRef} width={SIZE} height={SIZE} tabIndex={0} aria-label={t('頭像裁切預覽')}
      onPointerDown={event => {
        if (event.button !== 0 || drag.current) return;
        const ratio = SIZE / event.currentTarget.getBoundingClientRect().width;
        drag.current = {id: event.pointerId, x: event.clientX, y: event.clientY, position, ratio};
        event.currentTarget.setPointerCapture(event.pointerId);
      }}
      onPointerMove={event => {
        const start = drag.current;
        if (start?.id !== event.pointerId) return;
        move(start.position.x + (event.clientX - start.x) * start.ratio,
          start.position.y + (event.clientY - start.y) * start.ratio);
      }}
      onLostPointerCapture={() => {drag.current = null;}}
      onKeyDown={event => {
        const step = {ArrowLeft: [-8, 0], ArrowRight: [8, 0], ArrowUp: [0, -8], ArrowDown: [0, 8]}[event.key];
        if (!step) return;
        event.preventDefault();
        move(position.x + step[0], position.y + step[1]);
      }}/>
  </div>;
}
