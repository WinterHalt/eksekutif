  var hari = ['Minggu', 'Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu'];
  function pad(n) { return String(n).padStart(2, '0'); }
  function tick() {
    var d = new Date();
    document.getElementById('time').textContent = pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
    document.getElementById('date').textContent = hari[d.getDay()] + ', ' + pad(d.getDate()) + '-' + pad(d.getMonth() + 1) + '-' + d.getFullYear();
  }
  tick();
  setInterval(tick, 1000);

  // Auto-scroll: turun pelan, jeda di bawah, balik ke atas, ulangi.
  // Refresh tiap 5 menit lewat <meta http-equiv="refresh" content="300">.
  (function () {
    var SPEED = 30;          // px per detik (kecilkan = lebih pelan)
    var PAUSE_TOP = 3000;    // jeda di atas (ms)
    var PAUSE_BOTTOM = 3000; // jeda di bawah (ms)
    var IDLE_RESUME = 10000; // lanjut otomatis setelah ada interaksi (ms)

    // setelah refresh, mulai lagi dari atas
    if ('scrollRestoration' in history) history.scrollRestoration = 'manual';

    var pos = 0, last = null, waitUntil = performance.now() + PAUSE_TOP, userUntil = 0;

    function maxScroll() {
      return document.documentElement.scrollHeight - window.innerHeight;
    }
    function hold() { userUntil = performance.now() + IDLE_RESUME; pos = window.scrollY; }
    ['wheel', 'touchstart', 'keydown', 'mousedown'].forEach(function (ev) {
      window.addEventListener(ev, hold, { passive: true });
    });

    function step(now) {
      var dt = last === null ? 0 : (now - last) / 1000;
      last = now;
      var max = maxScroll();

      if (max > 0 && now >= waitUntil && now >= userUntil) {
        pos += SPEED * dt;
        if (pos >= max) {
          pos = max;
          window.scrollTo(0, pos);
          // tahan sampai sudah kembali ke atas, agar timer tidak terpasang dua kali
          waitUntil = now + PAUSE_BOTTOM + PAUSE_TOP + 1000;
          setTimeout(function () {
            pos = 0;
            window.scrollTo(0, 0);
            waitUntil = performance.now() + PAUSE_TOP;
          }, PAUSE_BOTTOM);
        } else {
          window.scrollTo(0, pos);
        }
      }
      requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  })();
