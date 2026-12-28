import os
from decimal import Decimal
from datetime import date, datetime

from flask import Flask, jsonify, render_template
from flask.json.provider import DefaultJSONProvider

from model import DashboardModel
from setup import get_engine


app = Flask(__name__)


class CustomJSONProvider(DefaultJSONProvider):
    def default(self, value):
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        if isinstance(value, Decimal):
            return str(value)
        return super().default(value)


app.json = CustomJSONProvider(app)


try:
    engine = get_engine(prompt=False)
except RuntimeError:
    engine = None

dashboard = DashboardModel(engine) if engine is not None else None


def require_dashboard():
    if dashboard is None:
        return jsonify(error="Database password is not configured. Set DB_PASSWORD."), 503
    return None


def mask_name(name, keep=2):
    words = str(name or "").split()
    masked = []
    for word in words:
        masked.append(word if len(word) <= keep else word[:keep] + "*" * (len(word) - keep))
    return " ".join(masked)


def room_roman(number):
    rooms = {
        1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI",
        7: "VII", 8: "VIII", 9: "IX", 10: "X", 11: "XI", 12: "XII",
        13: "XIII", 14: "XIV", 15: "XV", 16: "XVI", 17: "XVII", 18: "XVIII",
    }
    try:
        return rooms[int(number)]
    except (TypeError, ValueError, KeyError):
        return str(number or "")


def operation_status(status):
    colors = {1: "kuning", 2: "merah", 3: "hijau", 4: "biru", 5: "terakota", 6: "abu"}
    labels = {1: "Kamar Terima", 2: "Operasi Sedang Berlangsung", 3: "Ruangan Pemulihan",
              4: "Operasi Selesai", 5: "Reschedule", 6: "Operasi Batal"}
    try:
        status_int = int(status)
    except (TypeError, ValueError):
        status_int = None
    return colors.get(status_int, "putih"), labels.get(status_int, "Belum Mulai")


def tindak_lanjut_label(value):
    if value is None:
        return "Belum Ada Disposisi"

    text = str(value).strip()
    if not text or text.lower() in {"none", "null", "-", "n/a", "na"}:
        return "Belum Ada Disposisi"

    code = text.upper()
    labels = {
        "RJ": "Pulang",
        "RI": "Rawat Inap",
        "OK": "OK",
        "CL": "Cathlab",
        "DIE": "Meninggal",
        "PAPS": "PAPS",
    }
    return labels.get(code, text)


@app.get("/")
def index():
    return jsonify(routes=[
        "/igddashboardnew",
        "/patientriage",
        "/patientriage/<triase>",
        "/patientcoloring/<color>",
        "/listruangranap",
        "/listruangranapold",
        "/detailpasienranapruangan/<int:bed_group_id>",
        "/dashboardibs",
        "/dashboardibs/<kamar>",
        "/daftarpatient",
        "/detailPasien/<cid>",
    ])


def dashboard_data():
    total_bed = dashboard.totalBed()
    total_ranap = dashboard.totalRanap()
    fillpct = int(round((total_ranap / total_bed) * 100)) if total_bed > 0 else 0

    return {
        "total_kunjungan": dashboard.totalKunjunganIGD(),
        "total_pasien_pulang": dashboard.totalPasienPulang(),
        "total_ranap_bangsal": dashboard.totalRanapIgdHariIni(),
        "losexcededpct": dashboard.melewatiLimitPct(),
        "triase_anak": dashboard.totalTriageKumulatif("anak"),
        "triase_forensik": dashboard.totalTriageKumulatif("forensik"),
        "triase_surgikal": dashboard.totalTriageKumulatif("surgikal"),
        "triase_resusitasi": dashboard.totalTriageKumulatif("resusitasi"),
        "triase_kebidanan": dashboard.totalTriageKumulatif("obgin"),
        "triase_medikal": dashboard.totalTriageKumulatif("medikal"),
        "triage_merah": dashboard.totalTriageColor([1, 2], False),
        "triage_kuning": dashboard.totalTriageColor([3, 4], False),
        "triage_hijau": dashboard.totalTriageColor([5], False),
        "total_doa": len(dashboard.patientigd(None, "hitam")),
        "bed_igd": dashboard.okupansiBed(),
        "total_bed": total_bed,
        "total_ranap": total_ranap,
        "total_sisa": total_bed - total_ranap,
        "pct_terisi": fillpct,
        "pct_sisa": 100 - fillpct if total_bed > 0 else 0,
        "total_ipd_in": dashboard.totalMasukIpdHariIni(),
        "total_ipd_out": dashboard.totalKeluarIpdHariIni(),
        "jumlah_operasi": dashboard.jumlahDalamIBS(0),
        "pasien_tiba_bedah": dashboard.jumlahDalamIBS(1),
        "pasien_lagi_bedah": dashboard.jumlahDalamIBS(2),
        "pasien_pemulihan": dashboard.jumlahDalamIBS(3),
        "pasien_telah_ranap": dashboard.jumlahDalamIBS(4),
    }


