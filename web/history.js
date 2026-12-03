const chapters = [...document.querySelectorAll('.leaf')];
const contents = [...document.querySelectorAll('.eras a')];

function openChapter(focusPage) {
  const target = document.getElementById(location.hash.slice(1));
  const current = target?.closest('.leaf') || chapters[0];
  for (const page of chapters) page.hidden = page !== current;
  for (const link of contents) {
    if (link.hash === '#' + current.id) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  }
  if (focusPage) {
    current.focus({preventScroll:true});
    (target || current).scrollIntoView({block:'start', behavior:'instant'});
  }
}
openChapter(Boolean(location.hash));
window.addEventListener('hashchange', () => openChapter(true));
