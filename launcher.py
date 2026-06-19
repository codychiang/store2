import sys
import os
import json
import re
import csv
import shutil
import socket
import subprocess
import threading
import webbrowser
import urllib.request
import time
from datetime import datetime
from urllib.parse import urlparse

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QTextEdit, QFrame, QSplitter, QTabWidget,
    QMessageBox, QDialog, QLineEdit
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor, QFont, QTextCursor, QPalette, QIcon

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

VENV_PYTHON = os.path.join(BASE_DIR, '.venv', 'Scripts', 'python.exe')


def resource_path(relative_path):
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative_path)


APP_ICON = resource_path(os.path.join('assets', 'launcher.ico'))

# ── Font sizes ────────────────────────────────────────────────────────────────
FS = {
    'title':      24,
    'subtitle':   12,
    'service':    15,
    'label':      12,
    'label_sm':   11,
    'button':     13,
    'log_header': 13,
    'log':         9,
    'dot':        15,
}

# ── Colors ────────────────────────────────────────────────────────────────────
C = {
    'text':       '#ffffff',
    'text_sub':   '#ffffff',
    'text_muted': '#ffffff',
    'text_dim':   '#4b5563',
    'log_header': '#ffffff',
    'log_text':   '#6b7280',
    'log_ts':     '#374151',
    'on':         '#10b981',
    'starting':   '#f59e0b',
    'off':        '#374151',
    'err':        '#ef4444',
    'warn':       '#f59e0b',
    'ok':         '#10b981',
}

# ── Env ───────────────────────────────────────────────────────────────────────

def load_env():
    env = {}
    path = os.path.join(BASE_DIR, '.env')
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    env[k.strip()] = v.strip()
    for k in env:
        for rk, rv in env.items():
            env[k] = env[k].replace(f'${{{rk}}}', rv)
    return env


ENV           = load_env()
BACKEND_PORT  = ENV.get('BACKEND_PORT',   '8010')
FRONTEND_PORT = ENV.get('FRONTEND_PORT',  '8000')
WEB_ADMIN_PORT= ENV.get('WEB_ADMIN_PORT', '9000')
DATABASE_URL  = ENV.get('DATABASE_URL',   '')
TUNNEL_STATE_FILE = os.path.join(BASE_DIR, '.tunnel_state.json')
TUNNEL_LOG_FILE = os.path.join(BASE_DIR, '.tunnel_cloudflared.log')
TUNNEL_URL_RE = re.compile(r'https://[^\s"\'<>]+?\.trycloudflare\.com[^\s"\'<>]*')

# ── Process handles ───────────────────────────────────────────────────────────
backend_proc   = None
frontend_proc  = None
web_admin_proc = None
cloud_tunnel_proc = None


