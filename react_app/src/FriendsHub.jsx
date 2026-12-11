import React from 'react';
import {useData} from './api';
import {CalendarGroups} from './Schedule';
import {Expenses} from './Community';

// 好友頁的三個頁籤：[網址代號, 標籤]。第一個是從底欄點「好友」時的預設頁籤（網址 #friends）。
export const FRIEND_TABS = [['list', '好友名單'], ['groups', '揪團'], ['expense', '分帳']];
export const friendTabHref = key => key === FRIEND_TABS[0][0] ? '#friends' : '#friends/' + key;

// 三類待回覆邀請的數量：好友邀請、揪團邀請、分帳活動邀請。
// 和各頁籤共用同一份快取，接受或婉拒後 revision 變動，數字會跟著重新讀取。
export function useInviteCounts(token, revision) {
  const friends = useData(token && 'friends', token, revision).data;
  const groups = useData(token && 'groups', token, revision).data;
  const activities = useData(token && 'activities', token, revision).data;
  const counts = {
    list: friends?.incoming?.length || 0,
    groups: groups?.[1]?.length || 0,
    expense: activities?.[1]?.length || 0,
  };
  return {...counts, total: counts.list + counts.groups + counts.expense};
}

export default function FriendsHub({tab, counts, list, token, revision, act, t, language}) {
  return <>
    <nav className="tabs friends-tabs" aria-label={t('好友')}>
      {FRIEND_TABS.map(([key, label]) => {
        const count = counts[key];
        return <a key={key} href={friendTabHref(key)} aria-current={tab === key ? 'page' : undefined}
          aria-label={count ? t(label) + ' · ' + t('{0} 則待回覆邀請').replace('{0}', count) : undefined}>
          <span className="friends-tab-label">{t(label)}</span>
          {count > 0 && <span className="count-badge" aria-hidden="true">{count > 99 ? '99+' : count}</span>}
        </a>;
      })}
    </nav>
    {tab === 'groups' ? <CalendarGroups {...{token, revision, act, t}}/> :
      tab === 'expense' ? <Expenses {...{token, revision, act, t, language}}/> : list}
  </>;
}
