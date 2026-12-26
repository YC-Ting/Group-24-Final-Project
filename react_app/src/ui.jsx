import React, {useState} from 'react';

// 共用的小型介面元件。

export function Avatar({person}) {
  return <span className="avatar-badge" aria-hidden="true">
    {person?.avatar ? <img src={person.avatar} alt=""/> : Array.from(person?.name || '?')[0]}
  </span>;
}

export function Segmented({label, options, value, onChange, t}) {
  return <div className="segmented-field">
    <span>{label}</span>
    <div className="segmented" role="group" aria-label={label}>
      {options.map(option => <button type="button" key={option} aria-pressed={option === value}
        onClick={() => onChange(option)}>{t(option)}</button>)}
    </div>
  </div>;
}

// 收合區：不是每次都要看的內容（設定、說明、少用的動作）先收起來，只留一行標題。
// defaultOpen 只在第一次出現時生效，之後由使用者自己開關。
export function Fold({title, summary, defaultOpen = false, className = '', children}) {
  const [initial] = useState(defaultOpen);
  return <details className={('fold ' + className).trim()} open={initial || undefined}>
    <summary><span>{title}</span>{summary != null && <small>{summary}</small>}</summary>
    {children}
  </details>;
}
