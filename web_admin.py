import os
import sys
import json
import queue
import shutil
import socket
import subprocess
import threading
import datetime
import urllib.request
from urllib.parse import urlparse
from flask import Flask, render_template, jsonify, Response, request, stream_with_context
from flask_cors import CORS

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

VENV_PYTHON = os.path.join(BASE_DIR, '.venv', 'Scripts', 'python.exe')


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
    for k in list(env.keys()):
        for rk, rv in list(env.items()):
            env[k] = env[k].replace(f'${{{rk}}}', rv)
    return env


ENV = load_env()
BACKEND_PORT   = ENV.get('BACKEND_PORT',   '8010')
FRONTEND_PORT  = ENV.get('FRONTEND_PORT',  '8000')
WEB_ADMIN_PORT = ENV.get('WEB_ADMIN_PORT', '9000')
DATABASE_URL   = ENV.get('DATABASE_URL',   '')

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True
CORS(app)

# ── Process + log state ───────────────────────────────────────────────────────
procs      = {'backend': None, 'frontend': None}
log_qs     = {'backend': queue.Queue(maxsize=1000), 'frontend': queue.Queue(maxsize=1000)}
log_hist   = {'backend': [], 'frontend': []}
_hist_lock = threading.Lock()


def _push_log(service, msg):
    ts = datetime.datetime.now().strftime('%H:%M:%S')
    entry = {'ts': ts, 'msg': msg}
    with _hist_lock:
        log_hist[service].append(entry)
        if len(log_hist[service]) > 1000:
            log_hist[service].pop(0)
    try:
        log_qs[service].put_nowait(entry)
    except queue.Full:
        pass


def _stream_proc(proc, service):
    for raw in iter(proc.stdout.readline, b''):
        text = raw.decode('utf-8', errors='replace').rstrip()
        if text:
            _push_log(service, text)
    proc.stdout.close()


def _http_ok(port):
    try:
        r = urllib.request.urlopen(f'http://localhost:{port}/', timeout=1)
        return r.status < 500
    except Exception:
        return False


def _port_open(port):
    try:
        s = socket.create_connection(('localhost', int(port)), timeout=0.5)
        s.close()
        return True
    except Exception:
        return False


def _find_pg_dump():
    """找 pg_dump.exe：PATH → 登錄 → 掃目錄。"""
    found = shutil.which('pg_dump')
    if found:
        return found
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
    for root in (r'C:\Program Files\PostgreSQL',
                 r'C:\Program Files (x86)\PostgreSQL'):
        if os.path.isdir(root):
            for ver in sorted(os.listdir(root), reverse=True):
                p = os.path.join(root, ver, 'bin', 'pg_dump.exe')
                if os.path.isfile(p):
                    return p
    return 'pg_dump'


def _find_pid_by_port(port):
    """用 netstat 找出監聽該 port 的 PID。"""
    try:
        r = subprocess.run(['netstat', '-ano'], capture_output=True, text=True)
        for line in r.stdout.splitlines():
            if f':{port} ' in line and 'LISTENING' in line:
                return int(line.split()[-1])
    except Exception:
        pass
    return None


def _kill_tree(pid):
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(pid)], capture_output=True)


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('admin.html',
        backend_port=BACKEND_PORT,
        frontend_port=FRONTEND_PORT,
        web_admin_port=WEB_ADMIN_PORT)


@app.route('/api/status')
def status():
    result = {}
    for svc, port in [('backend', BACKEND_PORT), ('frontend', FRONTEND_PORT)]:
        local  = procs[svc] is not None and procs[svc].poll() is None
        alive  = local or _port_open(port)
        result[svc] = {
            'alive':  alive,
            'http':   _http_ok(port) if alive else False,
            'source': 'local' if local else ('external' if alive else 'none'),
        }
    return jsonify(result)


@app.route('/api/start', methods=['POST'])
def start():
    service = (request.json or {}).get('service')
    if service not in ('backend', 'frontend'):
        return jsonify({'error': 'invalid service'}), 400
    if procs[service] and procs[service].poll() is None:
        return jsonify({'ok': True, 'msg': 'already running'})

    with _hist_lock:
        log_hist[service].clear()

    if service == 'backend':
        cmd = [VENV_PYTHON, '-m', 'uvicorn', 'main:app',
               f'--port={BACKEND_PORT}', '--reload']
        cwd = os.path.join(BASE_DIR, 'backend')
        shell = False
    else:
        cmd = ['npm', 'run', 'dev']
        cwd = os.path.join(BASE_DIR, 'frontend')
        shell = True

    try:
        proc = subprocess.Popen(
            cmd, cwd=cwd,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            shell=shell,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        procs[service] = proc
        threading.Thread(target=_stream_proc, args=(proc, service), daemon=True).start()
        _push_log(service, f'▶ {service} 已啟動 (pid {proc.pid})')
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/stop', methods=['POST'])
def stop():
    service = (request.json or {}).get('service')
    if service not in ('backend', 'frontend'):
        return jsonify({'error': 'invalid service'}), 400

    port = BACKEND_PORT if service == 'backend' else FRONTEND_PORT

    if procs[service] and procs[service].poll() is None:
        _kill_tree(procs[service].pid)
        procs[service] = None
        _push_log(service, f'■ {service} 已停止')
        return jsonify({'ok': True})

    pid = _find_pid_by_port(port)
    if pid:
        _kill_tree(pid)
        procs[service] = None
        _push_log(service, f'■ {service} 已停止 (port {port}, pid {pid})')
        return jsonify({'ok': True})

    return jsonify({'ok': True, 'msg': 'not running'})


@app.route('/api/logs/<service>')
def logs_sse(service):
    if service not in ('backend', 'frontend'):
        return jsonify({'error': 'invalid'}), 400

    port = BACKEND_PORT if service == 'backend' else FRONTEND_PORT

    def generate():
        # 若是外部進程，先推一條提示
        local = procs[service] is not None and procs[service].poll() is None
        if not local and _port_open(port):
            ts = datetime.datetime.now().strftime('%H:%M:%S')
            note = {'ts': ts, 'msg': f'[由 Launcher 啟動，無法串流 log，狀態監視正常]'}
            yield f"data: {json.dumps(note, ensure_ascii=False)}\n\n"

        with _hist_lock:
            history = list(log_hist[service])
        for entry in history:
            yield f"data: {json.dumps(entry, ensure_ascii=False)}\n\n"

        q = log_qs[service]
        while True:
            try:
                entry = q.get(timeout=15)
                yield f"data: {json.dumps(entry, ensure_ascii=False)}\n\n"
            except queue.Empty:
                yield "data: {\"ping\":true}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'}
    )


