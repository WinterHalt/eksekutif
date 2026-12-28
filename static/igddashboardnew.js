(function () {
  var hari  = ['Minggu','Senin','Selasa','Rabu','Kamis','Jumat','Sabtu'];
  var bulan = ['Januari','Februari','Maret','April','Mei','Juni','Juli','Agustus','September','Oktober','November','Desember'];

  function pad(n) { return n < 10 ? '0' + n : '' + n; }

  /* Jam & tanggal */
  function tick() {
    var d = new Date();
    document.getElementById('time').textContent =
      pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
    document.getElementById('date').textContent =
      hari[d.getDay()] + ', ' + d.getDate() + ' ' + bulan[d.getMonth()] + ' ' + d.getFullYear();
  }
  tick();
  setInterval(tick, 1000);

  /* Animasi masuk: kartu bergantian, lalu bar rawat inap tumbuh */
  var cards = document.querySelectorAll('.card:not(.face), .flip');
  for (var i = 0; i < cards.length; i++) {
    cards[i].style.setProperty('--i', i);
  }

  requestAnimationFrame(function () {
    document.body.classList.add('ready', 'go');
  });

  /* Flip: tiap panel .flip punya sisi depan & belakang; sisi yang tidak terlihat dinonaktifkan */
  var flips = document.querySelectorAll('.flip');
  for (var f = 0; f < flips.length; f++) {
    (function (flip) {
      var depan = flip.querySelector('.front'), belakang = flip.querySelector('.back');
      function sisi(b) {
        flip.classList.toggle('is-back', b);
        depan.inert = b;     depan.setAttribute('aria-hidden', b);
        belakang.inert = !b; belakang.setAttribute('aria-hidden', !b);
      }
      sisi(false);
      var btns = flip.querySelectorAll('button.flipbtn');
      for (var k = 0; k < btns.length; k++) {
        btns[k].addEventListener('click', function () { sisi(!flip.classList.contains('is-back')); });
      }
    })(flips[f]);
  }

  /* Setelah animasi masuk selesai, hilangkan delay agar hover terasa instan */
  setTimeout(function () {
    for (var j = 0; j < cards.length; j++) cards[j].classList.add('settled');
  }, 1200);

  /* Refresh data tiap 5 menit */
  setTimeout(function () { location.reload(); }, 5 * 60 * 1000);
})();
