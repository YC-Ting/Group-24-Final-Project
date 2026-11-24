import React, {useState} from 'react';

const isApple = /iPhone|iPad|iPod/.test(navigator.userAgent)
  || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
const SKIP_KEY = 'nthu-friends-web';

// 安裝步驟：iPhone 用 Safari「加入主畫面」，Android 用 Chrome「安裝應用程式」
const STEPS = {
  ios: ['用 Safari 開啟這個網頁', '點下方工具列的「分享」按鈕', '往下滑，選擇「加入主畫面」', '點右上角「新增」，之後從主畫面打開'],
  android: ['用 Chrome 開啟這個網頁', '點右上角的「⋮」選單', '選擇「安裝應用程式」或「加入主畫面」', '確認安裝，之後從主畫面打開'],
};

function remembered() {
  try {return localStorage.getItem(SKIP_KEY) === '1';} catch {return false;}
}

// 登入前的歡迎頁：還沒裝成 App 時先教怎麼下載，可以選擇繼續用網頁版；之後才是登入按鈕。
export default function Welcome({t, install, signIn, ready}) {
  const [step, setStep] = useState(() => install.installed || remembered() ? 'login' : 'install');
  const [platform, setPlatform] = useState(isApple ? 'ios' : 'android');

  function continueOnWeb() {
    try {localStorage.setItem(SKIP_KEY, '1');} catch { /* 無痕模式存不了也沒關係 */ }
    setStep('login');
  }

  return <div className="welcome">
    <div className="welcome-hero">
      <span className="welcome-badge"><img src="/pwa/icon-192.png" alt=""/></span>
      <h1>Welcome，<span className="welcome-mark">NTHU Friends</span></h1>
      <p>{t(step === 'install' ? '先把 App 加到手機主畫面，使用起來更順手' : '一起探索清大，看看好友在校園的哪裡')}</p>
    </div>

    {step === 'install' ? <section className="welcome-body" aria-label={t('下載教學')}>
      <div className="welcome-switch" role="group" aria-label={t('選擇手機系統')}>
        <button type="button" aria-pressed={platform === 'ios'} onClick={() => setPlatform('ios')}>iPhone</button>
        <button type="button" aria-pressed={platform === 'android'} onClick={() => setPlatform('android')}>Android</button>
      </div>
      <ol className="welcome-steps">{STEPS[platform].map((text, index) => <li key={index}>
        <span>{index + 1}</span>{t(text)}
      </li>)}</ol>
      {platform === 'android' && install.canPrompt && <button type="button" className="welcome-primary" onClick={install.install}>
        {t('立即安裝 App')}</button>}
      <button type="button" className="welcome-link" onClick={continueOnWeb}>{t('繼續使用網頁版')} ›</button>
    </section> : <section className="welcome-body welcome-login">
      <button type="button" className="welcome-primary" disabled={!ready} onClick={signIn}>{t('使用 Google 登入')}</button>
      {!install.installed && <button type="button" className="welcome-link" onClick={() => setStep('install')}>{t('下載 App 教學')}</button>}
    </section>}

    <p className="welcome-foot">{t('登入後即可查看好友位置與校園 3D 地圖。')}</p>
  </div>;
}
