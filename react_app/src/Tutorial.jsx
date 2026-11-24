import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {Icon} from './art';

// 新手教學：新帳號建立完名片後出現一次，之後可以在個人檔案頁重看。
// 每一步會切到對應的頁面，彈窗停在分頁列上該功能的按鈕上方，用箭頭與光圈指出按鈕位置。
// [頁面, 圖示, 標題, 說明]；第一步沒有對應按鈕，置中顯示。
const STEPS = [
  [null, 'map', '歡迎來到 NTHU Friends', '跟好友一起探索清大：看位置、排課表、分帳、查交通，下面帶你快速認識每個功能。'],
  ['map', 'map', '地圖', '看好友現在在校園哪裡。左下「分享狀態」決定好友看不看得到你，右下可以換地圖樣式，點好友的頭像會顯示他的狀態。'],
  ['schedule', 'calendar', '行事曆', '「行程總覽」看一週安排，按「新增行程」或點行事曆上的行程就能新增、修改。「課表」可以搜尋加課，「揪團」幫大家找共同空檔。'],
  ['expense', 'wallet', '分帳', '建立活動後各自記帳，系統會算出最少的轉帳次數。轉完帳按「標記為完成」，全部完成就能「完成分帳」封存活動；沒有帳號的朋友也能加成員。'],
  ['transport', 'bus', '通勤資訊', '出門前看 YouBike 剩幾台、校園公車、南大區間車與市區公車的下一班。'],
  ['friends', 'friends', '好友', '輸入對方的好友 ID 送出邀請，成為好友後就能在地圖上看到彼此，也能查看對方分享的課表。'],
  ['profile', 'person', '個人檔案', '修改暱稱、系所、頭像與語言，並決定要不要讓好友看你的課表，也能在這邊再看一次教學。'],
];
const GAP = 14;     // 彈窗與按鈕之間的距離（含箭頭）
const MARGIN = 12;  // 彈窗離螢幕左右邊緣至少這麼遠

// required：第一次使用時強制看完，沒有「略過」，也不能按 Esc 關掉
export default function Tutorial({t, onClose, required = false}) {
  const dialog = useRef(null);
  const [step, setStep] = useState(0);
  const [place, setPlace] = useState(null);
  const [page, icon, title, body] = STEPS[step];
  const last = step === STEPS.length - 1;

  useEffect(() => {dialog.current.showModal();}, []);
  // 不只靠 dialog 的 close 事件（某些瀏覽器不會觸發），按鈕直接通知外層結束教學
  const finish = () => {
    dialog.current?.close();
    onClose();
  };

  // 切到這一步的頁面
  useEffect(() => {
    const target = page || 'map';
    if (location.hash.slice(1) !== target) location.hash = target;
  }, [page]);

  // 量出對應按鈕的位置，把彈窗放在它正上方
  useLayoutEffect(() => {
    const update = () => {
      const tab = page && document.querySelector(`.tabbar a[href="#${page}"]`);
      if (!tab || !dialog.current) {
        setPlace(null);
        return;
      }
      const box = tab.getBoundingClientRect();
      const width = dialog.current.offsetWidth;
      const height = dialog.current.offsetHeight;
      const center = box.left + box.width / 2;
      const left = Math.min(Math.max(MARGIN, center - width / 2), innerWidth - width - MARGIN);
      // 用上緣定位（按鈕上緣往上扣掉彈窗高度），不依賴瀏覽器對 bottom 與預設高度的處理
      const top = Math.max(MARGIN, box.top - GAP - height);
      setPlace({left, top, arrow: center - left,
        ring: {left: box.left - 3, top: box.top - 3, width: box.width + 6, height: box.height + 6}});
    };
    update();
    const frame = requestAnimationFrame(update);
    addEventListener('resize', update);
    return () => {
      cancelAnimationFrame(frame);
      removeEventListener('resize', update);
    };
  }, [page, step]);

  return <dialog ref={dialog} className={'card tutorial' + (place ? ' is-anchored' : '')} aria-labelledby="tutorial-title"
    onClose={onClose} onCancel={event => {if (required) event.preventDefault();}} style={place ? {left: place.left, top: place.top, '--arrow': place.arrow + 'px'} : undefined}>
    {place && <span className="tutorial-ring" aria-hidden="true" style={place.ring}/>}
    <span className="tutorial-icon"><Icon name={icon} size={36}/></span>
    <h2 id="tutorial-title">{t(title)}</h2>
    <p>{t(body)}</p>
    <div className="tutorial-dots" aria-hidden="true">
      {STEPS.map((_, index) => <span key={index} className={index === step ? 'is-current' : ''}/>)}
    </div>
    <p className="tutorial-count" aria-live="polite">{step + 1} / {STEPS.length}</p>
    <div className="dialog-actions">
      {!last && !required && <button type="button" className="ghost tutorial-skip" onClick={finish}>{t('略過')}</button>}
      {step > 0 && <button type="button" className="secondary" onClick={() => setStep(step - 1)}>{t('上一步')}</button>}
      <button type="button" autoFocus onClick={() => last ? finish() : setStep(step + 1)}>
        {t(last ? '開始使用' : '下一步')}</button>
    </div>
  </dialog>;
}
