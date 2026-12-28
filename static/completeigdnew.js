(function () {
  var $ = function (id) { return document.getElementById(id); };
  var p2 = function (n) { return String(n).padStart(2, '0'); };
  var AUTO_SCROLL = true;   // false = matikan auto scroll TV

  // ---------- Jam ----------
  function jam() {
    var d = new Date();
    $('jam').textContent = p2(d.getHours()) + ':' + p2(d.getMinutes()) + ':' + p2(d.getSeconds());
    $('tgl').textContent = d.toLocaleDateString('id-ID', { weekday: 'long' }) + ', ' + p2(d.getDate()) + '-' + p2(d.getMonth() + 1) + '-' + d.getFullYear();
  }
  jam();
  setInterval(jam, 1000);

  // ---------- Filter warna + nomor urut (per panel) ----------
  document.querySelectorAll('.panel[data-panel]').forEach(function (panel) {
    var filter = '';
    var kosong = panel.querySelector('.kosong-row');
    var stats  = panel.querySelectorAll('.stat[data-f]');
    var rows   = panel.querySelectorAll('tbody tr.row');

    function terapkan() {
      var n = 0;
      rows.forEach(function (tr) {
        var tampil = (filter === '' || tr.dataset.warna === filter);
        tr.hidden = !tampil;
        if (tampil) {
          n++;
          var no = tr.querySelector('.c-no');
          if (no) { no.textContent = n; }
        }
      });
      if (kosong) { kosong.hidden = n !== 0; }
    }

    stats.forEach(function (s) {
      s.addEventListener('click', function () {
        // klik kartu yang sedang aktif (selain "semua") = kembali ke semua
        filter = (s.classList.contains('on') && s.dataset.f !== '') ? '' : s.dataset.f;
        stats.forEach(function (x) { x.classList.toggle('on', x.dataset.f === filter); });
        terapkan();
      });
    });

    terapkan();
  });

  // ---------- Lama di IGD bertambah tiap menit tanpa reload ----------
  var t0 = Date.now();
  function lama() {
    var tambah = Math.floor((Date.now() - t0) / 60000);
    document.querySelectorAll('td.lama[data-menit]').forEach(function (td) {
      var m = parseInt(td.dataset.menit, 10) + tambah;
      var teks = Math.floor(m / 60) + ' j ' + (m % 60) + ' m';
      td.innerHTML = (td.dataset.late === '1' && m > 360) ? '<span class="late">' + teks + '</span>' : teks;
    });
  }
  setInterval(lama, 60000);

  // ---------- Geser lebar panel ----------
  var split = $('split');
  split.onpointerdown = function (e) {
    split.setPointerCapture(e.pointerId);
    split.onpointermove = function (ev) {
      var r = $('main').getBoundingClientRect();
      $('main').style.setProperty('--left', Math.min(75, Math.max(35, (ev.clientX - r.left) / r.width * 100)) + '%');
    };
    split.onpointerup = split.onpointercancel = function () { split.onpointermove = null; };
  };

  // ---------- Auto scroll (layar TV) : turun pelan, jeda di bawah, kembali ke atas ----------
  if (AUTO_SCROLL) {
    var JEDA = 3000, MANUAL = 15000;
    ['bIgd', 'bHcu'].forEach(function (id) {
      var el = $(id), tunggu = Date.now() + JEDA, tahan = 0, diAkhir = false;
      ['wheel', 'touchstart', 'pointerdown', 'keydown'].forEach(function (ev) {
        el.addEventListener(ev, function () { tahan = Date.now() + MANUAL; }, { passive: true });
      });
      setInterval(function () {
        var n = Date.now();
        if (n < tunggu || n < tahan) { return; }
        var maks = el.scrollHeight - el.clientHeight;
        if (maks <= 0) { return; }
        if (el.scrollTop >= maks - 1) {
          if (!diAkhir) { diAkhir = true; tunggu = n + JEDA; return; }
          el.scrollTop = 0; diAkhir = false; tunggu = n + JEDA;
        } else {
          diAkhir = false;
          el.scrollTop += 1;
        }
      }, 50);
    });
  }
})();
