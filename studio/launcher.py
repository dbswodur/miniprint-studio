#!/usr/bin/env python
"""Lanzador de desarrollo de MiniPrint Studio (doble clic, sin compilar).

Uso:  python3 launcher.py
Elige un puerto libre, arranca app.py y abre la interfaz en el navegador.
La version empaquetada (.app/.exe) usa directamente app.py como entrada.
"""

import os
import socket
import subprocess
import sys
import time
import tkinter as tk
import urllib.request
import webbrowser
from tkinter import messagebox

BASE = os.path.dirname(os.path.abspath(__file__))
IS_WIN = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000 if IS_WIN else 0

if IS_WIN and sys.executable.lower().endswith(("python.exe", "python3.exe")):
    _pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if os.path.isfile(_pyw) and not os.environ.get("MINIPRINT_LAUNCHER_PY"):
        try:
            env = dict(os.environ, MINIPRINT_LAUNCHER_PY="1")
            subprocess.Popen([_pyw, os.path.abspath(__file__)], cwd=BASE, env=env)
            sys.exit(0)
        except OSError:
            pass


def port_busy(port):
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=0.5)
        s.close()
        return True
    except OSError:
        return False


def free_port(preferred=8771):
    for p in (preferred, preferred + 1, preferred + 2):
        if not port_busy(p):
            return p
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Launcher:
    def __init__(self, root):
        self.root = root
        self.proc = None
        self.port = free_port()
        root.title("MiniPrint Studio — lanzador")
        root.geometry("420x230")
        tk.Label(root, text="MiniPrint Studio", font=("Helvetica", 14, "bold")).pack(pady=(14, 2))
        tk.Label(root, text="Servidor local de la impresora MX10").pack()
        row = tk.Frame(root)
        row.pack(pady=12)
        tk.Label(row, text="Puerto:").pack(side="left")
        self.port_var = tk.StringVar(value=str(self.port))
        tk.Entry(row, textvariable=self.port_var, width=8).pack(side="left", padx=6)
        self.btn_start = tk.Button(row, text="▶ Iniciar", command=self.start)
        self.btn_start.pack(side="left", padx=4)
        self.btn_open = tk.Button(row, text="Abrir interfaz", command=self.open_ui, state="disabled")
        self.btn_open.pack(side="left", padx=4)
        self.btn_stop = tk.Button(row, text="⏏ Detener", command=self.stop, state="disabled")
        self.btn_stop.pack(side="left", padx=4)
        self.status = tk.Label(root, text="Detenido", fg="#888")
        self.status.pack(pady=6)
        self.log = tk.Text(root, height=6, width=54)
        self.log.pack(padx=12, pady=4)

    def say(self, msg):
        self.log.insert("end", msg + "\n")
        self.log.see("end")

    def start(self):
        if self.proc and self.proc.poll() is None:
            return
        try:
            self.port = int(self.port_var.get())
        except ValueError:
            messagebox.showerror("MiniPrint Studio", "El puerto debe ser un número.")
            return
        if port_busy(self.port):
            self.say(f"Puerto {self.port} ocupado, buscando otro…")
            self.port = free_port(self.port)
            self.port_var.set(str(self.port))
        cmd = [sys.executable, os.path.join(BASE, "app.py"),
               "--port", str(self.port), "--ui", "none"]
        self.say("Arrancando: " + " ".join(cmd))
        self.proc = subprocess.Popen(
            cmd, cwd=BASE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW if IS_WIN else 0)
        for _ in range(40):
            try:
                urllib.request.urlopen(
                    f"http://127.0.0.1:{self.port}/api/ping", timeout=1)
                break
            except Exception:
                time.sleep(0.25)
        self.status.config(text=f"En marcha en http://127.0.0.1:{self.port}", fg="#16806f")
        self.btn_open.config(state="normal")
        self.btn_stop.config(state="normal")
        self.btn_start.config(state="disabled")
        self.say("Listo.")
        self.open_ui()

    def open_ui(self):
        webbrowser.open(f"http://127.0.0.1:{self.port}/")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()
        self.proc = None
        self.status.config(text="Detenido", fg="#888")
        self.btn_open.config(state="disabled")
        self.btn_stop.config(state="disabled")
        self.btn_start.config(state="normal")
        self.say("Detenido.")


if __name__ == "__main__":
    root = tk.Tk()
    Launcher(root)
    root.mainloop()
