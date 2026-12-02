import { createRoot } from 'react-dom/client';
import gsap from 'gsap';
import Lenis from 'lenis';
import 'lenis/dist/lenis.css';
import Magnet from './vendor/Magnet.jsx';

const motion = matchMedia('(prefers-reduced-motion: reduce)');
const root = createRoot(document.getElementById('magnet'));
const media = gsap.matchMedia();
function renderButton() {
  root.render(<Magnet disabled={motion.matches} padding={20} maxOffset={4} magnetStrength={8}>
    <a className="button" href="#catalog">浏览项目 <span aria-hidden="true">↓</span></a>
  </Magnet>);
}
renderButton();
motion.addEventListener('change', renderButton);

media.add('(prefers-reduced-motion: no-preference)', () => {
  const lenis = new Lenis({ lerp: 0.16, syncTouch: false });
  const tick = time => lenis.raf(time * 1000);
  gsap.ticker.add(tick);
  gsap.from('.surface', { y: 7, opacity: 0.55, duration: 0.75, ease: 'power2.out' });
  const controls = new AbortController();
  const events = { signal: controls.signal };
  document.addEventListener('catalog-filter', () => {
    gsap.fromTo('.project-row:not([hidden]) .name', { x: -5, opacity: 0.65 },
      { x: 0, opacity: 1, duration: 0.22, overwrite: true });
    lenis.resize();
  }, events);
  document.addEventListener('task-select', () => {
    gsap.fromTo('.dependency.selected', { strokeDasharray: '1 9' },
      { strokeDasharray: '10 0', duration: 0.35, overwrite: true });
  }, events);
  document.addEventListener('toggle', event => {
    if (event.target.matches('details.item[open]')) {
      gsap.fromTo(event.target.querySelector('.inner'), { opacity: 0.5, y: -3 },
        { opacity: 1, y: 0, duration: 0.19, overwrite: true });
    }
  }, { ...events, capture: true });
  // Keep native anchor navigation, focus and history. Smooth the catalog jump only.
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href="#catalog"]');
    if (!link || event.defaultPrevented || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const catalog = document.getElementById('catalog');
    catalog.setAttribute('tabindex', '-1');
    catalog.focus({ preventScroll: true });
    if (location.hash !== '#catalog') history.pushState(null, '', '#catalog');
    lenis.scrollTo(catalog, { duration: 0.65, offset: -14 });
  }, events);
  return () => {
    controls.abort();
    gsap.ticker.remove(tick);
    lenis.destroy();
  };
});
