  var hari = ['Minggu', 'Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu'];
  function pad(n) { return String(n).padStart(2, '0'); }
  function tick() {
    var d = new Date();
    document.getElementById('time').textContent = pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
    document.getElementById('date').textContent = hari[d.getDay()] + ', ' + pad(d.getDate()) + '-' + pad(d.getMonth() + 1) + '-' + d.getFullYear();
  }
  tick();
  setInterval(tick, 1000);

  // Pencarian cepat di sisi klien
  (function () {
    var input = document.getElementById('q');
    var rows = document.querySelectorAll('#rows tr[data-id]');
    var empty = document.getElementById('empty');
    var count = document.getElementById('count');
    var total = count.getAttribute('data-total');

    input.addEventListener('input', function () {
      var term = input.value.trim().toLowerCase();
      var ids = {};
      var shown = 0;
      var nomor = 0;

      rows.forEach(function (tr) {
        // Cocokkan tanggal/jam, rekam medis, dan nama dokter (nama pasien dimasking, status tidak ikut)
        var hay = Array.prototype.map.call(tr.querySelectorAll('.tgl, .mrn, .dok'), function (td) {
          return td.textContent;
        }).join(' ').toLowerCase();
        var match = term === '' || hay.indexOf(term) !== -1;
        tr.hidden = !match;
        if (match) {
          var id = tr.getAttribute('data-id');
          if (!ids[id]) { ids[id] = ++nomor; }
          tr.querySelector('.no').textContent = ids[id];
          shown++;
        }
      });

      var n = Object.keys(ids).length;
      empty.hidden = shown > 0;
      count.innerHTML = term === ''
        ? 'Menampilkan <b>' + total + '</b> operasi'
        : 'Menampilkan <b>' + n + '</b> dari ' + total + ' operasi';
    });
  })();
  // Reload tepat jam 07:00 (pergantian hari operasional).
  // Delay 5 detik supaya DB sudah pasti berganti hari sebelum halaman dimuat ulang.
  // Refresh 5 menit (meta refresh) tetap jadi cadangan.
  (function () {
    var RESET_HOUR = 7;
    var now = new Date();
    var next = new Date(now.getFullYear(), now.getMonth(), now.getDate(), RESET_HOUR, 0, 5);
    if (next <= now) { next.setDate(next.getDate() + 1); }
    setTimeout(function () { location.reload(); }, next - now);
  })();

  // Auto-scroll: turun pelan-pelan, jeda di bawah, balik ke atas, jeda, ulangi.
  // Refresh halaman tiap 5 menit lewat <meta http-equiv="refresh" content="300">.
  (function () {
    var SPEED = 30;          // px per detik (kecilkan = lebih pelan)
    var PAUSE_TOP = 3000;    // jeda di atas (ms)
    var PAUSE_BOTTOM = 3000; // jeda di bawah (ms)
    var IDLE_RESUME = 10000; // lanjut otomatis setelah ada interaksi (ms)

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
          waitUntil = now + PAUSE_BOTTOM;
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