@app.get("/igddashboardnew")
def igddashboardnew():
    unavailable = require_dashboard()
    if unavailable:
        return unavailable

    data = dashboard_data()
    data["ranap_masuk_pct"] = 99
    data["ranap_keluar_pct"] = 99
    return render_template("igddashboardnew.html", **data)


@app.get("/api/igddashboardnew")
def igddashboardnew_api():
    unavailable = require_dashboard()
    if unavailable:
        return unavailable

    data = dashboard_data()
    return jsonify(data)


@app.get("/patientriage")
@app.get("/patientriage/<triase>")
def patientriage(triase=None):
    unavailable = require_dashboard()
    if unavailable:
        return unavailable

    results = dashboard.patientigd(triase, None)
    warna = dashboard.totalTriageWarna()
    panel = {
        "total": len(results),
        "merah": warna["merah"],
        "kuning": warna["kuning"],
        "hijau": warna["hijau"],
    }

    def triage_color(row):
        skala = str(row.get("triase") or "")
        numbers = [int(value) for value in skala.split(",") if value.strip().isdigit()]
        if not numbers:
            return "-"
        scale = min(numbers)
        return "merah" if scale in (1, 2) else "kuning" if scale in (3, 4) else "hijau" if scale == 5 else "-"

    def mask_name(name):
        words = str(name or "").split()
        return " ".join(word[:1] + "*" * max(0, len(word) - 1) for word in words)

    patients = []
    for number, row in enumerate(results, 1):
        patients.append({
            "no": number,
            "mrn": row.get("mrn") or "",
            "nama": mask_name(row.get("nama")),
            "warna": triage_color(row),
            "diteruskan": row.get("diteruskan") or "",
            "dpjp": row.get("dpjp") or "",
            "tanggal_masuk": row.get("tanggal_masuk") or "",
            "lama": row.get("lama") or "",
            "rkp_keluar": row.get("rkp_keluar") or "",
            "tindak_lanjut": tindak_lanjut_label(row.get("tindak_lanjut")),
        })
    return render_template("patientigd.html", patients=patients, panel=panel)


@app.get("/patientcoloring/<color>")
def patientcoloring(color):
    unavailable = require_dashboard()
    if unavailable:
        return unavailable
    results = dashboard.patientigd(None, color)
    panel = {"total": len(results), "merah": 0, "kuning": 0, "hijau": 0}

    def mask_name(name):
        words = str(name or "").split()
        return " ".join(word[:1] + "*" * max(0, len(word) - 1) for word in words)

    patients = []
    for number, row in enumerate(results, 1):
        row_color = str(color).strip().lower()
        if row_color not in {"merah", "kuning", "hijau"}:
            row_color = str(row.get("warna") or "").strip().lower()
        patients.append({
            "no": number,
            "mrn": row.get("mrn") or "",
            "nama": mask_name(row.get("nama")),
            "warna": row_color,
            "diteruskan": row.get("diteruskan") or "",
            "dpjp": row.get("dpjp") or "",
            "tanggal_masuk": row.get("tanggal_masuk") or "",
            "lama": row.get("lama") or "",
            "rkp_keluar": row.get("rkp_keluar") or "",
            "tindak_lanjut": tindak_lanjut_label(row.get("tindak_lanjut")),
        })
    return render_template("patientigd.html", patients=patients, panel=panel)


