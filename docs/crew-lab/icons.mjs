const paths = {
  help: 'M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0ZM9 9a3 3 0 0 1 6 0c0 3-3 2-3 5m0 3h.1',
  folder: 'M3 17V5a1 1 0 0 1 1-1h6l2 3h7a1 1 0 0 1 1 1v2M3 18l2-7h17l-2 8a2 2 0 0 1-2 1H5q-2 0-2-2Z',
  save: 'M3 4q0-1 1-1h13l4 4v13q0 1-1 1H4q-1 0-1-1ZM7 21v-8h10v8M8 3v5h8V3',
  code: 'm7 7-5 5 5 5M17 7l5 5-5 5M14 4l-4 16',
  switch: 'M4 8h16l-4-4M20 16H4l4 4',
  chevron: 'm6 9 6 6 6-6',
  shield: 'm12 2 8 3v7q0 6-8 10-8-4-8-10V5Zm-4 10 3 3 5-6',
  edit: 'm4 15 12-12q1-1 2 0l3 3q1 1 0 2L9 20l-6 1 1-6Zm9-9 5 5M4 15l5 5',
  files: 'M6 3h9l5 5v10H6zM15 3v5h5M3 8v13h13M10 12h6M10 15h3',
  play: 'M6 4v16l13-8Z',
  stop: 'M5 5h14v14H5z',
  graph: 'M9 2h6v5H9zM2 17h6v5H2zm14 0h6v5h-6zM12 7v5m-7 5v-5h14v5',
  list: 'M8 5h13M8 12h13M8 19h13M3 5h.1M3 12h.1M3 19h.1',
  add: 'M12 4v16M4 12h16',
  pulse: 'M2 12h4l3-9 5 18 3-9h5',
  down: 'M12 2v13m-5-5 5 5 5-5M3 15v4q0 2 2 2h14q2 0 2-2v-4',
  in: 'M12 15V2m-5 5 5-5 5 5M3 15v4q0 2 2 2h14q2 0 2-2v-4',
  paper: 'M5 2h10l4 4v16H5zM14 2v5h5M9 11h6m-6 4h6m-6 4h3',
  return: 'M9 4l-6 6 6 6M3 10h12q6 0 6 6v3',
  check: 'm4 12 5 5L20 6',
  copy: 'M8 8h13v13H8zM3 16V3h13',
  open: 'M6 18 18 6M8 6h10v10',
  metrics: 'M4 3v17h17M8 15v-4m5 4V4m5 11V8',
  pad: 'M8 5h8q4 0 5 6l1 6q0 5-5 1l-2-2H9l-2 2q-5 4-5-1l1-6q1-6 5-6ZM6 11h5m-2.5-2.5v5m7.5-1h.4m1.6-3h.4',
  trash: 'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
  close: 'M5 5l14 14M5 19 19 5',
  error: 'M12 3 1.5 21h21zM12 9v5m0 3h.1',
  facts: 'M18 10A8 8 0 1 1 2 10a8 8 0 1 1 16 0Zm-2.5 5.5L22 22',
  next: 'M10 5h11M10 12h11M10 19h11M2 5l2 2 3-4m-5 9 2 2 3-4m-5 9 2 2 3-4',
  risk: 'M12 2 3 6v6q0 6 9 10 9-4 9-10V6ZM12 7v5m0 4h.1',
  editor: 'M20 14v7H3V4h8m-3 9 11-11 3 3-11 11-4 1Z',
  verification: 'M10 2h4v3h-4ZM9 4H5v17h14V4h-4M8 13l3 3 5-6',
  gate: 'M17 8A5 5 0 1 1 7 8a5 5 0 1 1 10 0ZM3 21q0-5 8-5m2 3 3 3 6-7',
  retry: 'M4 11a8 8 0 1 1 2 7M4 4v7h7',
  delivery: 'm3 5 3-3h12l3 3v16H3zM3 6h18m-13 4h8M12 13v6m-3-3 3 3 3-3',
  clock: 'M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0ZM12 6v6l4 2',
  indexer: 'M3 6q9-6 18 0-9 6-18 0Zm0 0v12q9 6 18 0V6M3 12q9 6 18 0',
  repair: 'm7 6-4 4 4 4M3 10h12q5 0 5 5t-5 5H9M14 2h7M14 6h7',
};
export function icon(name) {
  return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + paths[name] + '"/></svg>';
}
for (const el of document.querySelectorAll('i[data-i]')) el.innerHTML = icon(el.dataset.i);
for (const el of document.querySelectorAll('.dialogHead button[data-close]')) {
  el.innerHTML = icon('close');
  el.className = 'quiet';
  el.setAttribute('aria-label', '关闭');
}
for (const el of document.querySelectorAll('[data-close]')) el.onclick = () => el.closest('dialog').close();
