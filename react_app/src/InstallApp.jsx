import React, {useEffect, useState} from 'react';

const standalone = window.matchMedia('(display-mode: standalone)');
const isAppleMobile = /iPhone|iPad|iPod/.test(navigator.userAgent)
  || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);

const installCopy = {
  'zh-TW': ['安裝 App', '在 Safari 開啟「分享」，選擇「加入主畫面」，再點一下「加入」。',
    '請在瀏覽器選單中選擇「安裝應用程式」或「加入主畫面」。'],
  en: ['Install app', 'In Safari, open Share, choose Add to Home Screen, then tap Add.',
    'Open your browser menu and choose Install app or Add to Home Screen.'],
  id: ['Instal aplikasi', 'Di Safari, buka Bagikan, pilih Tambahkan ke Layar Utama, lalu ketuk Tambah.',
    'Buka menu browser, lalu pilih Instal aplikasi atau Tambahkan ke Layar Utama.'],
  my: ['အက်ပ် ထည့်သွင်းရန်', 'Safari တွင် Share ကိုဖွင့်ပြီး Add to Home Screen ကို ရွေးပါ။ ထို့နောက် Add ကိုနှိပ်ပါ။',
    'ဘရောက်ဇာ မီနူးတွင် Install app သို့မဟုတ် Add to Home Screen ကို ရွေးပါ။'],
};

export function useAppInstall() {
  const [prompt, setPrompt] = useState(null);
  const [installed, setInstalled] = useState(() => standalone.matches || navigator.standalone === true);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    function capturePrompt(event) {
      event.preventDefault();
      setPrompt(event);
      setFailed(false);
    }

    function onInstalled() {
      setPrompt(null);
      setInstalled(true);
    }

    function updateDisplayMode() {
      setInstalled(standalone.matches || navigator.standalone === true);
    }

    window.addEventListener('beforeinstallprompt', capturePrompt);
    window.addEventListener('appinstalled', onInstalled);
    standalone.addEventListener('change', updateDisplayMode);
    return () => {
      window.removeEventListener('beforeinstallprompt', capturePrompt);
      window.removeEventListener('appinstalled', onInstalled);
      standalone.removeEventListener('change', updateDisplayMode);
    };
  }, []);

  async function install() {
    setPrompt(null);
    try {
      const {outcome} = await prompt.prompt();
      setInstalled(outcome === 'accepted');
      setFailed(outcome === 'dismissed');
    } catch {
      setFailed(true);
    }
  }

  return {installed, canPrompt: Boolean(prompt), failed, install};
}

export function InstallApp({installed, canPrompt, failed, install, language = 'zh-TW'}) {
  if (installed) return null;
  const [label, appleInstructions, browserInstructions] = installCopy[language] || installCopy.en;

  if (canPrompt) return <div className="app-install">
    <button type="button" className="secondary" onClick={install}>{label}</button>
  </div>;

  if (isAppleMobile) return <details className="app-install">
    <summary>{label}</summary>
    <p>{appleInstructions}</p>
  </details>;

  if (failed) return <p className="app-install" role="status">{browserInstructions}</p>;
  return null;
}
