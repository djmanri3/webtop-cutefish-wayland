// SPDX-License-Identifier: BSD-3-Clause
(() => {
  let last = null, timer = 0;
  const mediaResize = new ResizeObserver(() => { if (last) invalidate(); });
  let watchedMedia = new Set();
  const maxRects = 4096;
  const isVisible = r => r.width > 0 && r.height > 0 && r.right > 0 && r.bottom > 0
                         && r.left < innerWidth && r.top < innerHeight;
  const rect = (r, pad = 0) => [Math.max(0, r.left-pad), Math.max(0, r.top-pad),
    Math.max(0, Math.min(innerWidth, r.right+pad)-Math.max(0, r.left-pad)),
    Math.max(0, Math.min(innerHeight, r.bottom+pad)-Math.max(0, r.top-pad))];
  function send(value) { try { chrome.runtime.sendMessage(value).catch(() => {}); } catch (_) {} }
  function invalidate() {
    last = null;
    send({op: 'clear'});
    clearTimeout(timer); timer = setTimeout(collect, 90);
  }
  function color(value) {
    const numbers = value.match(/[\d.]+/g);
    if (!numbers || numbers.length < 3) return null;
    const [r,g,b,a=1] = numbers.map(Number);
    return {neutral: Math.max(r,g,b)-Math.min(r,g,b) < 30, alpha:a};
  }
  function collect() {
    timer = 0;
    if (document.hidden || !document.body || visualViewport?.scale !== 1 || document.documentElement.scrollWidth > innerWidth+1) { last=null; send({op:'clear'}); return; }
    try {
      const backgrounds = [], protectedContent = [], visible = new Set(), mediaElements = new Set();
      const elements = document.querySelectorAll('body, body *');
      if (elements.length > 30000) throw Error('layout too complex');
      let count = 0;
      for (const element of elements) {
        const r = element.getBoundingClientRect();
        if (!isVisible(r)) continue;
        const style = getComputedStyle(element);
        if (style.visibility !== 'visible' || style.display === 'none' || Number(style.opacity) === 0) continue;
        visible.add(element);
        const media = element.matches('img,video,canvas,svg,iframe,object,embed,input,textarea,select,dialog,[role="dialog"]');
        if (media) mediaElements.add(element);
        const bg = color(style.backgroundColor);
        // Media, CSS images/gradients, controls and coloured panels are opaque.
        if (media || style.backgroundImage !== 'none' || (bg && bg.alpha > .02 && !bg.neutral)) {
          protectedContent.push(rect(r, media ? 3 : 1));
        } else if (bg && bg.alpha >= .9 && bg.neutral) {
          for (const box of element.getClientRects()) if (isVisible(box)) backgrounds.push(rect(box));
        }
        if (++count > 10000 || backgrounds.length + protectedContent.length > maxRects) throw Error('layout too complex');
      }
      // Preserve text and its antialiasing as original pixels. Backplates under
      // text are intentionally opaque; this avoids colour-key damage at 100%.
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      const range = document.createRange();
      let node;
      while ((node = walker.nextNode())) {
        if (!node.textContent.trim() || !visible.has(node.parentElement)) continue;
        range.selectNodeContents(node);
        for (const box of range.getClientRects()) if (isVisible(box)) protectedContent.push(rect(box, 1));
        if (protectedContent.length + backgrounds.length > maxRects) throw Error('layout too complex');
      }
      range.detach();
      for (const element of watchedMedia) if (!mediaElements.has(element)) mediaResize.unobserve(element);
      for (const element of mediaElements) if (!watchedMedia.has(element)) mediaResize.observe(element);
      watchedMedia = mediaElements;
      last = {title: document.title, width: visualViewport?.width || innerWidth, height: visualViewport?.height || innerHeight,
        outerWidth, outerHeight, backgrounds, protected: protectedContent};
      send({op:'regions', data:{...last,capturedAt:Date.now()}});
    } catch (_) { last=null; send({op:'clear'}); }
  }
  new MutationObserver(records => {
    const relevant = records.some(r => !r.target.parentElement?.closest('.ytp-progress-bar-container'));
    if (relevant) invalidate();
  }).observe(document.documentElement, {subtree:true,childList:true,characterData:true,
      attributes:true,attributeFilter:['class','style','hidden','src','width','height']});
  new ResizeObserver(invalidate).observe(document.documentElement);
  addEventListener('scroll', invalidate, true);
  addEventListener('resize', invalidate);
  addEventListener('yt-navigate-start', invalidate);
  addEventListener('yt-navigate-finish', invalidate);
  document.addEventListener('visibilitychange', invalidate);
  document.addEventListener('fullscreenchange', invalidate);
  chrome.runtime.onMessage.addListener(message => { if (message.op==='refresh') invalidate(); });
  setInterval(() => {
    if (document.hidden) return;
    // CSS animations can move media without a DOM mutation or resize.
    // Re-measure before refreshing the lease; never timestamp cached geometry.
    if (!timer) collect();
  }, 200);
  invalidate();
})();
