const items = [...document.querySelectorAll('.item')];
const filters = [...document.querySelectorAll('.tools button')];
function filter(category) {
  filters.forEach(b => b.setAttribute('aria-pressed', b.dataset.category === category));
  items.forEach(item => { item.hidden = category !== '全部' && item.dataset.category !== category; });
  document.querySelector('.counter').textContent = items.filter(i => !i.hidden).length;
}
filters.forEach(b => b.addEventListener('click', () => filter(b.dataset.category)));
function visit() {
  const item = document.getElementById(location.hash.slice(1));
  if (item?.classList.contains('item')) {
    if (item.hidden) filter('全部');
    item.open = true;
    item.scrollIntoView({block:'start'});
  }
}
window.addEventListener('hashchange', visit);
visit();
const nodes = [...document.querySelectorAll('.graph g[role=button]')];
function select(node) {
  nodes.forEach(n => n.setAttribute('aria-pressed', n === node));
  document.getElementById('task-info').textContent = node.dataset.detail;
}
nodes.forEach(n => {
  n.addEventListener('click', () => select(n));
  n.addEventListener('keydown', e => { if (['Enter', ' '].includes(e.key)) {e.preventDefault();select(n);} });
});