def _load_tunnel_state():
    try:
        with open(TUNNEL_STATE_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except FileNotFoundError:
        pass
    except Exception:
        pass
    return {}


def _save_tunnel_state(state):
    try:
        with open(TUNNEL_STATE_FILE, 'w', encoding='utf-8') as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _clear_tunnel_state():
    try:
        if os.path.exists(TUNNEL_STATE_FILE):
            os.remove(TUNNEL_STATE_FILE)
    except Exception:
        pass


def _tasklist_rows(filters):
    cmd = ['tasklist', '/FO', 'CSV', '/NH']
    for f in filters:
        cmd.extend(['/FI', f])
    try:
        r = subprocess.run(
            cmd, capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        if r.returncode != 0:
            return []
        rows = []
        for row in csv.reader(r.stdout.splitlines()):
            if len(row) >= 2 and row[0] and row[1].isdigit():
                rows.append(row)
        return rows
    except Exception:
        return []


def _is_cloudflared_pid(pid):
    try:
        pid = int(pid)
    except Exception:
        return False
    rows = _tasklist_rows([f'PID eq {pid}'])
    if any(row[0].lower() == 'cloudflared.exe' for row in rows):
        return True
    try:
        r = subprocess.run(
            [
                'powershell.exe', '-NoProfile', '-Command',
                f"$p = Get-Process -Id {pid} -ErrorAction SilentlyContinue; "
                "if ($p -and $p.ProcessName -eq 'cloudflared') { 'yes' }"
            ],
            capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        return 'yes' in r.stdout.lower()
    except Exception:
        return False


def _list_cloudflared_pids():
    rows = _tasklist_rows(['IMAGENAME eq cloudflared.exe'])
    pids = []
    for row in rows:
        try:
            pids.append(int(row[1]))
        except Exception:
            pass
    if pids:
        return pids
    try:
        r = subprocess.run(
            [
                'powershell.exe', '-NoProfile', '-Command',
                "Get-Process cloudflared -ErrorAction SilentlyContinue | "
                "ForEach-Object { $_.Id }"
            ],
            capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        for line in r.stdout.splitlines():
            line = line.strip()
            if line.isdigit():
                pids.append(int(line))
    except Exception:
        pass
    return pids


def _extract_tunnel_url(text):
    match = TUNNEL_URL_RE.search(text or '')
    if not match:
        return ''
    return match.group(0).rstrip('.,;)')


def _find_cloudflared():
    candidates = [
        os.path.join(BASE_DIR, 'tools', 'cloudflared.exe'),
        resource_path(os.path.join('tools', 'cloudflared.exe')),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return shutil.which('cloudflared')

def _find_pg_dump():
    """找 pg_dump.exe：PATH → 登錄 → 掃目錄。"""
    # 1. PATH
    found = shutil.which('pg_dump')
    if found:
        return found
    # 2. Windows Registry（最可靠，不依賴版本號）
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                             r'SOFTWARE\PostgreSQL\Installations')
        for i in range(winreg.QueryInfoKey(key)[0]):
            sub = winreg.OpenKey(key, winreg.EnumKey(key, i))
            try:
                base = winreg.QueryValueEx(sub, 'Base Directory')[0]
                p = os.path.join(base, 'bin', 'pg_dump.exe')
                if os.path.isfile(p):
                    return p
            except Exception:
                pass
    except Exception:
        pass
    # 3. 掃常見安裝目錄（fallback）
    for root in (r'C:\Program Files\PostgreSQL',
                 r'C:\Program Files (x86)\PostgreSQL'):
        if os.path.isdir(root):
            for ver in sorted(os.listdir(root), reverse=True):
                p = os.path.join(root, ver, 'bin', 'pg_dump.exe')
                if os.path.isfile(p):
                    return p
    return 'pg_dump'


def _find_pid_by_port(port):
    """找出監聽指定 port 的 PID（netstat）。"""
    try:
        r = subprocess.run(
            ['netstat', '-ano'], capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW)
        for line in r.stdout.splitlines():
            if f':{port} ' in line and 'LISTENING' in line:
                return int(line.split()[-1])
    except Exception:
        pass
    return None


# ── Worker threads ────────────────────────────────────────────────────────────

class LogStreamer(QThread):
    line_ready = Signal(str)

    def __init__(self, proc):
        super().__init__()
        self.proc = proc

    def run(self):
        for raw in iter(self.proc.stdout.readline, b''):
            text = raw.decode('utf-8', errors='replace').rstrip()
            if text:
                self.line_ready.emit(text)
        self.proc.stdout.close()


class SSELogReader(QThread):
    """訂閱 web_admin 的 SSE log 端點，把 log 轉發到 LogPane。"""
    line_ready = Signal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url
        self._running = True

    def stop(self):
        self._running = False

    def run(self):
        while self._running:
            try:
                req = urllib.request.Request(self.url)
                with urllib.request.urlopen(req, timeout=60) as resp:
                    for raw in resp:
                        if not self._running:
                            return
                        line = raw.decode('utf-8', errors='replace').strip()
                        if line.startswith('data: '):
                            try:
                                data = json.loads(line[6:])
                                if data.get('msg') and not data.get('ping'):
                                    self.line_ready.emit(data['msg'])
                            except Exception:
                                pass
            except Exception:
                if self._running:
                    time.sleep(3)


class CloudTunnelWorker(QThread):
    state_changed = Signal(str)
    pid_ready = Signal(int)
    url_ready = Signal(str)
    line_ready = Signal(str)

    def __init__(self, cloudflared_path, target_url, log_path):
        super().__init__()
        self.cloudflared_path = cloudflared_path
        self.target_url = target_url
        self.log_path = log_path
        self._reading = True

    def stop(self):
        self._reading = False

    def run(self):
        global cloud_tunnel_proc
        self.state_changed.emit('等待前端網頁就緒...')
        deadline = time.time() + 30
        while time.time() < deadline:
            if Monitor.http_ok(FRONTEND_PORT):
                break
            time.sleep(1)
        else:
            self.state_changed.emit('前端網頁未就緒，無法建立 Tunnel')
            return

        self.state_changed.emit('正在連接 Cloud Tunnel...')
        cmd = [
            self.cloudflared_path,
            'tunnel',
            '--url',
            self.target_url,
            '--no-autoupdate',
        ]
        try:
            log_file = open(self.log_path, 'w', encoding='utf-8', errors='replace')
            cloud_tunnel_proc = subprocess.Popen(
                cmd,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except Exception as e:
            self.state_changed.emit(f'啟動 cloudflared 失敗: {e}')
            cloud_tunnel_proc = None
            return

        self.pid_ready.emit(cloud_tunnel_proc.pid)
        found_url = False
        try:
            with open(self.log_path, 'r', encoding='utf-8', errors='replace') as reader:
                while self._reading and cloud_tunnel_proc and cloud_tunnel_proc.poll() is None:
                    line = reader.readline()
                    if not line:
                        time.sleep(0.2)
                        continue
                    text = line.rstrip()
                    if not text:
                        continue
                    self.line_ready.emit(text)
                    url = _extract_tunnel_url(text)
                    if url and not found_url:
                        found_url = True
                        self.url_ready.emit(url)
                        self.state_changed.emit('Cloud Tunnel 已連接')

                for line in reader:
                    text = line.rstrip()
                    if text:
                        self.line_ready.emit(text)
                        url = _extract_tunnel_url(text)
                        if url and not found_url:
                            found_url = True
                            self.url_ready.emit(url)
                            self.state_changed.emit('Cloud Tunnel 已連接')
        finally:
            try:
                log_file.close()
            except Exception:
                pass
        if cloud_tunnel_proc and cloud_tunnel_proc.poll() is not None:
            cloud_tunnel_proc = None
        if self._reading and not found_url:
            self.state_changed.emit('Cloud Tunnel 已關閉')


class Monitor(QThread):
    status_changed = Signal(bool, bool, bool, bool, bool, bool)
    # b_alive, b_http, f_alive, f_http, wa_alive, wa_http

    def __init__(self):
        super().__init__()
        self._running = True

    def stop(self):
        self._running = False

    @staticmethod
    def port_open(port):
        """TCP port 是否有人在監聽（不管是誰啟動的）。"""
        try:
            s = socket.create_connection(('localhost', int(port)), timeout=0.5)
            s.close()
            return True
        except Exception:
            return False

    @staticmethod
    def http_ok(port):
        try:
            r = urllib.request.urlopen(f'http://localhost:{port}/', timeout=1)
            return r.status < 500
        except Exception:
            return False

    def run(self):
        while self._running:
            # 先看本地 handle，再 fallback 到 port scan
            b_local  = backend_proc   is not None and backend_proc.poll()   is None
            f_local  = frontend_proc  is not None and frontend_proc.poll()  is None
            wa_local = web_admin_proc is not None and web_admin_proc.poll() is None

            b_alive  = b_local  or self.port_open(BACKEND_PORT)
            f_alive  = f_local  or self.port_open(FRONTEND_PORT)
            wa_alive = wa_local or self.port_open(WEB_ADMIN_PORT)

            b_http   = self.http_ok(BACKEND_PORT)   if b_alive  else False
            f_http   = self.http_ok(FRONTEND_PORT)  if f_alive  else False
            wa_http  = self.http_ok(WEB_ADMIN_PORT) if wa_alive else False
            self.status_changed.emit(b_alive, b_http, f_alive, f_http, wa_alive, wa_http)
            time.sleep(2)


# ── Custom widgets ────────────────────────────────────────────────────────────

class StatusDot(QLabel):
    def __init__(self):
        super().__init__('●')
        self.setFont(QFont('Segoe UI', FS['dot'], QFont.Weight.Bold))
        self.set_state('off')

    def set_state(self, state):
        colors = {'on': '#10b981', 'starting': '#f59e0b', 'off': '#374151'}
        self.setStyleSheet(f'color: {colors.get(state, "#374151")}; background: transparent;')


class ServiceCard(QFrame):
    def __init__(self, name, port, accent, endpoint_text=None):
        super().__init__()
        self.setObjectName('serviceCard')
        self.setStyleSheet('#serviceCard { background: #111827; border-radius: 12px; border: 1px solid #1f2937; }')

        lay = QHBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(14)

        bar = QFrame()
        bar.setFixedSize(3, 36)
        bar.setStyleSheet(f'background: {accent}; border-radius: 2px;')
        lay.addWidget(bar)

        info = QVBoxLayout()
        info.setSpacing(3)
        self.name_lbl = QLabel(name)
        self.name_lbl.setFont(QFont('Segoe UI', FS['service'], QFont.Weight.Bold))
        self.name_lbl.setStyleSheet(f'color: {C["text"]}; background: transparent;')
        self.port_lbl = QLabel(endpoint_text if endpoint_text is not None else f'localhost:{port}')
        self.port_lbl.setFont(QFont('Segoe UI', FS['label'], QFont.Weight.Bold))
        self.port_lbl.setStyleSheet(f'color: {C["text_muted"]}; background: transparent;')
        self.port_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        info.addWidget(self.name_lbl)
        info.addWidget(self.port_lbl)
        lay.addLayout(info)
        lay.addStretch()

        right = QVBoxLayout()
        right.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        right.setSpacing(4)
        self.dot = StatusDot()
        self.dot.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.status_lbl = QLabel('停止')
        self.status_lbl.setFont(QFont('Segoe UI', FS['label'], QFont.Weight.Bold))
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.status_lbl.setStyleSheet(f'color: {C["off"]}; background: transparent;')
        self.http_lbl = QLabel('HTTP ✗')
        self.http_lbl.setFont(QFont('Segoe UI', FS['label_sm'], QFont.Weight.Bold))
        self.http_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.http_lbl.setStyleSheet(f'color: {C["off"]}; background: transparent;')
        right.addWidget(self.dot)
        right.addWidget(self.status_lbl)
        right.addWidget(self.http_lbl)
        lay.addLayout(right)

    def update(self, alive, http):
        if not alive:
            self.dot.set_state('off')
            self.status_lbl.setText('停止')
            self.status_lbl.setStyleSheet(f'color: {C["off"]}; background: transparent;')
            self.http_lbl.setText('HTTP ✗')
            self.http_lbl.setStyleSheet(f'color: {C["off"]}; background: transparent;')
        elif http:
            self.dot.set_state('on')
            self.status_lbl.setText('運行中')
            self.status_lbl.setStyleSheet(f'color: {C["on"]}; background: transparent;')
            self.http_lbl.setText('HTTP ✓')
            self.http_lbl.setStyleSheet(f'color: {C["on"]}; background: transparent;')
        else:
            self.dot.set_state('starting')
            self.status_lbl.setText('啟動中')
            self.status_lbl.setStyleSheet(f'color: {C["starting"]}; background: transparent;')
            self.http_lbl.setText('HTTP …')
            self.http_lbl.setStyleSheet(f'color: {C["starting"]}; background: transparent;')

    def set_custom(self, state, status_text, detail_text, endpoint_text=None):
        color = {
            'on': C['on'],
            'starting': C['starting'],
            'unknown': C['warn'],
            'off': C['off'],
        }.get(state, C['off'])
        dot_state = 'starting' if state == 'unknown' else state
        self.dot.set_state(dot_state)
        self.status_lbl.setText(status_text)
        self.status_lbl.setStyleSheet(f'color: {color}; background: transparent;')
        self.http_lbl.setText(detail_text)
        self.http_lbl.setStyleSheet(f'color: {color}; background: transparent;')
        if endpoint_text is not None:
            self.port_lbl.setText(endpoint_text)
            self.port_lbl.setToolTip(endpoint_text)


class ActionButton(QPushButton):
    def __init__(self, text, color, icon_text=''):
        super().__init__(f'{icon_text}  {text}' if icon_text else text)
        self.color = color
        self.setFont(QFont('Segoe UI', FS['button'], QFont.Weight.Bold))
        self.setFixedHeight(40)
        self.setMinimumWidth(110)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        dark = self._darken(color)
        self.setStyleSheet(f'''
            QPushButton {{
                background: {color}; color: white; border: none;
                border-radius: 8px; padding: 0 18px; font-size: {FS["button"]}pt;
            }}
            QPushButton:hover {{ background: {dark}; }}
            QPushButton:pressed {{ background: {dark}; padding-top: 1px; }}
            QPushButton:disabled {{ background: #1f2937; color: #374151; }}
        ''')

    def _darken(self, h):
        h = h.lstrip('#')
        r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
        return '#{:02x}{:02x}{:02x}'.format(max(0,r-30), max(0,g-30), max(0,b-30))


class LogPane(QFrame):
    def __init__(self, title, accent):
        super().__init__()
        self.setObjectName('logPane')
        self.setStyleSheet('#logPane { background: #0d1117; border-radius: 12px; border: 1px solid #1f2937; }')

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        hdr = QFrame()
        hdr.setFixedHeight(40)
        hdr.setStyleSheet('background: #111827; border-top-left-radius: 12px; border-top-right-radius: 12px; border-bottom: 1px solid #1f2937;')
        hdr_lay = QHBoxLayout(hdr)
        hdr_lay.setContentsMargins(16, 0, 16, 0)

        dot = QLabel('●')
        dot.setFont(QFont('Segoe UI', FS['log_header'], QFont.Weight.Bold))
        dot.setStyleSheet(f'color: {accent}; background: transparent;')
        hdr_lay.addWidget(dot)

        title_lbl = QLabel(title)
        title_lbl.setFont(QFont('Segoe UI', FS['log_header'], QFont.Weight.Bold))
        title_lbl.setStyleSheet(f'color: {C["log_header"]}; background: transparent;')
        hdr_lay.addWidget(title_lbl)
        hdr_lay.addStretch()

        self.count_lbl = QLabel('0 行')
        self.count_lbl.setFont(QFont('Segoe UI', FS['label_sm'], QFont.Weight.Bold))
        self.count_lbl.setStyleSheet(f'color: {C["text_dim"]}; background: transparent;')
        hdr_lay.addWidget(self.count_lbl)
        lay.addWidget(hdr)

        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.text.setFont(QFont('Consolas', FS['log']))
        self.text.setStyleSheet('''
            QTextEdit { background: transparent; color: #6b7280; border: none; padding: 12px; }
            QScrollBar:vertical { background: #111827; width: 6px; border-radius: 3px; }
            QScrollBar::handle:vertical { background: #374151; border-radius: 3px; min-height: 20px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        ''')
        lay.addWidget(self.text)
        self._line_count = 0

    def append(self, msg, color=None):
        color = color or C['log_text']
        ts = datetime.now().strftime('%H:%M:%S')
        cursor = self.text.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.text.setTextCursor(cursor)
        self.text.setTextColor(QColor(C['log_ts']))
        self.text.insertPlainText(f'[{ts}] ')
        self.text.setTextColor(QColor(color))
        self.text.insertPlainText(msg + '\n')
        self.text.verticalScrollBar().setValue(self.text.verticalScrollBar().maximum())
        self._line_count += 1
        self.count_lbl.setText(f'{self._line_count} 行')

    def clear(self):
        self.text.clear()
        self._line_count = 0
        self.count_lbl.setText('0 行')

    def append_line(self, text):
        if any(kw in text.lower() for kw in ('error', 'err', '錯誤')):
            self.append(text, C['err'])
        elif any(kw in text.lower() for kw in ('warn', 'warning')):
            self.append(text, C['warn'])
        elif any(kw in text.lower() for kw in ('started', 'running', 'ready', 'listening', 'application startup')):
            self.append(text, C['ok'])
        else:
            self.append(text, C['log_text'])


class CloudTunnelDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Cloud Tunnel')
        self.setMinimumWidth(560)
        self.setStyleSheet('''
            QDialog { background: #030712; }
            QLabel { color: #ffffff; background: transparent; }
            QLineEdit {
                background: #111827; color: #f9fafb;
                border: 1px solid #1f2937; border-radius: 8px;
                padding: 9px 12px; font-size: 11pt;
            }
        ''')

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        title = QLabel('Cloud Tunnel')
        title.setFont(QFont('Segoe UI', FS['service'], QFont.Weight.Bold))
        lay.addWidget(title)

        self.status_lbl = QLabel('尚未連接')
        self.status_lbl.setFont(QFont('Segoe UI', FS['label'], QFont.Weight.Bold))
        self.status_lbl.setStyleSheet(f'color: {C["off"]};')
        lay.addWidget(self.status_lbl)

        self.url_edit = QLineEdit()
        self.url_edit.setReadOnly(True)
        self.url_edit.setPlaceholderText('連接後會顯示 Cloudflare 公開網址')
        lay.addWidget(self.url_edit)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setFixedHeight(150)
        self.log.setFont(QFont('Consolas', FS['log']))
        self.log.setStyleSheet('''
            QTextEdit {
                background: #0d1117; color: #6b7280;
                border: 1px solid #1f2937; border-radius: 8px;
                padding: 10px;
            }
        ''')
        lay.addWidget(self.log)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.btn_connect = ActionButton('連接', '#3b82f6', '▶')
        self.btn_stop = ActionButton('關閉 Tunnel', '#ef4444', '■')
        self.btn_copy = ActionButton('複製網址', '#6366f1', '⧉')
        self.btn_open = ActionButton('開啟網址', '#10b981', '⬡')
        self.btn_stop.setEnabled(False)
        self.btn_copy.setEnabled(False)
        self.btn_open.setEnabled(False)
        row.addWidget(self.btn_connect)
        row.addWidget(self.btn_stop)
        row.addStretch()
        row.addWidget(self.btn_copy)
        row.addWidget(self.btn_open)
        lay.addLayout(row)

    def set_status(self, text, color=None):
        self.status_lbl.setText(text)
        self.status_lbl.setStyleSheet(f'color: {color or C["text"]};')

    def set_url(self, url):
        self.url_edit.setText(url)
        has_url = bool(url)
        self.btn_copy.setEnabled(has_url)
        self.btn_open.setEnabled(has_url)

    def append_log(self, text):
        ts = datetime.now().strftime('%H:%M:%S')
        self.log.append(f'[{ts}] {text}')


# ── Main window ───────────────────────────────────────────────────────────────

class Launcher(QMainWindow):
    def __init__(self):
        super().__init__()
        self.be_streamer = self.fe_streamer = self.wa_streamer = None
        self.be_sse = self.fe_sse = None   # SSE readers from web_admin
        self.tunnel_worker = None
        self.tunnel_dialog = None
        self.tunnel_url = ''
        self.tunnel_pid = None
        self.tunnel_state = 'none'
        self.unknown_tunnel_pids = []
        self.monitor = Monitor()
        self.monitor.status_changed.connect(self.on_status)
        self.monitor.start()

        self.setWindowTitle('Store Manager Launcher')
        self.setWindowIcon(QIcon(APP_ICON))
        self.resize(960, 680)
        self.setMinimumSize(760, 540)
        self._build_ui()
        self._apply_style()
        self.refresh_tunnel_state(log=True)

    def _apply_style(self):
        self.setStyleSheet('''
            QMainWindow, QWidget { background: #030712; }
            QSplitter::handle { background: #1f2937; }
            QTabWidget::pane { border: none; background: transparent; }
            QTabBar::tab {
                background: #111827; color: #6b7280;
                padding: 8px 20px; border: none;
                font-size: 13px; font-weight: 600;
                border-bottom: 2px solid transparent;
                margin-right: 2px;
            }
            QTabBar::tab:selected { color: #f9fafb; border-bottom: 2px solid #3b82f6; background: #1f2937; }
            QTabBar::tab:hover:!selected { color: #d1d5db; }
        ''')

    # ── Header (shared) ───────────────────────────────────────────────────────
    def _make_header(self):
        header = QHBoxLayout()
        brand = QVBoxLayout()
        brand.setSpacing(2)
        title = QLabel('進銷存系統')
        title.setFont(QFont('Segoe UI', FS['title'], QFont.Weight.Bold))
        title.setStyleSheet(f'color: {C["text"]}; letter-spacing: 1px;')
        sub = QLabel('Store Manager · Launcher')
        sub.setFont(QFont('Segoe UI', FS['subtitle'], QFont.Weight.Bold))
        sub.setStyleSheet(f'color: {C["text_sub"]};')
        brand.addWidget(title)
        brand.addWidget(sub)
        header.addLayout(brand)
        header.addStretch()
        badge = QLabel('v1.0')
        badge.setFont(QFont('Segoe UI', FS['subtitle'], QFont.Weight.Bold))
        badge.setStyleSheet('color:#6366f1;background:rgba(99,102,241,.12);border:1px solid rgba(99,102,241,.25);border-radius:6px;padding:4px 10px;')
        header.addWidget(badge)
        return header

    # ── Tab 1: Service control ─────────────────────────────────────────────────
    def _build_tab1(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 16, 0, 0)
        lay.setSpacing(14)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        self.be_card = ServiceCard('Backend  ·  FastAPI', BACKEND_PORT, '#3b82f6')
        self.fe_card = ServiceCard('Frontend  ·  Vite',   FRONTEND_PORT, '#8b5cf6')
        self.tunnel_card = ServiceCard('Cloud Tunnel  ·  公開網址', '', '#6366f1', endpoint_text='未連接')
        cards_row.addWidget(self.be_card)
        cards_row.addWidget(self.fe_card)
        cards_row.addWidget(self.tunnel_card)
        lay.addLayout(cards_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.btn_start = ActionButton('啟動',    '#3b82f6', '▶')
        self.btn_stop  = ActionButton('停止',    '#ef4444', '■')
        self.btn_tunnel = ActionButton('連接 Tunnel', '#6366f1', '☁')
        self.btn_open  = ActionButton('開啟網頁', '#10b981', '⬡')
        self.btn_clear = ActionButton('清除記錄', '#374151', '↺')
        self.btn_stop.setEnabled(False)
        self.btn_open.setEnabled(False)
        self.btn_start.clicked.connect(self.start_all)
        self.btn_stop.clicked.connect(self.stop_all)
        self.btn_tunnel.clicked.connect(self.open_cloud_tunnel_dialog)
        self.btn_open.clicked.connect(lambda: webbrowser.open(f'http://localhost:{FRONTEND_PORT}'))
        self.btn_clear.clicked.connect(lambda: [self.be_log.clear(), self.fe_log.clear()])
        btn_row.addWidget(self.btn_start)
        btn_row.addWidget(self.btn_stop)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_tunnel)
        btn_row.addWidget(self.btn_open)
        btn_row.addWidget(self.btn_clear)
        lay.addLayout(btn_row)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(10)
        self.be_log = LogPane(f'Backend  :{BACKEND_PORT}',  '#3b82f6')
        self.fe_log = LogPane(f'Frontend  :{FRONTEND_PORT}', '#8b5cf6')
        splitter.addWidget(self.be_log)
        splitter.addWidget(self.fe_log)
        splitter.setSizes([480, 480])
        lay.addWidget(splitter)

        self.be_log.append('就緒，等待啟動...', C['off'])
        self.fe_log.append('就緒，等待啟動...', C['off'])
        return w

    # ── Tab 2: Web Admin control ───────────────────────────────────────────────
    def _build_tab2(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 16, 0, 0)
        lay.setSpacing(14)

        self.wa_card = ServiceCard('Web Admin  ·  Flask', WEB_ADMIN_PORT, '#f59e0b')
        lay.addWidget(self.wa_card)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.wa_btn_start = ActionButton('啟動 Web Admin', '#f59e0b', '▶')
        self.wa_btn_stop  = ActionButton('停止',           '#ef4444', '■')
        self.wa_btn_open  = ActionButton('開啟管理網頁',   '#10b981', '⬡')
        self.wa_btn_clear = ActionButton('清除記錄',       '#374151', '↺')
        self.wa_btn_stop.setEnabled(False)
        self.wa_btn_open.setEnabled(False)
        self.wa_btn_start.clicked.connect(self.start_web_admin)
        self.wa_btn_stop.clicked.connect(self.stop_web_admin)
        self.wa_btn_open.clicked.connect(lambda: webbrowser.open(f'http://localhost:{WEB_ADMIN_PORT}'))
        self.wa_btn_clear.clicked.connect(lambda: self.wa_log.clear())
        btn_row.addWidget(self.wa_btn_start)
        btn_row.addWidget(self.wa_btn_stop)
        btn_row.addStretch()
        btn_row.addWidget(self.wa_btn_open)
        btn_row.addWidget(self.wa_btn_clear)
        lay.addLayout(btn_row)

        self.wa_log = LogPane(f'Web Admin  :{WEB_ADMIN_PORT}', '#f59e0b')
        lay.addWidget(self.wa_log)
        self.wa_log.append('就緒，等待啟動...', C['off'])
        return w

    # ── Bottom toolbar (shared) ────────────────────────────────────────────────
    def _make_bottom_toolbar(self):
        bar = QFrame()
        bar.setFixedHeight(52)
        bar.setStyleSheet('background: #111827; border-top: 1px solid #1f2937;')
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(20, 0, 20, 0)
        lay.setSpacing(8)

        def small_btn(text, color):
            b = QPushButton(text)
            b.setFont(QFont('Segoe UI', 11, QFont.Weight.Bold))
            b.setFixedHeight(32)
            b.setMinimumWidth(100)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            dark = '#{:02x}{:02x}{:02x}'.format(*[max(0, int(color.lstrip('#')[i:i+2], 16)-30) for i in (0,2,4)])
            b.setStyleSheet(f'QPushButton{{background:{color};color:white;border:none;border-radius:6px;padding:0 14px;}} QPushButton:hover{{background:{dark};}} QPushButton:disabled{{background:#1f2937;color:#374151;}}')
            return b

        sep_lbl = QLabel('工具')
        sep_lbl.setFont(QFont('Segoe UI', 10, QFont.Weight.Bold))
        sep_lbl.setStyleSheet('color: #374151;')
        lay.addWidget(sep_lbl)

        self.btn_backup  = small_btn('💾 備份 DB',   '#d97706')
        self.btn_install = small_btn('⚙ 安裝服務',   '#6366f1')
        self.btn_remove  = small_btn('✕ 移除服務',   '#374151')
        self.btn_backup.clicked.connect(self.do_backup)
        self.btn_install.clicked.connect(self.do_install_service)
        self.btn_remove.clicked.connect(self.do_remove_service)
        lay.addWidget(self.btn_backup)
        lay.addWidget(self.btn_install)
        lay.addWidget(self.btn_remove)
        lay.addStretch()

        self.status_lbl = QLabel('● 就緒')
        self.status_lbl.setFont(QFont('Segoe UI', FS['label'], QFont.Weight.Bold))
        self.status_lbl.setStyleSheet(f'color: {C["off"]};')
        lay.addWidget(self.status_lbl)
        return bar

    # ── Build full UI ─────────────────────────────────────────────────────────
    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setContentsMargins(24, 20, 24, 0)
        main.setSpacing(16)

        main.addLayout(self._make_header())

        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet('background: #111827; max-height: 1px;')
        main.addWidget(div)

        tabs = QTabWidget()
        tabs.addTab(self._build_tab1(), '  服務管理  ')
        tabs.addTab(self._build_tab2(), '  網頁管理  ')
        main.addWidget(tabs)

        main.addWidget(self._make_bottom_toolbar())

    # ── Monitor callback ──────────────────────────────────────────────────────
    def on_status(self, b_alive, b_http, f_alive, f_http, wa_alive, wa_http):
        self.be_card.update(b_alive, b_http)
        self.fe_card.update(f_alive, f_http)
        self.wa_card.update(wa_alive, wa_http)
        self.refresh_tunnel_state()

        self.btn_start.setEnabled(not (b_alive and f_alive))
        self.btn_stop.setEnabled(b_alive or f_alive)
        self.btn_open.setEnabled(f_http)

        self.wa_btn_start.setEnabled(not wa_alive)
        self.wa_btn_stop.setEnabled(wa_alive)
        self.wa_btn_open.setEnabled(wa_http)

        if b_alive and f_alive and b_http and f_http:
            self.status_lbl.setText('● 全部運行中')
            self.status_lbl.setStyleSheet(f'color: {C["on"]};')
        elif b_alive or f_alive or wa_alive:
            self.status_lbl.setText('◑ 啟動中...')
            self.status_lbl.setStyleSheet(f'color: {C["starting"]};')
        else:
            self.status_lbl.setText('● 已停止')
            self.status_lbl.setStyleSheet(f'color: {C["off"]};')

        # 若進程不是本地啟動，但 web_admin 有在跑 → 訂閱 SSE log
        if wa_http:
            if b_alive and backend_proc is None:
                self._ensure_sse('backend')
            if f_alive and frontend_proc is None:
                self._ensure_sse('frontend')

        # 進程已停止 → 清掉 SSE reader
        if not b_alive:
            self._stop_sse('backend')
        if not f_alive:
            self._stop_sse('frontend')

    def _sse_attr(self, service):
        return 'be_sse' if service == 'backend' else 'fe_sse'

    def _ensure_sse(self, service):
        attr = self._sse_attr(service)
        reader = getattr(self, attr)
        if reader and reader.isRunning():
            return
        url = f'http://localhost:{WEB_ADMIN_PORT}/api/logs/{service}'
        reader = SSELogReader(url)
        log_pane = self.be_log if service == 'backend' else self.fe_log
        reader.line_ready.connect(log_pane.append_line)
        reader.start()
        setattr(self, attr, reader)

    def _stop_sse(self, service):
        attr = self._sse_attr(service)
        reader = getattr(self, attr)
        if reader:
            reader.stop()
            setattr(self, attr, None)

    # ── Service actions ───────────────────────────────────────────────────────
    def start_all(self):
        global backend_proc, frontend_proc
        # 本地啟動前先斷開 SSE（避免 log 重複）
        self._stop_sse('backend')
        self._stop_sse('frontend')
        if Monitor.port_open(BACKEND_PORT):
            self.be_log.append(f'後端已在 localhost:{BACKEND_PORT} 運行，略過啟動', C['ok'])
        else:
            self.be_log.append('▶ 啟動後端...', '#3b82f6')
            try:
                backend_proc = subprocess.Popen(
                    [VENV_PYTHON, '-m', 'uvicorn', 'main:app', f'--port={BACKEND_PORT}', '--reload'],
                    cwd=os.path.join(BASE_DIR, 'backend'),
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW)
                self.be_streamer = LogStreamer(backend_proc)
                self.be_streamer.line_ready.connect(self.be_log.append_line)
                self.be_streamer.start()
            except Exception as e:
                self.be_log.append(f'錯誤: {e}', C['err'])

        if Monitor.port_open(FRONTEND_PORT):
            self.fe_log.append(f'前端已在 localhost:{FRONTEND_PORT} 運行，略過啟動', C['ok'])
        else:
            self.fe_log.append('▶ 啟動前端...', '#8b5cf6')
            try:
                frontend_proc = subprocess.Popen(
                    ['npm', 'run', 'dev'],
                    cwd=os.path.join(BASE_DIR, 'frontend'),
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    shell=True,
                    creationflags=subprocess.CREATE_NO_WINDOW)
                self.fe_streamer = LogStreamer(frontend_proc)
                self.fe_streamer.line_ready.connect(self.fe_log.append_line)
                self.fe_streamer.start()
            except Exception as e:
                self.fe_log.append(f'錯誤: {e}', C['err'])

        self.btn_start.setEnabled(False)

    @staticmethod
    def _kill_tree(pid):
        """Windows: 殺掉 process 及所有子進程（解決 npm shell 殘留問題）。"""
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(pid)],
                       capture_output=True)

    def stop_all(self):
        global backend_proc, frontend_proc
        self._stop_sse('backend')
        self._stop_sse('frontend')

        if backend_proc and backend_proc.poll() is None:
            self._kill_tree(backend_proc.pid)
            self.be_log.append('■ 後端已停止', C['err'])
        elif Monitor.port_open(BACKEND_PORT):
            pid = _find_pid_by_port(BACKEND_PORT)
            if pid:
                self._kill_tree(pid)
                self.be_log.append(f'■ 後端已停止 (外部進程 pid {pid})', C['err'])
        backend_proc = None

        if frontend_proc and frontend_proc.poll() is None:
            self._kill_tree(frontend_proc.pid)
            self.fe_log.append('■ 前端已停止', C['err'])
        elif Monitor.port_open(FRONTEND_PORT):
            pid = _find_pid_by_port(FRONTEND_PORT)
            if pid:
                self._kill_tree(pid)
                self.fe_log.append(f'■ 前端已停止 (外部進程 pid {pid})', C['err'])
        frontend_proc = None

    def start_web_admin(self):
        global web_admin_proc
        self.wa_log.append('▶ 啟動 Web Admin...', '#f59e0b')
        try:
            web_admin_proc = subprocess.Popen(
                [VENV_PYTHON, os.path.join(BASE_DIR, 'web_admin.py')],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW)
            self.wa_streamer = LogStreamer(web_admin_proc)
            self.wa_streamer.line_ready.connect(self.wa_log.append_line)
            self.wa_streamer.start()
        except Exception as e:
            self.wa_log.append(f'錯誤: {e}', C['err'])
        self.wa_btn_start.setEnabled(False)

    def stop_web_admin(self):
        global web_admin_proc
        if web_admin_proc and web_admin_proc.poll() is None:
            self._kill_tree(web_admin_proc.pid)
            self.wa_log.append('■ Web Admin 已停止', C['err'])
        elif Monitor.port_open(WEB_ADMIN_PORT):
            pid = _find_pid_by_port(WEB_ADMIN_PORT)
            if pid:
                self._kill_tree(pid)
                self.wa_log.append(f'■ Web Admin 已停止 (外部進程 pid {pid})', C['err'])
        web_admin_proc = None

    # ── Cloud Tunnel ──────────────────────────────────────────────────────────
    def _current_tunnel_running(self):
        if cloud_tunnel_proc is not None and cloud_tunnel_proc.poll() is None:
            self.tunnel_pid = cloud_tunnel_proc.pid
            return True
        return self.tunnel_pid is not None and _is_cloudflared_pid(self.tunnel_pid)

    def _sync_tunnel_card(self):
        if not hasattr(self, 'tunnel_card'):
            return
        running = self._current_tunnel_running()
        unknown = self.tunnel_state == 'unknown' and bool(self.unknown_tunnel_pids)
        if running and self.tunnel_url:
            self.tunnel_card.set_custom('on', '運行中', 'Tunnel ✓', self.tunnel_url)
        elif running:
            pid_text = f'pid:{self.tunnel_pid}' if self.tunnel_pid else '等待網址'
            self.tunnel_card.set_custom('starting', '連接中', 'Tunnel …', pid_text)
        elif unknown:
            pids = ', '.join(str(p) for p in self.unknown_tunnel_pids)
            self.tunnel_card.set_custom('unknown', '未知', 'Tunnel ?', f'pid:{pids}')
        else:
            self.tunnel_card.set_custom('off', '未連接', 'Tunnel ✗', '未連接')

    def refresh_tunnel_state(self, log=False):
        if cloud_tunnel_proc is not None and cloud_tunnel_proc.poll() is None:
            self.tunnel_pid = cloud_tunnel_proc.pid
            self.tunnel_state = 'known' if self.tunnel_url else 'starting'
            self.unknown_tunnel_pids = [p for p in _list_cloudflared_pids() if p != self.tunnel_pid]
            self._sync_tunnel_dialog()
            return bool(self.tunnel_url)

        state = _load_tunnel_state()
        pid = state.get('pid')
        url = state.get('url') or ''
        known_running = pid and url and _is_cloudflared_pid(pid)

        if known_running:
            self.tunnel_pid = int(pid)
            self.tunnel_url = url
            self.tunnel_state = 'known'
            self.unknown_tunnel_pids = [p for p in _list_cloudflared_pids() if p != self.tunnel_pid]
            if log:
                self.fe_log.append(f'Cloud Tunnel 已復用先前連線: {url}', C['ok'])
            self._sync_tunnel_card()
            self._sync_tunnel_dialog()
            return True

        if state:
            _clear_tunnel_state()

        self.tunnel_pid = None
        self.tunnel_url = ''
        self.unknown_tunnel_pids = _list_cloudflared_pids()
        self.tunnel_state = 'unknown' if self.unknown_tunnel_pids else 'none'
        if log and self.tunnel_state == 'unknown':
            pids = ', '.join(str(p) for p in self.unknown_tunnel_pids)
            self.fe_log.append(f'偵測到未知 Cloud Tunnel 正在執行 (pid {pids})，網址無法還原', C['warn'])
        self._sync_tunnel_card()
        self._sync_tunnel_dialog()
        return False

    def _save_current_tunnel_state(self):
        if not self.tunnel_pid or not self.tunnel_url:
            return
        _save_tunnel_state({
            'pid': self.tunnel_pid,
            'url': self.tunnel_url,
            'target_url': f'http://localhost:{FRONTEND_PORT}',
            'cloudflared_path': _find_cloudflared() or '',
            'started_at': datetime.now().isoformat(timespec='seconds'),
        })

    def open_cloud_tunnel_dialog(self):
        if not self.tunnel_dialog:
            self.tunnel_dialog = CloudTunnelDialog(self)
            self.tunnel_dialog.btn_connect.clicked.connect(self.start_cloud_tunnel)
            self.tunnel_dialog.btn_stop.clicked.connect(self.stop_cloud_tunnel)
            self.tunnel_dialog.btn_copy.clicked.connect(self.copy_tunnel_url)
            self.tunnel_dialog.btn_open.clicked.connect(self.open_tunnel_url)
        self.refresh_tunnel_state()
        self.tunnel_dialog.show()
        self.tunnel_dialog.raise_()
        self.tunnel_dialog.activateWindow()

    def _sync_tunnel_dialog(self):
        if not self.tunnel_dialog:
            self._sync_tunnel_card()
            return
        running = self._current_tunnel_running()
        unknown = self.tunnel_state == 'unknown' and bool(self.unknown_tunnel_pids)
        self.tunnel_dialog.btn_connect.setEnabled(not running and not unknown)
        self.tunnel_dialog.btn_stop.setEnabled(running or unknown)
        self.tunnel_dialog.set_url(self.tunnel_url)
        if running and self.tunnel_url:
            self.tunnel_dialog.set_status('Cloud Tunnel 已連接', C['on'])
        elif running:
            self.tunnel_dialog.set_status('正在連接 Cloud Tunnel...', C['starting'])
        elif unknown:
            pids = ', '.join(str(p) for p in self.unknown_tunnel_pids)
            self.tunnel_dialog.set_status(f'偵測到未知 Tunnel (pid {pids})', C['warn'])
        else:
            self.tunnel_dialog.set_status('尚未連接', C['off'])
        self._sync_tunnel_card()

    def start_cloud_tunnel(self):
        self.refresh_tunnel_state()
        if self.tunnel_state == 'known' and self._current_tunnel_running():
            if self.tunnel_dialog:
                self.tunnel_dialog.append_log('已偵測到先前 Tunnel，直接復用，不建立新連線')
            self._sync_tunnel_dialog()
            return

        if self.tunnel_state == 'unknown' and self.unknown_tunnel_pids:
            pids = ', '.join(str(p) for p in self.unknown_tunnel_pids)
            msg = f'偵測到未知 Cloud Tunnel 正在執行 (pid {pids})，請先關閉後再建立新 Tunnel'
            if self.tunnel_dialog:
                self.tunnel_dialog.append_log(msg)
            self.fe_log.append(msg, C['warn'])
            self._sync_tunnel_dialog()
            return

        if cloud_tunnel_proc is not None and cloud_tunnel_proc.poll() is None:
            self._sync_tunnel_dialog()
            return

        cloudflared = _find_cloudflared()
        if not cloudflared:
            QMessageBox.warning(
                self,
                '缺少 cloudflared',
                '找不到 cloudflared.exe\n\n請放到 tools\\cloudflared.exe，或先安裝 Cloudflare cloudflared。'
            )
            return

        if not Monitor.http_ok(FRONTEND_PORT):
            self.fe_log.append('Cloud Tunnel 需要前端網頁，正在自動啟動服務...', '#6366f1')
            if self.tunnel_dialog:
                self.tunnel_dialog.append_log('前端網頁尚未就緒，正在自動啟動服務...')
            self.start_all()

        self.tunnel_url = ''
        if self.tunnel_dialog:
            self.tunnel_dialog.set_url('')
            self.tunnel_dialog.btn_connect.setEnabled(False)
            self.tunnel_dialog.btn_stop.setEnabled(True)
            self.tunnel_dialog.set_status('正在準備 Cloud Tunnel...', C['starting'])
            self.tunnel_dialog.append_log(f'使用 {cloudflared}')

        self.tunnel_worker = CloudTunnelWorker(
            cloudflared,
            f'http://localhost:{FRONTEND_PORT}',
            TUNNEL_LOG_FILE
        )
        self.tunnel_worker.state_changed.connect(self.on_tunnel_state)
        self.tunnel_worker.pid_ready.connect(self.on_tunnel_pid)
        self.tunnel_worker.url_ready.connect(self.on_tunnel_url)
        self.tunnel_worker.line_ready.connect(self.on_tunnel_log)
        self.tunnel_worker.finished.connect(self.on_tunnel_finished)
        self.tunnel_worker.start()

    def stop_cloud_tunnel(self):
        global cloud_tunnel_proc
        stopped = False
        if cloud_tunnel_proc and cloud_tunnel_proc.poll() is None:
            self._kill_tree(cloud_tunnel_proc.pid)
            stopped = True
        elif self.tunnel_pid and _is_cloudflared_pid(self.tunnel_pid):
            self._kill_tree(self.tunnel_pid)
            stopped = True

        if not stopped and self.tunnel_state == 'unknown':
            for pid in list(self.unknown_tunnel_pids):
                if _is_cloudflared_pid(pid):
                    self._kill_tree(pid)
                    stopped = True

        if stopped and self.tunnel_dialog:
            self.tunnel_dialog.append_log('Cloud Tunnel 已關閉')
        cloud_tunnel_proc = None
        self.tunnel_pid = None
        self.tunnel_url = ''
        self.tunnel_state = 'none'
        self.unknown_tunnel_pids = []
        _clear_tunnel_state()
        self._sync_tunnel_card()
        self._sync_tunnel_dialog()

    def on_tunnel_state(self, text):
        color = C['starting']
        if '已連接' in text:
            color = C['on']
        elif '失敗' in text or '無法' in text:
            color = C['err']
        elif '關閉' in text:
            color = C['off']
        if self.tunnel_dialog:
            self.tunnel_dialog.set_status(text, color)
            self.tunnel_dialog.append_log(text)
        self.fe_log.append(text, color)

    def on_tunnel_pid(self, pid):
        self.tunnel_pid = pid
        self.tunnel_state = 'starting'
        if self.tunnel_dialog:
            self.tunnel_dialog.append_log(f'cloudflared 已啟動 (pid {pid})')
        self._sync_tunnel_card()
        self._sync_tunnel_dialog()

    def on_tunnel_url(self, url):
        if not url:
            return
        self.tunnel_url = url
        if cloud_tunnel_proc:
            self.tunnel_pid = cloud_tunnel_proc.pid
        self.tunnel_state = 'known'
        self._save_current_tunnel_state()
        if self.tunnel_dialog:
            self.tunnel_dialog.set_url(url)
            self.tunnel_dialog.btn_connect.setEnabled(False)
            self.tunnel_dialog.btn_stop.setEnabled(True)
        self.fe_log.append(f'Cloud Tunnel URL: {url}', C['ok'])
        self._sync_tunnel_card()

    def on_tunnel_log(self, text):
        if self.tunnel_dialog:
            self.tunnel_dialog.append_log(text)
        url = _extract_tunnel_url(text)
        if url and url != self.tunnel_url:
            self.on_tunnel_url(url)

    def on_tunnel_finished(self):
        if cloud_tunnel_proc is None:
            self.tunnel_url = ''
            self.tunnel_pid = None
            self.tunnel_state = 'none'
            _clear_tunnel_state()
        self._sync_tunnel_card()
        self._sync_tunnel_dialog()

    def copy_tunnel_url(self):
        if self.tunnel_url:
            QApplication.clipboard().setText(self.tunnel_url)
            if self.tunnel_dialog:
                self.tunnel_dialog.append_log('已複製網址')

    def open_tunnel_url(self):
        if self.tunnel_url:
            webbrowser.open(self.tunnel_url)

    # ── DB Backup ─────────────────────────────────────────────────────────────
    def do_backup(self):
        def run():
            try:
                parsed = urlparse(DATABASE_URL)
                db_user = parsed.username or 'postgres'
                db_pass = parsed.password or ''
                db_host = parsed.hostname or 'localhost'
                db_port = str(parsed.port or 5432)
                db_name = parsed.path.lstrip('/')

                backup_dir = os.path.join(BASE_DIR, 'backups')
                os.makedirs(backup_dir, exist_ok=True)
                ts = datetime.now().strftime('%Y%m%d_%H%M%S')
                out = os.path.join(backup_dir, f'{db_name}_{ts}.backup')

                pg_dump = shutil.which('pg_dump') or _find_pg_dump()
                env = os.environ.copy()
                env['PGPASSWORD'] = db_pass
                r = subprocess.run(
                    [pg_dump, '-Fc', '-h', db_host, '-p', db_port, '-U', db_user, db_name, '-f', out],
                    env=env, capture_output=True, text=True, timeout=120)
                if r.returncode == 0:
                    size = f'{os.path.getsize(out)/1024:.1f} KB'
                    self._log_all(f'✓ DB 備份完成 · {size} → {out}', C['ok'])
                else:
                    self._log_all(f'✗ 備份失敗: {r.stderr}', C['err'])
            except Exception as e:
                self._log_all(f'✗ 備份錯誤: {e}', C['err'])
        threading.Thread(target=run, daemon=True).start()

    # ── Windows Service ───────────────────────────────────────────────────────
    def _nssm(self):
        local = os.path.join(BASE_DIR, 'tools', 'nssm.exe')
        return local if os.path.exists(local) else shutil.which('nssm')

    def do_install_service(self):
        nssm = self._nssm()
        if not nssm:
            QMessageBox.warning(self, '缺少 nssm',
                '請下載 nssm.exe 至 tools\\nssm.exe\nhttps://nssm.cc/download')
            return
        def run():
            log_dir = os.path.join(BASE_DIR, 'logs')
            os.makedirs(log_dir, exist_ok=True)
            for service, exe, args, cwd in [
                ('StoreManager_Backend',
                 VENV_PYTHON, f'-m uvicorn main:app --port {BACKEND_PORT}',
                 os.path.join(BASE_DIR, 'backend')),
            ]:
                cmds = [
                    [nssm, 'install', service, exe, args],
                    [nssm, 'set', service, 'AppDirectory', cwd],
                    [nssm, 'set', service, 'AppStdout', os.path.join(log_dir, 'backend.log')],
                    [nssm, 'set', service, 'AppStderr', os.path.join(log_dir, 'backend_err.log')],
                    [nssm, 'set', service, 'Start', 'SERVICE_AUTO_START'],
                ]
                for cmd in cmds:
                    r = subprocess.run(cmd, capture_output=True, text=True)
                    if r.returncode != 0 and 'already' not in (r.stderr+r.stdout).lower():
                        self._log_all(f'✗ 安裝失敗: {r.stderr or r.stdout}', C['err'])
                        return
                self._log_all(f'✓ 服務 {service} 安裝完成 (自動啟動)', C['ok'])
        threading.Thread(target=run, daemon=True).start()

    def do_remove_service(self):
        nssm = self._nssm()
        def run():
            name = 'StoreManager_Backend'
            if nssm:
                subprocess.run([nssm, 'stop', name], capture_output=True)
                r = subprocess.run([nssm, 'remove', name, 'confirm'], capture_output=True, text=True)
            else:
                subprocess.run(['sc', 'stop', name], capture_output=True)
                r = subprocess.run(['sc', 'delete', name], capture_output=True, text=True)
            if r.returncode == 0:
                self._log_all(f'✓ 服務 {name} 已移除', C['ok'])
            else:
                self._log_all(f'✗ 移除失敗: {r.stderr or r.stdout}', C['err'])
        threading.Thread(target=run, daemon=True).start()

    def _log_all(self, msg, color=None):
        self.be_log.append(msg, color)
        self.fe_log.append(msg, color)
        self.wa_log.append(msg, color)

    # ── Close ─────────────────────────────────────────────────────────────────
    def closeEvent(self, event):
        global backend_proc, frontend_proc, web_admin_proc
        self.monitor.stop()
        self._stop_sse('backend')
        self._stop_sse('frontend')
        if self.tunnel_worker and self.tunnel_worker.isRunning():
            self.tunnel_worker.stop()
            self.tunnel_worker.wait(1000)
        # 只終止 log streamer threads，所有服務繼續跑
        for s in (self.be_streamer, self.fe_streamer, self.wa_streamer):
            if s and s.isRunning():
                s.terminate()
                s.wait(300)
        backend_proc = None
        frontend_proc = None
        web_admin_proc = None
        event.accept()


# ── Entry ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window,     QColor('#030712'))
    palette.setColor(QPalette.ColorRole.WindowText, QColor('#f9fafb'))
    app.setPalette(palette)
    app.setWindowIcon(QIcon(APP_ICON))

    win = Launcher()
    win.show()
    sys.exit(app.exec())
