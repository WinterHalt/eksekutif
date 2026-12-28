  var hari = ['Minggu', 'Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu'];
  function pad(n) { return String(n).padStart(2, '0'); }
  function tick() {
    var d = new Date();
    document.getElementById('time').textContent = pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
    document.getElementById('date').textContent = hari[d.getDay()] + ', ' + pad(d.getDate()) + '-' + pad(d.getMonth() + 1) + '-' + d.getFullYear();
  }
  tick();
  setInterval(tick, 1000);

  // Klik kartu panel = tampilkan baris dengan warna itu saja
  (function () {
    var kartu = document.querySelectorAll('.stat[data-filter]');
    var baris = document.querySelectorAll('tbody tr[data-warna]');
    var jumlah = document.getElementById('jumlah');
    function saring(f) {
      var n = 0;
      baris.forEach(function (tr) {
        var tampil = f === 'semua' || tr.dataset.warna === f;
        tr.hidden = !tampil;
        if (tampil) { n++; }
      });
      kartu.forEach(function (k) {
        var aktif = k.dataset.filter === f;
        k.classList.toggle('aktif', aktif);
        k.setAttribute('aria-pressed', aktif ? 'true' : 'false');
      });
      jumlah.textContent = n;
    }
    kartu.forEach(function (k) {
      k.addEventListener('click', function () {
        // klik kartu yang sedang aktif = kembali ke semua
        saring(k.classList.contains('aktif') ? 'semua' : k.dataset.filter);
      });
    });
  })();

  // Auto-scroll: turun pelan sampai data terakhir, jeda, lalu kembali ke atas
  (function () {
    var KECEPATAN   = 30;     // piksel per detik (naikkan = lebih cepat)
    var JEDA        = 3000;   // jeda di atas dan di bawah (ms)
    var JEDA_MANUAL = 15000;  // jeda setelah halaman disentuh / diklik (ms)

    var pos = 0, terakhir = null, arah = 'turun', sinkron = true;
    var jedaSampai = performance.now() + JEDA;

    function frame(now) {
      var dt = terakhir === null ? 0 : (now - terakhir) / 1000;
      terakhir = now;

      if (now >= jedaSampai) {
        if (arah === 'turun') {
          var maks = document.documentElement.scrollHeight - window.innerHeight;
          if (maks > 0) {
            if (sinkron) { pos = window.scrollY; sinkron = false; }
            pos = Math.min(pos + KECEPATAN * dt, maks);
            window.scrollTo(0, pos);
            if (pos >= maks) { arah = 'naik'; jedaSampai = now + JEDA; }
          }
        } else {
          window.scrollTo({ top: 0, behavior: 'smooth' });
          pos = 0; arah = 'turun'; sinkron = false;
          jedaSampai = now + JEDA + 1000;  // beri waktu animasi naik selesai
        }
      }
      requestAnimationFrame(frame);
    }

    // Kalau pengguna scroll / klik sendiri, berhenti sebentar lalu lanjut dari posisi itu
    ['wheel', 'touchstart', 'keydown', 'pointerdown'].forEach(function (e) {
      window.addEventListener(e, function () {
        jedaSampai = performance.now() + JEDA_MANUAL;
        arah = 'turun';
        sinkron = true;
      }, { passive: true });
    });

    requestAnimationFrame(frame);
  })();

  // Refresh data tiap 5 menit
  setTimeout(function () { location.reload(); }, 5 * 60 * 1000);
