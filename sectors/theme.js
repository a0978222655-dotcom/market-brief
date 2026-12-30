/* Shared by the report, research and industry pages. Apply before first paint. */
(() => {
  const root = document.documentElement
  const key = 'mb.display.theme'
  const read = () => {
    try { return localStorage.getItem(key) === 'dark' ? 'dark' : 'light' }
    catch { return root.dataset.theme || 'light' }
  }
  function apply(mode) {
    const changed = root.dataset.theme !== mode
    root.dataset.theme = mode
    const meta = document.querySelector('meta[name="theme-color"]')
    if (meta) meta.content = mode === 'dark' ? '#0d1625' : '#f4f7fb'
    document.querySelectorAll('[data-mode]').forEach(b => {
      b.setAttribute('aria-pressed',String(b.dataset.mode === mode))
    })
    if (changed) window.dispatchEvent(new Event('mb-theme'))
  }
  apply(read())
  document.addEventListener('DOMContentLoaded',() => {
    const box = document.getElementById('appearance')
    if (!box) return
    box.innerHTML =
      '<button type="button" data-mode="light" aria-label="淺色模式" title="淺色模式"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg><span>淺色</span></button>' +
      '<button type="button" data-mode="dark" aria-label="深色模式" title="深色模式"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.8 14A9 9 0 0 1 10 3.2 9 9 0 1 0 20.8 14Z"/></svg><span>深色</span></button>'
    apply(read())
    box.addEventListener('click',e => {
      const button=e.target.closest('button[data-mode]')
      if (!button) return
      const mode=button.dataset.mode
      try { localStorage.setItem(key, mode) } catch {}
      apply(mode)
    })
  })
  window.addEventListener('storage',e => { if (!e.key || e.key === key) apply(read()) })
  window.addEventListener('pageshow',e => { if (e.persisted) apply(read()) })
})()
