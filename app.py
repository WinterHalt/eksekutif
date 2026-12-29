from flask import Flask, redirect
import webview

TARGET_URL = "https://rme-offices.rsdjamil.local/dashboard/igddashboardnew"

app = Flask(__name__)


@app.route("/")
def index():
  return redirect(TARGET_URL)


if __name__ == "__main__":
  webview.create_window("IGD Dashboard", app, width=1280, height=720, maximized=True)
  webview.settings["IGNORE_SSL_ERRORS"] = True
  webview.start(private_mode=False)