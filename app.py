import webview

BASE = "https://rme-igdlabor.rsdjamil.local/dashboard"
MAIN_URL = BASE + "/igddashboardnew"
PASIEN_URL = BASE + "/daftarpatient"      # Daftar Pasien IGD + HCU
BED_URL = BASE + "/listruangranap"        # Ketersediaan Bed Rawat Inap


if __name__ == "__main__":
    screens = sorted(webview.screens, key=lambda s: s.x)  # left to right
    if len(screens) >= 2:
      pages = [("Ketersediaan Bed Rawat Inap", BED_URL),  ("Daftar Pasien IGD + HCU", PASIEN_URL)]
    else:
      pages = [("IGD Dashboard", MAIN_URL)]

    for screen, (title, url) in zip(screens, pages):
        webview.create_window(title, url, screen=screen, maximized=True)

    webview.settings["IGNORE_SSL_ERRORS"] = True  # testing only, remove after CA install
    webview.start(private_mode=False)