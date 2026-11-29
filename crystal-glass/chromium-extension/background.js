// SPDX-License-Identifier: BSD-3-Clause
const host = 'org.cutefish.crystal_glass';
const client = crypto.randomUUID();
const windows = new Map();
let nativePort;
function connect() {
  if (nativePort) return nativePort;
  nativePort = chrome.runtime.connectNative(host);
  nativePort.onMessage.addListener(reply => {
    chrome.action.setBadgeText({text: reply.ok ? '' : '!'});
    chrome.action.setBadgeBackgroundColor({color: '#b33a3a'});
  });
  nativePort.onDisconnect.addListener(() => {
    void chrome.runtime.lastError;
    nativePort = null;
    chrome.action.setBadgeText({text: '!'});
  });
  return nativePort;
}
function send(value) { try { connect().postMessage(value); } catch (_) { nativePort = null; } }
function key(id) { return client + '.' + id; }
function clear(id) {
  const previous = windows.get(id);
  if (previous) previous.serial++;
  send({op: 'clear', key: key(id)});
}
chrome.runtime.onMessage.addListener((message, sender) => {
  if (!sender.tab || sender.frameId !== 0 || !/^https:\/\/(www\.|m\.)?youtube\.com\//.test(sender.url || '')) return;
  const id = sender.tab.windowId;
  if (message.op === 'clear') {
    // A hidden YouTube tab may keep mutating while another tab is active.
    chrome.tabs.get(sender.tab.id).then(tab => { if (tab.active) clear(id); }).catch(() => {});
    return;
  }
  if (message.op !== 'regions' || !message.data) return;
  let state = windows.get(id);
  if (!state) { state = {serial: 0}; windows.set(id, state); }
  const serial = ++state.serial;
  Promise.all([chrome.tabs.get(sender.tab.id), chrome.tabs.getZoom(sender.tab.id), chrome.windows.get(id)]).then(([tab, zoom, window]) => {
    if (!tab.active || windows.get(id) !== state || state.serial !== serial) return;
    const data = message.data;
    // Keep the bridge limited to geometry/colours: no URL, cookies, images, video or DOM text.
    send({op: 'regions', key: key(id), title: data.title, zoom, focused: window.focused, capturedAt: data.capturedAt,
      width: data.width, height: data.height, outerWidth: data.outerWidth,
      outerHeight: data.outerHeight, backgrounds: data.backgrounds, protected: data.protected, text: data.text});
  }).catch(() => clear(id));
});
chrome.tabs.onActivated.addListener(({windowId, tabId}) => {
  clear(windowId);
  chrome.tabs.sendMessage(tabId, {op: 'refresh'}).catch(() => {});
});
chrome.tabs.onUpdated.addListener((id, info, tab) => {
  if (info.status === 'loading' && tab.active) clear(tab.windowId);
});
chrome.windows.onRemoved.addListener(id => { clear(id); windows.delete(id); });