@app.route('/api/backup', methods=['POST'])
def backup():
    try:
        parsed = urlparse(DATABASE_URL)
        db_user = parsed.username or 'postgres'
        db_pass = parsed.password or ''
        db_host = parsed.hostname or 'localhost'
        db_port = str(parsed.port or 5432)
        db_name = parsed.path.lstrip('/')

        backup_dir = os.path.join(BASE_DIR, 'backups')
        os.makedirs(backup_dir, exist_ok=True)
        ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        out_file = os.path.join(backup_dir, f'{db_name}_{ts}.backup')

        pg_dump = shutil.which('pg_dump') or _find_pg_dump()
        if not os.path.isfile(pg_dump) and pg_dump == 'pg_dump':
            return jsonify({'error': '找不到 pg_dump，請確認 PostgreSQL 已安裝'}), 500

        env = os.environ.copy()
        env['PGPASSWORD'] = db_pass
        result = subprocess.run(
            [pg_dump, '-Fc', '-h', db_host, '-p', db_port, '-U', db_user, db_name, '-f', out_file],
            env=env, capture_output=True, text=True, timeout=120
        )
        if result.returncode == 0:
            size = os.path.getsize(out_file)
            return jsonify({'ok': True, 'file': out_file,
                            'size': f'{size/1024:.1f} KB', 'ts': ts})
        return jsonify({'error': result.stderr or '備份失敗'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ── Service management (NSSM) ─────────────────────────────────────────────────

def _nssm():
    local = os.path.join(BASE_DIR, 'tools', 'nssm.exe')
    if os.path.exists(local):
        return local
    return shutil.which('nssm')


def _svc_name(service):
    return 'StoreManager_Backend' if service == 'backend' else 'StoreManager_Frontend'


def _install_svc(service):
    nssm = _nssm()
    name = _svc_name(service)
    log_dir = os.path.join(BASE_DIR, 'logs')
    os.makedirs(log_dir, exist_ok=True)

    if service == 'backend':
        exe  = VENV_PYTHON
        args = f'-m uvicorn main:app --port {BACKEND_PORT}'
        cwd  = os.path.join(BASE_DIR, 'backend')
    else:
        npm  = shutil.which('npm') or 'npm'
        exe  = npm
        args = 'run dev'
        cwd  = os.path.join(BASE_DIR, 'frontend')

    if not nssm:
        return {'error': '找不到 nssm.exe\n請下載至 tools\\nssm.exe\nhttps://nssm.cc/download'}

    cmds = [
        [nssm, 'install',  name, exe, args],
        [nssm, 'set', name, 'AppDirectory', cwd],
        [nssm, 'set', name, 'AppStdout',
         os.path.join(log_dir, f'{service}.log')],
        [nssm, 'set', name, 'AppStderr',
         os.path.join(log_dir, f'{service}_err.log')],
        [nssm, 'set', name, 'Start', 'SERVICE_AUTO_START'],
    ]
    for cmd in cmds:
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 and 'already' not in (r.stderr + r.stdout).lower():
            return {'error': r.stderr or r.stdout or '安裝失敗'}
    return {'ok': True, 'msg': f'服務 {name} 安裝完成 (自動啟動)'}


def _remove_svc(service):
    nssm = _nssm()
    name = _svc_name(service)
    if not nssm:
        # fallback: sc.exe
        subprocess.run(['sc', 'stop',   name], capture_output=True)
        r = subprocess.run(['sc', 'delete', name], capture_output=True, text=True)
        if r.returncode == 0:
            return {'ok': True, 'msg': f'服務 {name} 已移除 (sc.exe)'}
        return {'error': '找不到 nssm.exe 且 sc delete 失敗，請手動移除'}

    subprocess.run([nssm, 'stop',   name], capture_output=True)
    r = subprocess.run([nssm, 'remove', name, 'confirm'], capture_output=True, text=True)
    if r.returncode == 0:
        return {'ok': True, 'msg': f'服務 {name} 已移除'}
    return {'error': r.stderr or r.stdout or '移除失敗'}


@app.route('/api/service/install', methods=['POST'])
def install_service():
    service = (request.json or {}).get('service', 'backend')
    try:
        return jsonify(_install_svc(service))
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/service/remove', methods=['POST'])
def remove_service():
    service = (request.json or {}).get('service', 'backend')
    try:
        return jsonify(_remove_svc(service))
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ── Entry ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    port = int(WEB_ADMIN_PORT)
    print(f'Web Admin 啟動中 → http://localhost:{port}')
    app.run(host='0.0.0.0', port=port, threaded=True, use_reloader=False)
