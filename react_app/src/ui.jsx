import React from 'react';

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
