import logging

from sqlalchemy import text

from sqlalchemy.exc import SQLAlchemyError

RK = 'db_rme.ringkasan_keluar AS rk'

RK_IGD = f'LEFT JOIN {RK} ON rk.rkp_igd = idet.id AND rk.rkp_aktif = 1'

TRIASE = 'igd_triage AS igdt ON idet.triage = igdt.id'

NAMA_DPJP = "TRIM(CONCAT(IFNULL(staff.name, ''), ' ', IFNULL(staff.surname, '')))"

MRN = "LPAD(p.id, 8, '0')"

def daftar(nilai):
  # ?
  return list(nilai) if isinstance(nilai, (list, tuple)) else [nilai]

def angka(nilai, pemisah=', '):
  # ?
  return pemisah.join(str(int(n)) for n in nilai)

def isHitam(color):
  # ?
  return isinstance(color, str) and color.lower() == 'hitam'

class DashboardModel:
  # Hospital

  # Variable
  kapasitasIgd = {'Resusitasi': 4, 'Obgin': 6, 'Anak': 6, 'Medikal': 12, 'Surgikal': 12}
  
  kelompokTindakLanjut = {'Pasien Pulang': [1, 2], 'Rawat Inap': [3, 5]}
  
  selesaiIgd = 'COALESCE(rk.rkp_keluar, NOW())'
  
  waspadaMenit = 120
  
  batasMenit = 180
  
  kelompokWarna = {'merah': [1, 2], 'kuning': [3, 4], 'hijau': [5]}

  def __init__(self, engine):
    # ?
    self.engine = engine

  # Query Dasar

  def escape(self, nilai):
    nilai = str(nilai).replace('\\', '\\\\').replace("'", "''")
    return f"'{nilai}'"

  def queryBaru(self, select='*', dari='', join=(), where=(), **lain):
    return {'select': select, 'from': dari, 'join': list(join), 'where': list(where), 'group': '', 'having': '', 'order': '', 'limit': None, 'params': {}, **lain}

  def hariIni(self, kolom):
    return [f'{kolom} >= CURDATE()', f'{kolom} < CURDATE() + INTERVAL 1 DAY']

  # Query IGD hari ini. aktif True = hanya idet.is_active = 'yes'
  def igdHariIni(self, select, join=(), where=(), aktif=True, **lain):
    dasar = self.hariIni('idet.`date`') + (["idet.is_active = 'yes'"] if aktif else [])
    return self.queryBaru(select, 'igd_details AS idet', join, dasar + list(where), **lain)

  def jalankan(self, sql, params=None):
    with self.engine.connect() as conn:
      return [dict(r) for r in conn.execute(text(sql), params or {}).mappings()]

  def ambilHasil(self, query, tipe='result_array', gagal=None):
    sql = ' '.join([f"SELECT {query['select']} FROM {query['from']}", *query['join']])
    sql += ' WHERE ' + ' AND '.join(f'({w})' for w in query['where']) if query['where'] else ''
    for kunci, klausa in (('group', 'GROUP BY'), ('having', 'HAVING'), ('order', 'ORDER BY'), ('limit', 'LIMIT')):
      sql += f' {klausa} {query[kunci]}' if query[kunci] else ''
    try:
      rows = self.jalankan(sql, query['params'])
    except SQLAlchemyError:
      logging.exception('Query gagal')
      return gagal if gagal is not None else {} if tipe == 'row_array' else []
    return (rows[0] if rows else {}) if tipe == 'row_array' else rows

  def ambilTotal(self, query):
    return int(self.ambilHasil(query, 'row_array').get('total') or 0)

  # Potongan SQL

  def sqlRuangan(self, kolom='t.triage'):
    return f"TRIM(SUBSTRING_INDEX({kolom}, ',', 1))"

  def sqlSkalaPertama(self, kolom='igdt.skala_triase'):
    return f"CAST(NULLIF({self.sqlRuangan(kolom)}, '') AS UNSIGNED)"

  def kondisiRkCase(self, rk='rk'):
    return (f'{rk}.rkp_patients_id = idet.patient_id '
            f'AND {rk}.rkp_case_id = idet.case_reference_id AND {rk}.rkp_aktif = 1')

  def joinRk(self, tipe='LEFT'):
    return f'{tipe} JOIN {RK} ON {self.kondisiRkCase()}'

  def sqlBelumKeluar(self):
    return f'NOT EXISTS (SELECT 1 FROM {RK} WHERE {self.kondisiRkCase()})'

  def sqlMenit(self, akhir='NOW()', awal='idet.`date`'):
    return f'TIMESTAMPDIFF(MINUTE, {awal}, {akhir})'

  def teksLama(self, m):
    return f"CONCAT(FLOOR({m} / 60), ' Jam ', MOD({m}, 60), ' Menit')"

  def kolomMenit(self, akhir='NOW()'):
    m = self.sqlMenit(akhir)
    return [f'{m} AS menit', f'{self.teksLama(m)} AS lama']

  def extKodeTl(self, label):
    return angka(self.kelompokTindakLanjut[label], ',')

  def extSqlDisposisi(self):
    kasus = ''.join(f' WHEN rk.rkp_tl IN ({self.extKodeTl(l)}) THEN {self.escape(l)}'
                    for l in self.kelompokTindakLanjut)
    return f"CASE WHEN rk.rkp_keluar IS NULL THEN 'Belum Keluar'{kasus} ELSE 'Lainnya' END"

  def extSqlWarnaTriase(self, kolom='t.skala_triase'):
    skala = self.sqlSkalaPertama(kolom)
    kasus = ''.join(f' WHEN {skala} IN ({angka(d, ",")}) THEN {self.escape(w.capitalize())}'
                    for w, d in self.kelompokWarna.items())
    return f"CASE{kasus} ELSE 'Tidak Diketahui' END"

  def sqlCpptDpjpTerakhir(self):
    return """(SELECT MAX(c2.cppt_id) FROM db_rme.cppt AS c2
      WHERE c2.cppt_case_id = idet.case_reference_id AND c2.cppt_patients_id = idet.patient_id
        AND c2.cppt_ppa = 'DPJP' AND c2.cppt_aktif = 1 AND c2.cppt_igd IS NOT NULL)"""

  def joinCppt(self):
    return f'LEFT JOIN db_rme.cppt AS c ON c.cppt_id = {self.sqlCpptDpjpTerakhir()}'

  # Filter

  def bedGroup(self, query, value):
    ids = [v for v in daftar(value) if str(v).isdigit()]
    query['where'].append(f'bg.id IN ({angka(ids)})' if ids else '1 = 0')

  def diteruskan(self, query, value):
    nilai, kolom = daftar(value), self.sqlRuangan('igdt.triage')
    if nilai and all(str(v).isdigit() for v in nilai):
      kolom, nilai = self.sqlSkalaPertama('igdt.triage'), [int(v) for v in nilai]
    params = {f'nilai{i}': v for i, v in enumerate(nilai, len(query['params']))}
    query['params'].update(params)
    tanda = ', '.join(f':{k}' for k in params)
    query['where'].append(f'{kolom} IN ({tanda})' if nilai else '1 = 0')

  def triagecolor(self, query, value):
    skala = []
    for v in daftar(value):
      k = str(v).strip().lower()
      skala += self.kelompokWarna.get(k, [int(k)] if k.isdigit() else [])
    kondisi = ' OR '.join(
      f"FIND_IN_SET({self.escape(s)}, REPLACE(igdt.skala_triase, ' ', '')) > 0"
      for s in dict.fromkeys(skala))
    query['where'].append(f'({kondisi})' if skala else '1 = 0')

  def filterTriase(self, query, diteruskan, color):
    if diteruskan is not None:
      self.diteruskan(query, diteruskan)
    if isHitam(color):
      query['where'].append("igdt.doa = 2 OR igdt.triage = 'Forensik'")
    elif color is not None:
      self.triagecolor(query, color)
    return query

  # Bed

  def joinPasienAktif(self, tipe='INNER'):
    return [
      f"""{tipe} JOIN patient_bed_history pbh ON pbh.id = (SELECT MAX(h.id)
        FROM patient_bed_history h
        WHERE h.bed_id = bed.id AND h.is_delete = 'no' AND h.is_active = 'yes')""",
      f"""{tipe} JOIN ipd_details ipd ON ipd.case_reference_id = pbh.case_reference_id
        AND ipd.is_delete = 'no' AND ipd.discharged = 'no'""",
      f"{tipe} JOIN patients p ON p.id = ipd.patient_id AND p.is_active = 'yes'",
      'LEFT JOIN discharge_card dc ON dc.ipd_details_id = ipd.id',
    ]

  # Pasien ranap yang sedang menempati bed. detail True = ikut tipe bed + DPJP
  def bedPasien(self, select, bedGroupId=None, detail=False, **lain):
    join = [
      'INNER JOIN bed_group bg ON bg.id = bed.bed_group_id AND bg.is_active = 1',
      'INNER JOIN floor fl ON fl.id = bg.floor', *self.joinPasienAktif()]
    join += ['INNER JOIN bed_type bt ON bed.bed_type_id = bt.id',
             'LEFT JOIN staff ON staff.id = ipd.dpjp'] if detail else []
    query = self.queryBaru(select, 'bed', join,
                           ["bed.is_real = 'yes'", 'dc.leave_date IS NULL'], **lain)
    if bedGroupId is not None:
      self.bedGroup(query, bedGroupId)
    return query

  # Public : Angka Ringkasan

  def totalKunjunganIGD(self):
    where = self.hariIni('`date`') + ["is_active = 'yes'"]
    return self.ambilTotal(self.queryBaru('COUNT(*) AS total', 'igd_details', where=where))

  def totalTindakLanjut(self, label):
    return self.ambilTotal(self.igdHariIni(
      'COUNT(*) AS total', [self.joinRk('INNER')], [f'rk.rkp_tl IN ({self.extKodeTl(label)})']))

  def totalPasienPulang(self):
    return self.totalTindakLanjut('Pasien Pulang')

  def totalRanapIgdHariIni(self):
    return self.totalTindakLanjut('Rawat Inap')

  def melewatiLimitPct(self):
    menit = self.sqlMenit(self.selesaiIgd)
    row = self.ambilHasil(self.igdHariIni(
      f'COUNT(*) AS total, COALESCE(SUM({menit} >= {self.batasMenit}), 0) AS lewat',
      [self.joinRk()]), 'row_array')
    total, lewat = int(row.get('total') or 0), int(row.get('lewat') or 0)
    return int(lewat / total * 100 + 0.5) if total else 0

  def totalTriageKumulatif(self, nama, kumulatif=False):
    where = ([] if kumulatif else [self.sqlBelumKeluar()]) + [f"{self.sqlRuangan('it.triage')} = :nama"]
    return self.ambilTotal(self.igdHariIni(
      'COUNT(*) AS total', ['INNER JOIN igd_triage it ON it.id = idet.triage'], where,
      params={'nama': nama}))

  def totalTriageColor(self, skala=(), kumulatif=True):
    skala = daftar(skala)
    if not skala:
      return 0
    where = ([] if kumulatif else [self.sqlBelumKeluar()]) + [
      f"{self.sqlSkalaPertama('it.skala_triase')} IN ({angka(skala)})"]
    return self.ambilTotal(self.igdHariIni(
      'COUNT(*) AS total', ['LEFT JOIN igd_triage it ON it.id = idet.triage'], where))

  def totalTriageWarna(self, ispulang=False):
    skala = self.sqlSkalaPertama('it.skala_triase')
    select = ', '.join(f'SUM({skala} IN ({angka(d)})) AS {w}'
                       for w, d in self.kelompokWarna.items())
    row = self.ambilHasil(self.igdHariIni(
      select, ['LEFT JOIN igd_triage AS it ON it.id = idet.triage'],
      [] if ispulang else [self.sqlBelumKeluar()]), 'row_array')
    return {w: int(row.get(w) or 0) for w in self.kelompokWarna}

  def totalTriageWarnaOld(self):
    return self.totalTriageWarna(True)

  def totalTriageDoaHariIniOld(self, doa=2):
    where = self.hariIni('tanggal_registrasi') + [f'doa = {int(doa)}']
    return self.ambilTotal(self.queryBaru('COUNT(*) AS total', 'igd_triage', where=where))

  def totalMasukIpdHariIni(self):
    return self.ambilTotal(self.queryBaru(
      'COUNT(DISTINCT ipd.patient_id) AS total', 'ipd_details ipd',
      where=["ipd.is_delete = 'no'"] + self.hariIni('ipd.`date`')))

  def totalKeluarIpdHariIni(self):
    return self.ambilTotal(self.queryBaru(
      'COUNT(DISTINCT ipd.patient_id) AS total', 'ipd_details ipd',
      ['INNER JOIN patient_bed_history pbh ON pbh.case_reference_id = ipd.case_reference_id'],
      ["ipd.is_delete = 'no'", "ipd.discharged = 'yes'", "pbh.is_delete = 'no'"]
      + self.hariIni('pbh.`to_date`')))

  # Public : Bed

  def okupansiBed(self):
    ruangan = self.sqlRuangan('igdt.triage')
    slot = ' UNION ALL '.join(f'SELECT {self.escape(n)} AS ruangan, {int(k)} AS slot'
                              for n, k in self.kapasitasIgd.items())
    sql = f"""SELECT k.ruangan, k.slot, COALESCE(x.terisi, 0) AS terisi,
        k.slot - COALESCE(x.terisi, 0) AS sisa
      FROM ({slot}) AS k
      LEFT JOIN (SELECT {ruangan} AS ruangan, COUNT(DISTINCT idet.id) AS terisi
      FROM igd_details AS idet
      INNER JOIN igd_triage AS igdt ON igdt.id = idet.triage
      WHERE idet.is_active = 'yes'
        AND idet.`date` >= CURDATE()
        AND idet.`date` < CURDATE() + INTERVAL 1 DAY
        AND {self.sqlBelumKeluar()}
      GROUP BY {ruangan}) AS x ON x.ruangan = k.ruangan"""
    try:
      return self.jalankan(sql)
    except SQLAlchemyError:
      logging.exception('Query gagal')
      return []

  def totalBed(self):
    sql = """SELECT COUNT(DISTINCT bed.id) AS total
      FROM bed
      JOIN bed_type ON bed.bed_type_id = bed_type.id
      JOIN bed_group ON bed.bed_group_id = bed_group.id
      JOIN floor ON floor.id = bed_group.floor
      JOIN (
        SELECT t1.*
        FROM patient_bed_history AS t1
        JOIN bed AS b ON b.id = t1.bed_id
        WHERE t1.id IN (SELECT MAX(id) FROM patient_bed_history
                        WHERE is_delete = 'no' AND is_active = 'yes' GROUP BY bed_id)
          OR (t1.id IN (SELECT MAX(id) FROM patient_bed_history
                        WHERE is_delete = 'no' GROUP BY bed_id)
              AND b.is_active <> 'unused')
        GROUP BY t1.bed_id
      ) AS t2 ON bed.id = t2.bed_id
      JOIN ipd_details ON t2.case_reference_id = ipd_details.case_reference_id
                      AND ipd_details.is_delete = 'no'
      JOIN staff ON staff.id = ipd_details.dpjp
      JOIN patients ON patients.id = ipd_details.patient_id
      WHERE bed.is_active <> 'unused'"""
    rows = self.jalankan(sql)
    return int(rows[0]['total']) if rows else 0

  def totalRanap(self, bedGroupId=None):
    return self.ambilTotal(self.bedPasien('COUNT(DISTINCT bed.id) AS total', bedGroupId))

  def ruangan_summary(self):
    terisi = ('COUNT(DISTINCT CASE WHEN ipd.id IS NOT NULL AND p.id IS NOT NULL '
              'AND dc.leave_date IS NULL THEN bed.id END)')
    return self.ambilHasil(self.queryBaru(
      f"""fl.name AS instalasi, bg.id AS bed_group_id, bg.name AS ruangan,
      COUNT(DISTINCT bed.id) AS slot, {terisi} AS terisi,
      COUNT(DISTINCT bed.id) - {terisi} AS sisa""",
      'bed_group bg',
      ['INNER JOIN floor fl ON fl.id = bg.floor',
       "LEFT JOIN bed ON bed.bed_group_id = bg.id AND bed.is_real = 'yes'",
       *self.joinPasienAktif('LEFT')],
      ['bg.is_active = 1'], group='bg.id, bg.name, fl.id, fl.name',
      having='COUNT(DISTINCT bed.id) > 0', order='fl.id, bg.id'))

  # bed_group_id wajib diisi
  def listruangpatient(self, bed_group_id):
    query = self.bedPasien(
      f"""bed.id, fl.name AS instalasi, bg.name AS ruangan, bt.name AS tipe, bed.name AS bed,
      DATE(ipd.date) AS tanggal, ipd.patient_id, ipd.case_reference_id,
      p.patient_name AS patient, {NAMA_DPJP} AS dpjp,
      DATEDIFF(CURDATE(), DATE(ipd.date)) AS lama""",
      detail=True, order='ipd.date, bt.id, bed.id')
    self.bedGroup(query, bed_group_id)
    return self.ambilHasil(query)

  def patientranap(self, bedGroupId=None):
    return self.ambilHasil(self.bedPasien(
      f"""{MRN} AS mrn, p.patient_name AS nama, bed.name AS bed,
      bg.name AS ruangan, fl.name AS lantai""",
      bedGroupId, group='bed.id', order='bg.name, bed.name'))

  def ruangTitle(self, bed_group_id):
    return self.ambilHasil(self.queryBaru(
      'name', 'bed_group', where=['id = :id'], params={'id': bed_group_id}), 'row_array')

  # Public : Daftar Pasien IGD

  def daftarIgdDasar(self, tambahan=(), where=()):
    kolom = [
      'idet.id AS cid', f'{MRN} AS mrn', 'p.patient_name AS nama',
      'igdt.skala_triase AS triase', 'igdt.triage AS diteruskan', 'st.name AS dpjp',
      'idet.`date` AS tanggal_masuk', *tambahan]
    return self.igdHariIni(', '.join(kolom), [
      f'INNER JOIN {TRIASE}', 'LEFT JOIN staff AS st ON idet.dpjp = st.id',
      'INNER JOIN patients AS p ON idet.patient_id = p.id'], where, order='idet.`date` DESC')

  def patientigdoldversion(self, diteruskan=None, color=None):
    query = self.daftarIgdDasar()
    if diteruskan is not None:
      self.diteruskan(query, diteruskan)
    if color is not None:
      self.triagecolor(query, color)
    return self.ambilHasil(query)

  def patientigdnodoa(self, diteruskan=None, color=None):
    query = self.daftarIgdDasar(self.kolomMenit(), [self.sqlBelumKeluar()])
    if diteruskan is not None:
      self.diteruskan(query, diteruskan)
    if color is not None:
      self.triagecolor(query, color)
    return self.ambilHasil(query)

  def patientigdbackup(self, diteruskan=None, color=None):
    khusus = isHitam(color) or diteruskan == 'Forensik'
    belum = self.sqlBelumKeluar()
    query = self.daftarIgdDasar(
      ['igdt.tanggal_registrasi', *self.kolomMenit()],
      [f"igdt.triage = 'Forensik' OR igdt.doa = 2 OR {belum}" if khusus else belum])
    self.filterTriase(query, diteruskan, color)
    query['where'] += [] if khusus else ["igdt.triage != 'Forensik'", 'COALESCE(igdt.doa, 0) <> 2']
    return self.ambilHasil(query)

  def patientigd(self, diteruskan=None, color=None, sembunyiKeluar=True):
    kolom = [
      'idet.id AS cid', 'idet.case_reference_id AS case_id', f'{MRN} AS mrn',
      'p.patient_name AS nama', 'igdt.skala_triase AS triase',
      f"{self.extSqlWarnaTriase('igdt.skala_triase')} AS triase_warna",
      'igdt.triage AS diteruskan', 'st.name AS dpjp', 'idet.`date` AS tanggal_masuk',
      'igdt.tanggal_registrasi', 'rk.rkp_keluar AS rkp_keluar',
      'idet.discharged_datetime AS discharged_datetime',
      'c.cppt_instruksi AS tindak_lanjut', *self.kolomMenit()]
    sembunyi = sembunyiKeluar and not isHitam(color) and diteruskan != 'Forensik'
    query = self.igdHariIni(', '.join(kolom), [
      'INNER JOIN patients AS p ON p.id = idet.patient_id', f'LEFT JOIN {TRIASE}',
      'LEFT JOIN staff AS st ON st.id = idet.dpjp', self.joinRk(), self.joinCppt()],
      ['idet.discharged_datetime IS NULL'] if sembunyi else [], order='idet.`date` DESC')
    return self.ambilHasil(self.filterTriase(query, diteruskan, color))

  def patientdeath(self):
    pass

  def daftarpatientold(self):
    ranap = self.extKodeTl('Rawat Inap')
    kolom = [
      f'(rk.rkp_tl IN ({ranap})) AS ranap', 'p.id AS patient_id', 'p.patient_name',
      't.triage', 't.skala_triase AS triase', f'{self.extSqlWarnaTriase()} AS warna',
      's.name AS dpjp', 'idet.`date`',
      f"DATE_FORMAT({self.selesaiIgd}, '%d-%m-%Y %H:%i') AS tanggal_keluar",
      'rk.rkp_tl AS kode_tl', *self.kolomMenit(self.selesaiIgd),
      f'{self.extSqlDisposisi()} AS disposisi',
      "DATE_FORMAT(ipd.`date`, '%d-%m-%Y %H:%i') AS tanggal_masuk_ranap",
      'sr.name AS dpjp_ranap', 'bd.name AS bed', 'bg.name AS ruangan']
    ipd = """(SELECT ipd2.id FROM ipd_details AS ipd2
      WHERE ipd2.patient_id = idet.patient_id AND ipd2.`date` >= DATE(idet.`date`)
        AND ipd2.`date` < DATE(idet.`date`) + INTERVAL 1 DAY
      ORDER BY ipd2.id DESC LIMIT 1)"""
    return self.ambilHasil(self.igdHariIni(', '.join(kolom), [
      'INNER JOIN igd_triage AS t ON t.id = idet.triage',
      'INNER JOIN patients AS p ON p.id = idet.patient_id',
      'LEFT JOIN staff AS s ON s.id = idet.dpjp', RK_IGD,
      f'LEFT JOIN ipd_details AS ipd ON rk.rkp_tl IN ({ranap}) AND ipd.id = {ipd}',
      'LEFT JOIN staff AS sr ON sr.id = ipd.dpjp', 'LEFT JOIN bed AS bd ON bd.id = ipd.bed',
      'LEFT JOIN bed_group AS bg ON bg.id = ipd.bed_group_id'],
      aktif=False, order='idet.`date` DESC'))

  # Susun {alias: ekspresi} menjadi daftar kolom (urutan mengikuti dict)
  def kolomDaftar(self, isi):
    return ', '.join(f'{ekspresi} AS `{alias}`' for alias, ekspresi in isi.items())

  def igdpatients(self, sembunyiKeluar=True):
    menit = self.sqlMenit('COALESCE(idet.discharged_datetime, NOW())', 't.tanggal_registrasi')
    kolom = self.kolomDaftar({
      'ranap': '0', 'patient_id': MRN, 'patient_name': 'p.patient_name', 'triage': 't.triage',
      'triase': 't.skala_triase', 'warna': self.extSqlWarnaTriase(), 'dpjp': 's.name',
      'date': 'COALESCE(t.tanggal_registrasi, idet.`date`)', 'kode_tl': 'rk.rkp_tl',
      'menit': menit, 'lama': self.teksLama(menit), 'disposisi': self.extSqlDisposisi(),
      'cid': 'idet.id', 'case_reference_id': 'idet.case_reference_id',
      'jam_rkp_keluar': 'rk.rkp_keluar', 'tindak_lanjut': 'c.cppt_instruksi'})
    return self.ambilHasil(self.igdHariIni(kolom, [
      'INNER JOIN patients AS p ON p.id = idet.patient_id',
      'LEFT JOIN igd_triage AS t ON t.id = idet.triage',
      'LEFT JOIN staff AS s ON s.id = idet.dpjp', self.joinRk(), self.joinCppt()],
      ['idet.discharged_datetime IS NULL'] if sembunyiKeluar else [], order='idet.`date` DESC'))

  def hcupatients(self, bedGroupId=48):
    kolom = self.kolomDaftar({
      'ranap': '1', 'patient_id': MRN, 'patient_name': 'p.patient_name',
      'triage': "IFNULL(t.triage, 'Belum Tersedia')",
      'triase': "IFNULL(t.skala_triase, 'Belum Tersedia')",
      'warna': f"IF(t.id IS NULL, 'Belum Tersedia', {self.extSqlWarnaTriase()})",
      'dpjp': NAMA_DPJP,
      'tanggal_masuk_ranap': "DATE_FORMAT(ipd.`date`, '%d-%m-%Y %H:%i')",
      'dpjp_ranap': NAMA_DPJP, 'bed': 'bed.name',
      'lama_ranap_hari': 'TIMESTAMPDIFF(DAY, ipd.`date`, NOW())'})
    query = self.bedPasien(kolom, detail=True, order='ipd.`date` DESC')
    query['join'] += [
      """LEFT JOIN igd_details AS idet ON idet.id = (SELECT i2.id FROM igd_details AS i2
        WHERE i2.patient_id = ipd.patient_id AND i2.is_active = 'yes' AND i2.`date` <= ipd.`date`
        ORDER BY i2.id DESC LIMIT 1)""",
      'LEFT JOIN igd_triage AS t ON t.id = idet.triage']
    self.bedGroup(query, bedGroupId)
    return self.ambilHasil(query)

  # Public : Kamar Operasi

  def tampilanJadwalOKHariIni(self, kamar=None):
    select = """rok.renok_id, p.id AS mrn, p.patient_name AS nama,
      COALESCE(s_dpjp.name, '-') AS dpjp,
      COALESCE(s_join.name, '-') AS dpjp_join,
      COALESCE(sdpja.name, '-') AS dpja,
      rok.renok_kamar_id, rok.status_ok,
      CASE rok.status_ok
        WHEN 1 THEN 'Kamar Terima'
        WHEN 2 THEN 'Operasi Sedang Berlangsung'
        WHEN 3 THEN 'Ruangan Pemulihan'
        WHEN 4 THEN 'Operasi Selesai'
        WHEN 5 THEN 'Reschedule'
        WHEN 6 THEN 'Operasi Batal'
        ELSE 'Belum Mulai'
      END AS status_ok_label, jod.jadwal_jam_mulai, jod.jadwal_jam_selesai"""
    query = self.queryBaru(select, 'db_rme.rencana_ok AS rok')
    query['join'] += [
      'INNER JOIN db_simrs.patients AS p ON p.id = rok.renok_patient_id',
      'LEFT JOIN db_simrs.staff AS s_dpjp ON s_dpjp.id = rok.renok_dpjp',
      'LEFT JOIN db_simrs.staff AS s_join ON s_join.id = rok.renok_dpjp_join',
      'LEFT JOIN db_rme.jadwal_operasi_details AS jod ON jod.rencana_id = rok.renok_id',
      """LEFT JOIN db_rme.jadwal_operasi_details_pelaksana AS jodp
        ON jodp.id = jod.jadwal_detail_id""",
      'LEFT JOIN db_simrs.staff AS sdpja ON sdpja.id = jodp.staff_id',
    ]
    tanggal = 'DATE(NOW() - INTERVAL 7 HOUR)'
    query['where'] += [
      f'rok.renok_tanggal >= {tanggal}',
      f'rok.renok_tanggal < {tanggal} + INTERVAL 1 DAY',
      'rok.renok_status IN (5, 6, 7)',
    ]
    if kamar is not None:
      query['where'].append('rok.renok_kamar_id = :kamar')
      query['params']['kamar'] = kamar
    query['order'] = 'rok.renok_kamar_id ASC, jod.jadwal_jam_mulai ASC'
    return self.ambilHasil(query, 'result_array', [])

  def jumlahDalamIBS(self, jenis):
    return self.ambilTotal(self.queryBaru(
      'COUNT(DISTINCT renok_id) AS total', 'db_rme.rencana_ok',
      where=['status_ok = :jenis', 'renok_status = 7'] + self.hariIni('renok_tanggal'),
      params={'jenis': jenis}))

  # Public : Gabungan

  def panelpatients(self, igd=(), hcu=()):
    hasil = {warna: 0 for warna in self.kelompokWarna}
    hasil['lainnya'] = 0
    for row in [*igd, *hcu]:
      nilai = row.get('warna') or row.get('triase_warna') or ''
      warna = str(nilai).strip().lower()
      hasil[warna if warna in self.kelompokWarna else 'lainnya'] += 1
    hasil['total'] = sum(hasil.values())
    return hasil

  def daftarpatient(self, bedGroupId=48):
    igd = self.igdpatients()
    hcu = self.hcupatients(bedGroupId)
    absenIgd = ['tanggal_keluar', 'discharged_datetime', 'tanggal_masuk_ranap', 'dpjp_ranap', 'bed', 'ruangan']
    absenHcu = ['date', 'tanggal_keluar', 'kode_tl', 'menit', 'lama', 'ruangan', 'cid', 'case_reference_id', 'jam_rkp_keluar', 'discharged_datetime', 'tindak_lanjut']
    for row in igd:
      for kunci in absenIgd:
        row.setdefault(kunci, None)
    for row in hcu:
      for kunci in absenHcu:
        row.setdefault(kunci, None)
      row['disposisi'] = 'Rawat Inap'
    return igd + hcu

  def ujicobaTriaseWarnaBaru(self, bedGroupId=48):
    return self.panelpatients(self.igdpatients(), self.hcupatients(bedGroupId))

  # Public : Detail Pasien

  def detailKonsulPasien(self, cid):
    jawaban = {
      'konsul_permintaan_konsul': 'jenis_konsul',
      'konsul_jawab_ikhtisar_klinis': 'answer_ikh_klinis',
      'konsul_jawab_permintaan': 'jawab_konsul',
      'konsul_jawab_diagnosis': 'jawab_diagnosis'}
    kolom = [
      'idet.id AS igd_id', 'idet.case_reference_id', 'k.created_at AS jam_minta_konsul',
      'k.konsul_jawab_konsul_tanggal AS jam_jawab_konsul',
      *[f"IFNULL(k.{k}, 'Belum Jawab') AS {alias}" for k, alias in jawaban.items()]]
    return self.ambilHasil(self.queryBaru(
      ', '.join(kolom), 'igd_details AS idet',
      ['INNER JOIN db_rme.konsul AS k ON k.konsul_case_id = idet.case_reference_id'],
      ['idet.case_reference_id = :cid', 'k.konsul_aktif = 1'],
      order='k.created_at DESC', params={'cid': cid}))

  def detailPasien(self, cid):
    kolom = [
      'idet.id AS regisKey', 'idet.case_reference_id AS caseKey', f'{MRN} AS mrn',
      'p.patient_name AS nama', 'TIMESTAMPDIFF(YEAR, p.birth_date, CURDATE()) AS umur',
      'p.gender AS jenis_kelamin', 'igd_triage.cara_datang AS cara_datang',
      'idet.`date` AS waktu_masuk', 'rk.rkp_diagnosa AS diagnosis_awal', 's.name AS dpjp',
      'org.organisation_name AS jaminan',
      f"""CASE WHEN rk.rkp_tl = 6 THEN COALESCE(NULLIF(TRIM(rk.rkp_tl_lain), ''), 'Lainnya')
        ELSE {self.extSqlDisposisi()} END AS rencana_tl""",
      'rk.rkp_keluar AS waktu_keluar']
    row = self.ambilHasil(self.queryBaru(
      ', '.join(kolom), 'igd_details AS idet',
      ['INNER JOIN patients AS p ON p.id = idet.patient_id',
       'LEFT JOIN staff AS s ON s.id = idet.dpjp',
       'INNER JOIN igd_triage ON idet.triage = igd_triage.id',
       'LEFT JOIN organisation AS org ON org.id = idet.organisation_id', RK_IGD],
      ['idet.case_reference_id = :cid', "idet.is_active = 'yes'"],
      limit=1, params={'cid': cid}), 'row_array')
    if row:
      row['konsul'] = self.detailKonsulPasien(cid)
    return row