import React, {useEffect, useId, useState} from 'react';

function relevance(query, [zh, en]) {
  const names = [zh, en, en.match(/\(([^)]+)\)\s*$/)?.[1] || ''].map(name => name.toLowerCase());
  if (names.includes(query)) return 0;
  if (names.some(name => name.startsWith(query))) return 1;
  if (names.some(name => name.includes(query))) return 2;
  return Infinity;
}

export default function DepartmentPicker({value, original, onChange, t}) {
  const [departments, setDepartments] = useState({});
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const inputId = useId();
  const listId = useId();
  useEffect(() => {
    fetch('/departments.json').then(response => response.json()).then(setDepartments).catch(() => {});
  }, []);

  const valid = value === original || Object.hasOwn(departments, value);
  const query = valid ? '' : value.trim().toLowerCase();
  const options = Object.entries(departments)
    .map(entry => ({entry, rank: relevance(query, entry)}))
    .filter(option => Number.isFinite(option.rank))
    .sort((a, b) => a.rank - b.rank)
    .map(option => option.entry);

  function choose(name) {
    onChange(name);
    setOpen(false);
    setActive(-1);
  }

  return <div className="department-picker">
    <label htmlFor={inputId}>{t('系所')}</label>
    <input id={inputId} name="department" required value={value} autoComplete="off"
      role="combobox" aria-autocomplete="list" aria-expanded={open} aria-controls={listId}
      aria-activedescendant={open && options[active] ? listId + '-' + active : undefined}
      ref={input => input?.setCustomValidity(!value || valid ? '' : t('請從選單選擇系所。'))}
      onFocus={event => {event.currentTarget.select(); setOpen(true);}}
      onBlur={() => {setOpen(false); setActive(-1);}}
      onClick={() => setOpen(true)}
      onChange={event => {onChange(event.target.value); setActive(-1); setOpen(true);}}
      onKeyDown={event => {
        if (event.nativeEvent.isComposing) return;
        if (event.key === 'Escape' && open) {
          event.preventDefault();
          setOpen(false);
          setActive(-1);
        }
        if (event.key === 'Enter' && open && options[active]) {
          event.preventDefault();
          choose(options[active][0]);
        }
        if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && options.length) {
          event.preventDefault();
          const next = event.key === 'ArrowDown' ? Math.min(active + 1, options.length - 1)
            : active < 0 ? options.length - 1 : Math.max(active - 1, 0);
          setOpen(true);
          setActive(next);
          requestAnimationFrame(() => document.getElementById(listId + '-' + next)?.scrollIntoView({block: 'nearest'}));
        }
      }}/>
    <ul id={listId} role="listbox" aria-label={t('系所')} hidden={!open || !options.length}
      className="department-options">
      {open && options.map(([zh, en], index) => <li id={listId + '-' + index} key={zh}
        role="option" aria-selected={active === index} onMouseDown={event => event.preventDefault()}
        onClick={() => choose(zh)}>{zh} <small>{en}</small></li>)}
    </ul>
    {open && query && !options.length && value !== original && <small role="status">{t('找不到符合的系所。')}</small>}
  </div>;
}
