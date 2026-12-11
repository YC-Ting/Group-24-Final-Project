import React, {useEffect, useRef, useState} from 'react';
import {request} from './api';
import {Icon} from './art';

// 電子發票左邊 QR Code 的開頭：字軌號碼 10 碼 + 民國日期 7 碼
const INVOICE_START = /^[A-Z]{2}\d{15}/;
const MAX_SIDE = 2000;

// Android Chrome 有內建的 BarcodeDetector，可以直接用相機即時掃描；
// iPhone Safari 沒有，就改成拍一張照片交給伺服器（Python + OpenCV）辨識。
async function liveScanSupported() {
  if (!('BarcodeDetector' in window) || !navigator.mediaDevices?.getUserMedia) return false;
  try {
    return (await window.BarcodeDetector.getSupportedFormats()).includes('qr_code');
  } catch {
    return false;
  }
}

// 手機照片動輒 5–10 MB，先縮到長邊 2000 px 的 JPEG 再上傳；發票 QR Code 仍看得清楚。
async function compressPhoto(file) {
  const bitmap = await createImageBitmap(file, {imageOrientation: 'from-image'});
  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close?.();
  const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', .9));
  const buffer = new Uint8Array(await blob.arrayBuffer());
  let binary = '';
  for (let i = 0; i < buffer.length; i += 0x8000) binary += String.fromCharCode(...buffer.subarray(i, i + 0x8000));
  return btoa(binary);
}

function LiveScanner({t, onCodes, onClose}) {
  const dialog = useRef(null);
  const video = useRef(null);
  const [error, setError] = useState('');
  useEffect(() => {
    dialog.current.showModal();
    let stream, timer, stopped = false;
    const codes = new Set();
    let foundAt = 0;
    const detector = new window.BarcodeDetector({formats: ['qr_code']});
    const finish = () => {
      stopped = true;
      clearTimeout(timer);
      stream?.getTracks().forEach(track => track.stop());
    };
    async function tick() {
      if (stopped) return;
      try {
        for (const code of await detector.detect(video.current)) codes.add(code.rawValue);
      } catch { /* 影像還沒準備好，下一輪再試 */ }
      const left = [...codes].some(code => INVOICE_START.test(code));
      if (left && !foundAt) foundAt = Date.now();
      // 找到左邊的 QR Code 後再多等一下，讓右邊（其餘品項）也有機會被掃到
      if (left && ([...codes].some(code => code.startsWith('**')) || Date.now() - foundAt > 900)) {
        finish();
        onCodes([...codes]);
        return;
      }
      timer = setTimeout(tick, 250);
    }
    navigator.mediaDevices.getUserMedia({video: {facingMode: 'environment', width: {ideal: 1920}}, audio: false})
      .then(media => {
        if (stopped) {media.getTracks().forEach(track => track.stop()); return;}
        stream = media;
        video.current.srcObject = media;
        return video.current.play().then(tick);
      })
      .catch(() => setError('無法開啟相機，請允許相機權限，或改用拍照。'));
    return finish;
  }, []);
  const close = () => {dialog.current?.close(); onClose();};
  return <dialog ref={dialog} className="card scanner-dialog" aria-label={t('掃描發票 QR')} onClose={onClose}>
    <div className="dialog-head">
      <h2>{t('掃描發票 QR')}</h2>
      <button type="button" className="ghost icon-button" aria-label={t('關閉')} onClick={close}><Icon name="close"/></button>
    </div>
    <div className="scanner-view"><video ref={video} playsInline muted/><span className="scanner-frame" aria-hidden="true"/></div>
    {error ? <p role="alert">{t(error)}</p> : <p role="status">{t('對準電子發票左邊的 QR Code，掃到後會自動帶入。')}</p>}
  </dialog>;
}

// 分帳表單上方的兩顆按鈕：即時掃描（支援的手機才顯示）與拍照辨識
export default function ReceiptScanner({token, t, aiEnabled, onDraft}) {
  const [live, setLive] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);
  const photo = useRef(null);
  useEffect(() => {liveScanSupported().then(setLive);}, []);

  async function submit(body) {
    setBusy(true);
    setMessage(null);
    try {
      const draft = await request('receipt-scan', token, body);
      onDraft(draft);
      setMessage({ok: true, text: draft.source === 'ai' ? 'AI 已讀取收據，請確認金額與日期後再儲存。' : '已帶入發票內容，請確認後儲存。'});
    } catch (error) {
      setMessage({ok: false, text: error.message});
    } finally {
      setBusy(false);
    }
  }

  async function selectPhoto(event) {
    const file = event.target.files[0];
    event.target.value = '';
    if (!file) return;
    try {
      await submit({image: await compressPhoto(file)});
    } catch {
      setMessage({ok: false, text: '無法讀取這張照片，請使用 JPG、PNG 或 WebP。'});
      setBusy(false);
    }
  }

  return <div className="receipt-scan">
    <div className="scan-actions">
      {live && <button type="button" className="secondary" disabled={busy} onClick={() => setScanning(true)}>{t('掃描發票 QR')}</button>}
      <button type="button" className="secondary" disabled={busy} onClick={() => photo.current.click()}>
        {t(aiEnabled ? '拍照讀取收據' : '拍照掃描發票')}</button>
      <input ref={photo} type="file" accept="image/*" capture="environment" hidden onChange={selectPhoto}/>
    </div>
    {busy && <p role="status">{t('辨識中…')}</p>}
    {message && <p role={message.ok ? 'status' : 'alert'}>{t(message.text)}</p>}
    {scanning && <LiveScanner t={t} onClose={() => setScanning(false)} onCodes={codes => {
      setScanning(false);
      submit({codes});
    }}/>}
  </div>;
}