@app.get("/listruangranap")
def listruangranap():
    unavailable = require_dashboard()
    if unavailable:
        return unavailable

    total_bed = dashboard.totalBed()
    total_ranap = dashboard.totalRanap()
    total_sisa = total_bed - total_ranap
    persen_isi = int(round(total_ranap / total_bed * 100)) if total_bed > 0 else 0

    id_jantung = {21, 22, 23, 61}
    id_intensive = {24, 49, 70}
    groups = {
        "Instalasi Pelayanan Jantung Terpadu": [],
        "Instalasi Rawat Intensive": [],
        "Instalasi Rawat Inap": [],
    }
    for result in dashboard.ruangan_summary():
        bed_group_id = int(result["bed_group_id"])
        if bed_group_id in id_jantung:
            instalasi = "Instalasi Pelayanan Jantung Terpadu"
        elif bed_group_id in id_intensive:
            instalasi = "Instalasi Rawat Intensive"
        else:
            instalasi = "Instalasi Rawat Inap"
        groups[instalasi].append(result)

    rooms = []
    for group_rows in groups.values():
        rooms.extend(group_rows)

    prepared_rooms = []
    for number, row in enumerate(rooms, 1):
        slot = int(row["slot"])
        terisi = int(row["terisi"])
        sisa = int(row["sisa"])
        persen = max(0, min(100, int(terisi / slot * 100) if slot > 0 else 0))
        if sisa <= 0:
            warna = "#e04848"
        elif slot > 0 and sisa / slot <= 0.25:
            warna = "#d98c0b"
        else:
            warna = "#17805a"
        bed_group_id = int(row["bed_group_id"])
        instalasi = (
            "Instalasi Pelayanan Jantung Terpadu" if bed_group_id in id_jantung
            else "Instalasi Rawat Intensive" if bed_group_id in id_intensive
            else "Instalasi Rawat Inap"
        )
        prepared_rooms.append({
            "no": number,
            "ruangan": row["ruangan"],
            "instalasi": instalasi,
            "slot": slot,
            "terisi": terisi,
            "sisa": sisa,
            "persen": persen,
            "warna": warna,
            "bed_group_id": bed_group_id,
        })

    split = max(1, (len(prepared_rooms) + 1) // 2)
    return render_template(
        "ruanganlistranapnew.html",
        rooms=prepared_rooms,
        room_columns=[prepared_rooms[:split], prepared_rooms[split:]],
        total_bed=total_bed,
        total_ranap=total_ranap,
        total_sisa=total_sisa,
        persen_isi=persen_isi,
        persen_sisa=100 - persen_isi if total_bed > 0 else 0,
    )


@app.get("/listruangranapold")
def listruangranapold():
    unavailable = require_dashboard()
    if unavailable:
        return unavailable
    return jsonify(results=dashboard.ruangan_summary())


@app.get("/detailpasienranapruangan/<int:bed_group_id>")
def detailpasienranapruangan(bed_group_id):
    unavailable = require_dashboard()
    if unavailable:
        return unavailable

    results = dashboard.listruangpatient(bed_group_id)
    ruangan = dashboard.ruangTitle(bed_group_id)

    def mask_name(name):
        words = str(name or "").split()
        return " ".join(word[:1] + "*" * max(0, len(word) - 1) for word in words)

    patients = []
    for number, row in enumerate(results, 1):
        tanggal = str(row.get("tanggal") or "")
        if len(tanggal) >= 10:
            tanggal = tanggal[:10]
        try:
            from datetime import datetime
            tanggal_obj = datetime.fromisoformat(tanggal)
            tanggal = tanggal_obj.strftime("%d-%m-%Y")
        except (TypeError, ValueError):
            pass
        patients.append({
            "no": number,
            "patient_masked": mask_name(row.get("patient")),
            "patient_id": row.get("patient_id") or "",
            "ruangan": row.get("ruangan") or "",
            "bed": row.get("bed") or "",
            "dpjp": row.get("dpjp") or "",
            "lama": row.get("lama") or 0,
            "tanggal": tanggal,
        })

    split = max(1, (len(patients) + 1) // 2)
    ruangan_name = ruangan.get("name") or ruangan.get("name", "") if isinstance(ruangan, dict) else str(ruangan)
    return render_template(
        "patientranapnew.html",
        patients=patients,
        patient_columns=[patients[:split], patients[split:]],
        ruangan_name=ruangan_name,
    )


@app.get("/dashboardibs")
@app.get("/dashboardibs/<kamar>")
def dashboardibs(kamar=None):
    unavailable = require_dashboard()
    if unavailable:
        return unavailable
    results = dashboard.tampilanJadwalOKHariIni(kamar)
    operations = []
    renok_numbers = {}
    for row in results:
        renok_id = row.get("renok_id")
        if renok_id not in renok_numbers:
            renok_numbers[renok_id] = len(renok_numbers) + 1
        warna, default_label = operation_status(row.get("status_ok"))
        operations.append({
            "no": renok_numbers[renok_id],
            "renok_id": renok_id,
            "warna": warna,
            "kamar_romawi": room_roman(row.get("renok_kamar_id")),
            "mrn": row.get("mrn"),
            "nama": mask_name(row.get("nama")),
            "dpjp": row.get("dpjp"),
            "dpja": row.get("dpja"),
            "status_label": row.get("status_ok_label") or default_label,
            "jam_mulai": row.get("jadwal_jam_mulai") or "",
            "jam_selesai": row.get("jadwal_jam_selesai") or "",
            "tanggal": "",
        })
    return render_template(
        "jadwalokhariini.html",
        operations=operations,
        operation_count=len(renok_numbers),
    )


@app.get("/daftarpatient")
def daftarpatient():
    unavailable = require_dashboard()
    if unavailable:
        return unavailable

    igdpatients = dashboard.igdpatients()
    hcupatients = dashboard.hcupatients()

    def prepare_igd(row):
        warna = str(row.get("warna") or "").strip().lower()
        kelas = {"merah": "Merah", "kuning": "Kuning", "hijau": "Hijau"}.get(warna, "Netral")
        menit = int(row.get("menit") or 0)
        jam = menit // 60
        sisa = menit % 60
        return {
            "patient_id": row.get("patient_id") or "",
            "patient_name": row.get("patient_name") or "",
            "kelas": kelas,
            "triage": row.get("triage") or "",
            "dpjp": row.get("dpjp") or "",
            "registrasi": row.get("date") or "",
            "keluar": ("Keluar " + str(row["jam_rkp_keluar"])) if row.get("jam_rkp_keluar") else "-",
            "menit": menit,
            "telat": menit > 360,
            "lama": f"{jam} j {sisa} m",
            "disposisi": row.get("disposisi") or row.get("tindak_lanjut") or "",
        }

    def prepare_hcu(row):
        warna = str(row.get("warna") or "").strip().lower()
        kelas = {"merah": "Merah", "kuning": "Kuning", "hijau": "Hijau"}.get(warna, "Netral")
        return {
            "patient_id": row.get("patient_id") or "",
            "patient_name": row.get("patient_name") or "",
            "kelas": kelas,
            "triage": row.get("triage") or "",
            "dpjp_ranap": row.get("dpjp_ranap") or row.get("dpjp") or "",
            "bed": row.get("bed") or "-",
            "masuk_ranap": row.get("tanggal_masuk_ranap") or "",
            "tanggal_masuk": "",
            "lama_ranap_hari": row.get("lama_ranap_hari") or 0,
        }

    igd_rows = [prepare_igd(row) for row in igdpatients]
    hcu_rows = [prepare_hcu(row) for row in hcupatients]
    return render_template(
        "completeigdnew.html",
        igdpatients=igd_rows,
        hcupatients=hcu_rows,
        panel={
            "igd": dashboard.panelpatients(igdpatients, []),
            "hcu": dashboard.panelpatients([], hcupatients),
        },
    )


@app.get("/detailPasien/<cid>")
def detail_pasien(cid):
    unavailable = require_dashboard()
    if unavailable:
        return unavailable
    return jsonify(dashboard.detailPasien(cid))


if __name__ == "__main__":
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")), debug=False)