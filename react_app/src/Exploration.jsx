import React from 'react';
import {useData} from './api';
import {Fold} from './ui';

// 校園探索：等級、經驗值、徽章與去過的建築。打卡在地圖分享位置時由伺服器自動記錄。
export default function Exploration({token, revision, t}) {
  const {data, error} = useData('exploration', token, revision);
  if (error) return <section className="card"><h2>{t('校園探索')}</h2><p role="alert">{t(error)}</p></section>;
  if (!data) return <section className="card"><h2>{t('校園探索')}</h2><p role="status">{t('載入中')}</p></section>;
  const span = Math.max(1, data.next_level - data.level_floor);
  const percent = Math.min(100, Math.round(100 * (data.xp - data.level_floor) / span));
  const earned = data.badges.filter(badge => badge.earned).length;
  const rules = <small className="exploration-rules">{t('在地圖開啟「分享狀態」後，走進有名稱的建築就會自動打卡：第一次 +{0} XP，之後每天 +{1} XP，每個徽章再 +{2} XP。')
    .replace('{0}', data.rules.new).replace('{1}', data.rules.revisit).replace('{2}', data.rules.badge)}</small>;
  return <section className="card exploration">
    <div className="exploration-head">
      <h2>{t('校園探索')}</h2>
      <span className="level-badge">{t('等級 {0}').replace('{0}', data.level)}</span>
    </div>
    <div className="xp-meter" role="progressbar" aria-label={t('經驗值')} aria-valuemin={data.level_floor}
      aria-valuemax={data.next_level} aria-valuenow={data.xp}>
      <span style={{width: percent + '%'}}/>
    </div>
    <p className="xp-text"><strong>{data.xp} XP</strong>
      <small>{t('再 {0} XP 升級').replace('{0}', data.next_level - data.xp)}</small></p>
    <p className="hint">{t('已探索 {0} / {1} 棟建築').replace('{0}', data.visited.length).replace('{1}', data.total_buildings)}
      {' · '}{t('{0} 個徽章').replace('{0}', earned)}</p>

    <ul className="badge-grid">{data.badges.map(badge => <li key={badge.id} className={badge.earned ? 'is-earned' : ''}>
      <span className="badge-medal" aria-hidden="true">{badge.earned ? '★' : '☆'}</span>
      <strong>{t(badge.name)}</strong>
      <small>{t(badge.description)}</small>
      {!badge.earned && <small className="badge-progress">{badge.progress} / {badge.goal}</small>}
    </li>)}</ul>

    {/* 還沒打過卡的人才需要先看到規則 */}
    {data.visited.length > 0 ? <Fold className="visited-list" title={t('去過的建築')} summary={data.visited.length}>
      <ul className="member-chips">{data.visited.map(name => <li key={name}>{t(name)}
        {data.visit_counts[name] > 1 && <small>×{data.visit_counts[name]}</small>}</li>)}</ul>
      {rules}
    </Fold> : rules}
  </section>;
}
