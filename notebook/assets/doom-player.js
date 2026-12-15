(() => {
  if (window.frameElement?.hasAttribute('data-doom-frame')) return;

  const script = document.currentScript;
  const track = new URL('all-caps.m4a', script.src);
  let audio;
  let button;
  let frame;
  let saved;

  function player() {
    if (!audio) {
      audio = new Audio();
      audio.preload = 'none';
      audio.volume = 0.5;
      audio.src = track.href;
      for (const event of ['play', 'pause', 'ended', 'error']) {
        audio.addEventListener(event, update);
      }
    }
    return audio;
  }

  function update() {
    if (!button) return;
    const playing = audio && !audio.paused && !audio.ended;
    button.textContent = `${playing ? 'pause' : 'play'} · ALL CAPS`;
    button.setAttribute('aria-label', `${playing ? 'Pause' : 'Play'} ALL CAPS by Madvillain`);
    if (audio?.error) button.textContent = 'audio unavailable';
  }

  function play() {
    player().play().catch(update);
  }

  function controls(doc) {
    button = doc.createElement('button');
    button.type = 'button';
    button.className = 'doom-player';
    button.addEventListener('click', () => {
      if (player().paused) play();
      else audio.pause();
    });
    doc.querySelector('article').append(button);
    update();
  }

  function close() {
    audio?.pause();
    if (audio) audio.currentTime = 0;
    frame.remove();
    frame = null;
    button = null;
    document.title = saved.title;
    document.documentElement.style.zoom = saved.zoom;
    document.body.style.overflow = saved.overflow;
    for (const [element, inert] of saved.elements) element.inert = inert;
    window.scrollTo(0, saved.scroll);
    saved.link?.focus({preventScroll: true});
  }

  function open(url, link) {
    if (frame) return;
    saved = {
      title: document.title,
      zoom: document.documentElement.style.zoom,
      overflow: document.body.style.overflow,
      scroll: window.scrollY,
      elements: [...document.body.children].map(element => [element, element.inert]),
      link,
    };
    for (const [element] of saved.elements) element.inert = true;
    document.documentElement.style.zoom = '1';
    document.body.style.overflow = 'hidden';
    frame = document.createElement('iframe');
    frame.setAttribute('data-doom-frame', '');
    frame.title = 'MF DOOM notebook entry';
    frame.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;border:0;z-index:1000;background:#092819;';
    frame.addEventListener('load', () => {
      const doc = frame.contentDocument;
      if (!doc?.querySelector('body.doom article')) return;
      document.title = doc.title;
      controls(doc);
      doc.querySelector('nav a').addEventListener('click', event => {
        if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
          event.currentTarget.target = '_top';
          return;
        }
        event.preventDefault();
        history.back();
      });
      frame.focus();
    });
    frame.src = url;
    document.body.append(frame);
  }

  if (document.body.classList.contains('doom')) {
    controls(document);
    return;
  }

  document.addEventListener('click', event => {
    const link = event.target.closest('a[data-doom-entry]');
    if (!link || event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    play();
    open(link.href, link);
    history.pushState({doomEntry: true}, '', link.href);
  });

  window.addEventListener('popstate', event => {
    if (frame && !event.state?.doomEntry) close();
    else if (!frame && event.state?.doomEntry) open(location.href);
  });

  window.addEventListener('pagehide', () => audio?.pause());
})();
