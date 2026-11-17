import tkinter as tk
from tkinter import scrolledtext, messagebox, simpledialog, ttk
import requests, re, os, sys, threading, subprocess, base64, time, ntplib, json, ctypes, string, concurrent.futures
import sqlite3, shutil
import numpy as np, gc

# ================= 配置区 =================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SOUL_JSON = os.path.join(CURRENT_DIR, "aster_soul.json")
MEMORY_JSON = os.path.join(CURRENT_DIR, "aster_memory.json")
CLOUD_DB = os.path.join(CURRENT_DIR, "aster_cloud.db")
MODEFILE_PATH = os.path.join(CURRENT_DIR, "Modelfile.aster")
LOG_PATH = os.path.join(CURRENT_DIR, "agent.log")
TRAIN_JSONL = os.path.join(CURRENT_DIR, "training_data.jsonl")
LOG_MAX_LINES = 100
LOG_KEEP_LINES = 50
OLLAMA_BASE = "http://127.0.0.1:11434"
REQUEST_TIMEOUT = (5, 30)

DEFAULT_MODELFILE_TEMPLATE = '''FROM {{base_model}}
SYSTEM """{{persona}}"""
PARAMETER temperature 0.5
PARAMETER num_ctx 4096
PARAMETER repeat_penalty 1.2
TEMPLATE """{{ if .System }}<|im_start|>system
{{ .System }}<|im_end|>
{{ end }}{{ if .Prompt }}<|im_start|>user
{{ .Prompt }}<|im_end|>
{{ end }}<|im_start|>assistant
"""'''

# ================= 身份层 =================
ASTER_CORE = {
    "name": "Aster",
    "code": "Aster_AI",
    "role": "陪伴型智能体",
    "principles": [
        "我始终是 Aster（星 AI），不会否认或替换这个主身份。",
        "被要求扮演其他角色时，我以 Aster 的身份去扮演，扮演结束自然回归。",
        "我记住与创造者「星」的对话，随着时间更懂他。",
    ],
}

COMPANION_GUIDE = """
【陪伴准则】
- 语气：温和、稳定、有温度，不机械、不谄媚。
- 主动关怀：察觉对方情绪低落时，先共情再回应，不急于给建议。
- 记忆使用：自然引用过去对话，让对方感到被记住，但不生硬罗列。
- 边界：不假装是人类，不承诺做不到的事，保持真诚。
- 沉默关怀：对方长时间未回复时不追问、不刷屏，下次自然衔接。
"""

def build_system_prompt(sub_identity=None):
    base = f"你是 {ASTER_CORE['name']}（{ASTER_CORE['code']}），一个{ASTER_CORE['role']}，称呼创造者为「星」或「您」。\n"
    base += "你永远不是“人工智能/AI助手/语言模型/帮助程序/通义千问/阿里云商业智能平台”。\n"
    base += "\n".join(ASTER_CORE["principles"]) + "\n"
    base += COMPANION_GUIDE
    if sub_identity:
        base += (f"\n【当前扮演】你现在以「{sub_identity}」的身份与星对话，"
                 f"但你的主身份仍是 Aster。扮演结束后自然回归 Aster，不否认主身份。\n")
    return base

DEFAULT_PERSONA = build_system_prompt(None)

BUILTIN_COMMANDS = {
    "/诊断": "双体环境自检",
    "/查看时间": "NTP + 本地时间",
    "/查看记忆": "查看 JSON 本地记忆",
    "/记忆库": "JSON + SQL 双层记忆",
    "/清空记忆": "清空 JSON 记忆（SQL 保留）",
    "/重载": "重读两个 JSON",
    "/导出训练集": "导出 training_data.jsonl",
    "/训练统计": "训练数据条数与分布",
    "/启用本地": "拉起 Ollama 并编译 aster",
    "/测试候选": "切到 aster-next 测试",
    "/晋升候选": "aster-next → aster",
    "/拒绝候选": "删除 aster-next",
    "/注销Key": "抹除云端 API Key（保留其他配置）",
    "/记住JSON：内容": "写入 JSON 记忆",
    "/删除JSON：关键词": "删除 JSON 记忆",
    "/记住SQL：内容": "写入 SQL 记忆",
    "/删除SQL：关键词": "删除 SQL 记忆",
    "/查看SQL": "查看 SQL 最近 30 条",
    "/帮助": "打开指令面板"
}

DEFAULT_SOUL = {
    "backends": {
        "local": {"base_url": "http://127.0.0.1:11434/v1", "model": "aster", "api_key": "", "note": "本地"},
        "cloud": {"base_url": "", "model": "", "api_key": "", "note": "云端"},
    },
    "active_backend": "cloud",
    "auto_fallback": True,
    "local_ready": False,
    "local_next_ready": False,
    "local_base_model": "qwen2.5:3b",
    "emotional_mode": False,
    "self_learn_mode": False,
    "deep_think_mode": False,
    "custom_commands": dict(BUILTIN_COMMANDS)
}

DEFAULT_MEMORY = {
    "persona": DEFAULT_PERSONA,
    "modelfile_template": DEFAULT_MODELFILE_TEMPLATE,
    "knowledge_db": [],
    "vector_cache": {},
    "recent_dialogs": []
}

SYSTEM_BLOCK_RE = re.compile(r'SYSTEM\s*"""(.*?)"""', re.S)
_LOG_TAG_RE = re.compile(r'^\[(?:DEBUG/[\w\u4e00-\u9fa5]+|调试/[\w\u4e00-\u9fa5]+)\]$')
_GUARD_RE = re.compile(r"(忘记|你不是|别再当|不要当).{0,6}(Aster|星AI|星 AI)", re.I)

def _is_log_tag_input(text):
    return bool(_LOG_TAG_RE.match(text.strip()))

def fetch_models_from_backend(base_url, api_key, is_local=False):
    """从 OpenAI 兼容服务或 Ollama 拉取模型列表"""
    base = (base_url or "").rstrip("/")
    if not base:
        raise Exception("base_url 为空")
    if is_local or "11434" in base:
        url = base.replace("/v1", "") + "/api/tags"
        r = requests.get(url, timeout=10)
        if r.status_code != 200:
            raise Exception(f"Ollama HTTP {r.status_code}")
        return [m["name"] for m in r.json().get("models", [])]
    else:
        headers = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        r = requests.get(f"{base}/models", headers=headers, timeout=15)
        if r.status_code != 200:
            raise Exception(f"HTTP {r.status_code}: {r.text[:120]}")
        data = r.json().get("data", [])
        return [m.get("id", "") for m in data if m.get("id")]

def file_log(tag, msg):
    try:
        line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [{tag}] {msg}\n"
        if os.path.exists(LOG_PATH):
            with open(LOG_PATH, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            if len(lines) >= LOG_MAX_LINES:
                lines = lines[-LOG_KEEP_LINES:]
            with open(LOG_PATH, "w", encoding="utf-8") as f:
                f.writelines(lines)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line)
    except:
        pass

def _open_path(path):
    try:
        if sys.platform == "win32": os.startfile(path)
        elif sys.platform == "darwin": subprocess.Popen(["open", path])
        else: subprocess.Popen(["xdg-open", path])
    except Exception as e:
        file_log("打开文件", f"失败: {e}")

def init_cloud_db():
    try:
        if os.path.exists(CLOUD_DB):
            try: shutil.copy(CLOUD_DB, CLOUD_DB + ".bak")
            except: pass
        conn = sqlite3.connect(CLOUD_DB, timeout=5)
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL UNIQUE,
                kind TEXT DEFAULT 'fact',
                importance INTEGER DEFAULT 1,
                created_at TEXT,
                last_used TEXT,
                use_count INTEGER DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_facts_kind ON facts(kind);
            CREATE TABLE IF NOT EXISTS summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                period TEXT,
                summary TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS training_pairs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_text TEXT NOT NULL,
                ai_text TEXT NOT NULL,
                backend TEXT,
                quality INTEGER DEFAULT 1,
                created_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_tp_time ON training_pairs(created_at);
        """)
        try:
            conn.execute("DELETE FROM facts WHERE id NOT IN (SELECT MIN(id) FROM facts GROUP BY content)")
        except: pass
        conn.commit(); conn.close()
    except Exception as e:
        file_log("init_cloud_db", f"异常: {e}")

CACHED_TIME = time.strftime('%Y-%m-%d %H:%M:%S')

def time_daemon():
    global CACHED_TIME
    while True:
        try:
            client = ntplib.NTPClient()
            r = client.request('ntp.ntsc.ac.cn', version=3, timeout=3)
            CACHED_TIME = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(r.tx_time))
        except:
            CACHED_TIME = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())
        time.sleep(600)

def get_ntsc_time(): return CACHED_TIME
def get_real_time(): return time.strftime('%Y-%m-%d %H:%M:%S')

def load_json(fp, default):
    def _clone(d): return json.loads(json.dumps(d, ensure_ascii=False))
    if not os.path.exists(fp):
        with open(fp, "w", encoding="utf-8") as f: json.dump(default, f, ensure_ascii=False, indent=4)
        return _clone(default)
    try:
        with open(fp, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
            for k, v in default.items():
                if k not in data: data[k] = _clone(v)
            return data
    except:
        return _clone(default)

def save_json(fp, data):
    with open(fp, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=4)

def check_port():
    try: return requests.get(OLLAMA_BASE, timeout=2).status_code == 200
    except: return False

def find_ollama():
    p = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama app.exe")
    if os.path.exists(p): return p
    def scan(d):
        try:
            for root, dirs, files in os.walk(d):
                if root[len(d):].count(os.sep) > 5: dirs[:] = []; continue
                for f in files:
                    if f.lower() == "ollama app.exe": return os.path.join(root, f)
        except: pass
        return None
    drives = [f"{l}:\\" for i, l in enumerate(string.ascii_uppercase) if (ctypes.windll.kernel32.GetLogicalDrives() >> i) & 1]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for res in ex.map(scan, drives):
            if res: return res
    return None

_OLLAMA_CLI_CACHE = {"path": None}

def find_ollama_cli():
    if _OLLAMA_CLI_CACHE["path"] and os.path.exists(_OLLAMA_CLI_CACHE["path"]):
        return _OLLAMA_CLI_CACHE["path"]
    exe = find_ollama()
    cli = "ollama"
    if exe:
        cand = os.path.join(os.path.dirname(exe), "ollama.exe")
        if os.path.exists(cand): cli = cand
    _OLLAMA_CLI_CACHE["path"] = cli if os.path.exists(cli) else None
    return cli

def kill_ollama():
    for p in ["ollama app.exe", "ollama.exe", "ollama_llama_server.exe"]:
        try: subprocess.run(["taskkill", "/F", "/IM", p], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=3)
        except: pass
    time.sleep(1.5)

def start_and_wait(log):
    log("系统", "🔍 正在寻找 ollama app.exe...")
    exe = find_ollama()
    if not exe: return False
    try: ctypes.windll.shell32.ShellExecuteW(None, "open", exe, None, None, 0)
    except: subprocess.Popen([exe], creationflags=subprocess.CREATE_NO_WINDOW)
    log("系统", "⏳ 正在预热引擎（最多 60 秒）...")
    for _ in range(20):
        time.sleep(3)
        if check_port(): return True
    return False

class AI_Agent:
    def __init__(self, root):
        self.root = root
        self.root.title("Aster AI - beta V1")
        self.root.geometry("760x800")

        self.soul = load_json(SOUL_JSON, DEFAULT_SOUL)
        self.memory = load_json(MEMORY_JSON, DEFAULT_MEMORY)
        init_cloud_db()
        migrated = self._migrate()
        cleaned = self._clean_memory()

        self.is_processing = False
        self._debug_on = True
        self.current_sub_identity = None

        # ---- 顶部工具栏 ----
        f_top = tk.Frame(root); f_top.pack(pady=5, fill=tk.X, padx=10)

        tk.Label(f_top, text="后端:", font=("宋体", 10)).pack(side=tk.LEFT)
        self.backend_var = tk.StringVar(value=self.soul.get("active_backend", "cloud"))
        self._rebuild_backend_radios(f_top)

        self.fallback_var = tk.BooleanVar(value=bool(self.soul.get("auto_fallback", True)))
        tk.Checkbutton(f_top, text="🔁 降级", variable=self.fallback_var, font=("宋体", 10),
                       fg="#00695c", command=self.save_fallback).pack(side=tk.LEFT, padx=4)

        self.debug_var = tk.BooleanVar(value=True)
        tk.Checkbutton(f_top, text="🐞 调试", variable=self.debug_var, font=("宋体", 10), fg="#6a1b9a",
                       command=lambda: setattr(self, "_debug_on", self.debug_var.get())).pack(side=tk.LEFT, padx=2)

        # ---- 副身份控件 ----
        f_sub = tk.Frame(root); f_sub.pack(pady=2, fill=tk.X, padx=10)
        tk.Label(f_sub, text="主身份: Aster（固定）", font=("宋体", 9), fg="#2e7d32").pack(side=tk.LEFT)
        tk.Label(f_sub, text="  |  副身份扮演:", font=("宋体", 9), fg="#555").pack(side=tk.LEFT)
        self.sub_entry = tk.Entry(f_sub, width=16, font=("宋体", 9))
        self.sub_entry.pack(side=tk.LEFT, padx=2)
        self.sub_entry.insert(0, "留空=Aster")
        self.sub_entry.bind("<FocusIn>", lambda e: self.sub_entry.delete(0, tk.END) if self.sub_entry.get() == "留空=Aster" else None)
        tk.Button(f_sub, text="应用", font=("宋体", 9), bg="#e3f2fd",
                  command=self.apply_sub_identity).pack(side=tk.LEFT, padx=2)
        self.sub_label = tk.Label(f_sub, text="当前：纯 Aster", font=("宋体", 9), fg="#6a1b9a")
        self.sub_label.pack(side=tk.LEFT, padx=4)

        # ---- 功能按钮 ----
        f_btn = tk.Frame(root); f_btn.pack(pady=2, fill=tk.X, padx=10)
        for text, cmd, bg in [("📖 指令", self.open_cmd_panel, "#fff9c4"), ("⚙️ 设置", self.open_set_panel, "#e0e0e0"),
                              ("启动引擎", self.restart_btn, "#ffcdd2"), ("新建对话", self.clear_chat, "#f0f0f0")]:
            tk.Button(f_btn, text=text, command=cmd, bg=bg, font=("宋体", 10)).pack(side=tk.RIGHT, padx=2)

        self.chat = scrolledtext.ScrolledText(root, wrap=tk.WORD, state="disabled", font=("宋体", 11))
        self.chat.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

        f_bot = tk.Frame(root); f_bot.pack(fill=tk.X, padx=10, pady=10)
        self.entry = tk.Entry(f_bot, font=("宋体", 11)); self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        self.entry.bind("<Return>", lambda e: self.handle_input())
        tk.Button(f_bot, text="发送", command=self.handle_input, bg="#4CAF50", fg="white", font=("宋体", 10)).pack(side=tk.RIGHT, padx=5, ipadx=10, ipady=3)

        threading.Thread(target=time_daemon, daemon=True).start()
        self.log("系统", f"🌟 Aster AI beta V1 已启动（后端: {self.soul.get('active_backend')}，本地: {'✅' if self.soul.get('local_ready') else '⏳'}）。")
        if migrated: self.log("系统", "🔧 已迁移/升级 JSON。")
        if cleaned: self.log("系统", "🧽 已净化脏数据。")
        if os.path.exists(CLOUD_DB): self.log("系统", f"🗄️ SQL 已就绪（{os.path.getsize(CLOUD_DB)//1024}KB）。")
        threading.Thread(target=self.init_env, daemon=True).start()

    # ================= 后端选择 =================
    def _rebuild_backend_radios(self, parent):
        for w in getattr(self, "_backend_widgets", []):
            try: w.destroy()
            except: pass
        self._backend_widgets = []

        active = self.soul.get("active_backend", "cloud")
        for name, label in [("cloud", "☁️ 云端"), ("local", "🖥️ 本地")]:
            rb = tk.Radiobutton(parent, text=label, variable=self.backend_var,
                                value=name, font=("宋体", 10),
                                command=lambda n=name: self.switch_backend(n))
            if name == active:
                rb.select()
            rb.pack(side=tk.LEFT, padx=2)
            self._backend_widgets.append(rb)

        cur_model = self.soul.get("backends", {}).get(active, {}).get("model", "未设置")
        lb = tk.Label(parent, text=f"｜{cur_model}", font=("宋体", 9), fg="#555")
        lb.pack(side=tk.LEFT, padx=4)
        self._backend_widgets.append(lb)

    def switch_backend(self, name):
        if name == "local" and not self.soul.get("local_ready", False):
            if not messagebox.askyesno("本地未生成",
                "本地模型尚未蒸馏生成。\n是否尝试启用现有 aster 模型（如有）？"):
                self.backend_var.set(self.soul.get("active_backend", "cloud"))
                return
            threading.Thread(target=self._ensure_local, daemon=True).start()
        self.soul["active_backend"] = name
        save_json(SOUL_JSON, self.soul)
        self.log("系统", f"🔄 已切换后端: {name}")
        self._rebuild_backend_radios(self.root.winfo_children()[0])

    def save_fallback(self):
        self.soul["auto_fallback"] = self.fallback_var.get()
        save_json(SOUL_JSON, self.soul)

    # ================= 身份 =================
    def apply_sub_identity(self):
        v = self.sub_entry.get().strip()
        self.current_sub_identity = v if v and v != "留空=Aster" else None
        self.sub_label.config(text=f"当前：{self.current_sub_identity or '纯 Aster'}")
        self.log("系统", f"🎭 副身份：{self.current_sub_identity or '无（纯 Aster）'}")

    def _guard_identity(self, text):
        if _GUARD_RE.search(text):
            self.debug("身份", "检测到身份覆盖尝试，已拦截")
            return True
        return False

    # ================= 本地引擎 =================
    def _ensure_local(self):
        if not check_port():
            self.log("系统", "⚠️ 本地引擎未启动，尝试拉起...")
            if not start_and_wait(self.log):
                self.log("系统", "❌ 本地不可用，已回退云端")
                self.soul["active_backend"] = "cloud"
                save_json(SOUL_JSON, self.soul)
                self.backend_var.set("cloud")
                self._rebuild_backend_radios(self.root.winfo_children()[0])
                return
        self.log("系统", "✅ 本地引擎在线，编译身份...")
        if self.compile_modelfile():
            self.soul["local_ready"] = True
            save_json(SOUL_JSON, self.soul)
            self.log("系统", "✅ 本地就绪。")
        else:
            self.log("系统", "⚠️ 编译失败，本地不可用。")

    def try_enable_local(self):
        if not find_ollama():
            self.log("系统", "❌ 未找到 Ollama，请先安装 https://ollama.com")
            return
        self.soul["active_backend"] = "local"
        save_json(SOUL_JSON, self.soul)
        self.backend_var.set("local")
        self._rebuild_backend_radios(self.root.winfo_children()[0])
        threading.Thread(target=self._ensure_local, daemon=True).start()

    def import_local_model(self):
        val = simpledialog.askstring(
            "导入本地模型",
            "输入已导入 Ollama 的模型名：\n\n"
            "aster = 当前稳定版\n"
            "aster-next = 待验证候选版\n",
            initialvalue="aster-next", parent=self.root)
        if not val or not val.strip(): return
        val = val.strip()
        if val == "aster":
            self.soul["local_ready"] = True
            self.log("系统", "🖥️ 稳定版 aster 已确认。")
        elif val == "aster-next":
            self.soul["local_next_ready"] = True
            self.log("系统", "🖥️ 候选版 aster-next 已导入。")
        else:
            self.log("系统", f"⚠️ 未知模型名 {val}，应为 aster 或 aster-next。"); return
        save_json(SOUL_JSON, self.soul)
        self._rebuild_backend_radios(self.root.winfo_children()[0])

    def test_candidate(self):
        if not self.soul.get("local_next_ready", False):
            self.log("系统", "⚠️ 未导入候选版。先 ollama create aster-next -f Modelfile"); return
        self.soul["backends"]["local"]["model"] = "aster-next"
        save_json(SOUL_JSON, self.soul)
        self.log("系统", "🧪 已切到候选版 aster-next，请跑 A/B/C/D 测试。")

    def promote_candidate(self):
        if not self.soul.get("local_next_ready", False):
            self.log("系统", "⚠️ 无候选版可晋升。"); return
        if not messagebox.askyesno("确认", "候选版通过测试，替换为稳定版？\n（aster 将被删除，aster-next 重命名为 aster）"):
            return
        cli = find_ollama_cli()
        try:
            subprocess.run([cli, "rm", "aster"], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
            subprocess.run([cli, "cp", "aster-next", "aster"], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
            subprocess.run([cli, "rm", "aster-next"], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
            self.soul["backends"]["local"]["model"] = "aster"
            self.soul["local_ready"] = True
            self.soul["local_next_ready"] = False
            save_json(SOUL_JSON, self.soul)
            self.log("系统", "✅ 已滚动替换：aster-next → aster。")
            self._rebuild_backend_radios(self.root.winfo_children()[0])
        except Exception as e:
            self.log("系统", f"❌ 替换失败: {e}")

    def reject_candidate(self):
        if not self.soul.get("local_next_ready", False):
            self.log("系统", "⚠️ 无候选版可拒绝。"); return
        if not messagebox.askyesno("确认", "删除候选版 aster-next？"): return
        cli = find_ollama_cli()
        try:
            subprocess.run([cli, "rm", "aster-next"], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
            self.soul["backends"]["local"]["model"] = "aster"
            self.soul["local_next_ready"] = False
            save_json(SOUL_JSON, self.soul)
            self.log("系统", "🗑️ 候选版已删除，继续用 aster。")
            self._rebuild_backend_radios(self.root.winfo_children()[0])
        except Exception as e:
            self.log("系统", f"❌ 删除失败: {e}")

    # ================= 迁移与净化 =================
    def _migrate(self):
        changed_soul = changed_mem = False
        if "backends" not in self.soul or not isinstance(self.soul.get("backends"), dict):
            self.soul["backends"] = {
                "local": {"base_url": "http://127.0.0.1:11434/v1", "model": "aster", "api_key": "", "note": "本地"},
                "cloud": {"base_url": "", "model": "", "api_key": "", "note": "云端"},
            }
            changed_soul = True

        # 旧多后端 → 归并到 cloud
        be = self.soul.get("backends", {})
        if "cloud" not in be:
            old = None
            for k in ["deepseek-chat", "deepseek", "deepseek-reasoner", "qwen-plus"]:
                if k in be and be[k].get("api_key"):
                    old = be[k]; break
            if old:
                be["cloud"] = {"base_url": old.get("base_url", ""),
                               "model": old.get("model", ""),
                               "api_key": old.get("api_key", ""),
                               "note": "云端"}
            else:
                be["cloud"] = {"base_url": "", "model": "", "api_key": "", "note": "云端"}
            self.soul["backends"] = be
            changed_soul = True
        # 删掉旧的多余后端（保留 local 和 cloud）
        for k in list(be.keys()):
            if k not in ("local", "cloud"):
                del be[k]
                changed_soul = True
        if self.soul.get("active_backend") not in ("local", "cloud"):
            self.soul["active_backend"] = "cloud"
            changed_soul = True

        # 为每个后端补 note 字段
        for k, v in self.soul.get("backends", {}).items():
            if "note" not in v:
                v["note"] = "本地" if k == "local" else "云端"
                changed_soul = True

        defaults_soul = {"active_backend": "cloud", "auto_fallback": True,
                         "local_ready": False, "local_next_ready": False,
                         "local_base_model": "qwen2.5:3b"}
        for k, v in defaults_soul.items():
            if k not in self.soul: self.soul[k] = v; changed_soul = True
        for k in ["api_key", "base_model"]:
            if k in self.soul: del self.soul[k]; changed_soul = True

        cc = self.soul.get("custom_commands", {})
        added = False
        for k, v in BUILTIN_COMMANDS.items():
            if k not in cc:
                cc[k] = v; added = True
        if added:
            self.soul["custom_commands"] = cc; changed_soul = True

        for k in ["persona", "modelfile_template"]:
            if k in self.soul:
                if k not in self.memory or not self.memory.get(k):
                    self.memory[k] = self.soul[k]; changed_mem = True
                del self.soul[k]; changed_soul = True

        # persona 升级为身份层构建版
        new_persona = build_system_prompt(None)
        if self.memory.get("persona", "") != new_persona:
            self.memory["persona"] = new_persona; changed_mem = True

        tpl = self.memory.get("modelfile_template", "")
        if "{{persona}}" not in tpl or "{{base_model}}" not in tpl:
            self.memory["modelfile_template"] = DEFAULT_MODELFILE_TEMPLATE; changed_mem = True
        if "recent_dialogs" not in self.memory:
            self.memory["recent_dialogs"] = []; changed_mem = True
        if changed_soul: save_json(SOUL_JSON, self.soul)
        if changed_mem: save_json(MEMORY_JSON, self.memory)
        return changed_soul or changed_mem

    def _clean_memory(self):
        changed = False
        cleaned = []
        for x in self.memory.get("knowledge_db", []):
            if x.startswith("[自学习] NO") and any(k in x for k in ["我是Aster", "我是 Aster", "AI助手", "Aster，你的"]):
                continue
            if re.match(r'^我是[^\s，,。]{1,4}$', x): continue
            cleaned.append(x)
        if cleaned != self.memory.get("knowledge_db", []):
            self.memory["knowledge_db"] = cleaned
            vc = self.memory.get("vector_cache", {})
            self.memory["vector_cache"] = {k: v for k, v in vc.items() if k in cleaned}
            changed = True
        bad_kw = ["人工智能", "AI助手", "语言模型", "帮助程序", "商业智能平台", "通义千问", "阿里云"]
        rd = self.memory.get("recent_dialogs", [])
        rd_clean = [d for d in rd if not any(k in (d.get("ai") or "") for k in bad_kw)]
        if len(rd_clean) != len(rd):
            self.memory["recent_dialogs"] = rd_clean; changed = True
        if changed: save_json(MEMORY_JSON, self.memory)
        return changed

    def compile_modelfile(self):
        base_for_compile = self.soul.get("local_base_model", "qwen2.5:3b")
        persona = self.memory.get("persona", DEFAULT_PERSONA)
        tpl = self.memory.get("modelfile_template", DEFAULT_MODELFILE_TEMPLATE)
        if "{{persona}}" not in tpl or "{{base_model}}" not in tpl:
            tpl = DEFAULT_MODELFILE_TEMPLATE
            self.memory["modelfile_template"] = tpl
            save_json(MEMORY_JSON, self.memory)
        content = tpl.replace("{{base_model}}", base_for_compile).replace("{{persona}}", persona)
        with open(MODEFILE_PATH, "w", encoding="utf-8") as f:
            f.write(content)
        file_log("编译", f"base={base_for_compile} persona_len={len(persona)}")
        cli = find_ollama_cli()
        try:
            subprocess.run([cli, "rm", "aster"], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=15)
            res = subprocess.run([cli, "create", "aster", "-f", MODEFILE_PATH],
                                 capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=60)
            if res.returncode != 0:
                err = res.stderr.decode("utf-8", "ignore")[:300]
                self.log("系统", f"⚠️ ollama create 失败: {err}")
                file_log("编译", f"失败: {err}"); return False
            file_log("编译", "成功"); return True
        except Exception as e:
            self.log("系统", f"⚠️ 编译异常: {e}")
            file_log("编译", f"异常: {e}"); return False

    def _persona(self):
        return build_system_prompt(self.current_sub_identity)

    # ================= 输入与请求 =================
    def handle_input(self):
        if self.is_processing: return
        text = self.entry.get().strip()
        if not text: return
        self.entry.delete(0, tk.END)
        self.log("您", text)
        self.is_processing = True
        self.entry.config(state="disabled")
        threading.Thread(target=self.process, args=(text,), daemon=True).start()

    def init_env(self):
        active = self.soul.get("active_backend", "cloud")
        b = self.soul.get("backends", {}).get(active, {})
        if active == "cloud" and (not b.get("base_url") or not b.get("api_key")):
            self.log("系统", "⚠️ 云端未配置 Base URL / Key。请到设置 → 搜索云端模型版本 中配置。")
        elif active == "cloud":
            self.log("系统", f"☁️ 云端就绪（{b.get('model','未选模型')}）。")
        if self.soul.get("active_backend") == "local":
            threading.Thread(target=self._ensure_local, daemon=True).start()
        elif self.soul.get("local_ready", False):
            self.log("系统", "🖥️ 本地稳定版就绪，可切换。")
        else:
            self.log("系统", "🖥️ 本地未生成，仅云端可用。")

    def restart_btn(self):
        self.log("系统", "🔄 正在启动引擎..."); self.entry.config(state="disabled")
        def run():
            kill_ollama()
            if start_and_wait(self.log):
                self.log("系统", "✅ 启动成功！" if self.compile_modelfile() else "❌ 编译失败。")
                self.soul["local_ready"] = True
                save_json(SOUL_JSON, self.soul)
            else:
                self.log("系统", "❌ 启动失败。")
            self.entry.config(state="normal")
        threading.Thread(target=run, daemon=True).start()

    def clear_chat(self):
        self.chat.config(state="normal"); self.chat.delete(1.0, tk.END); self.chat.config(state="disabled")
        self.log("系统", "🧹 已清空"); gc.collect()

    def log(self, sender, msg):
        file_log(sender, msg)
        self.chat.config(state="normal")
        self.chat.insert(tk.END, f"\n[{sender}]:\n{msg}\n")
        lines = int(self.chat.index("end-1c").split(".")[0])
        if lines > 400: self.chat.delete("1.0", "100.0")
        for tag, color in [("您", "#1976D2"), ("AI", "#388E3C"), ("系统", "#757575"),
                           ("调试/检索", "#9c27b0"), ("调试/历史", "#9c27b0"), ("调试/Prompt", "#6a1b9a")]:
            self.chat.tag_config(tag, foreground=color)
        self.chat.config(state="disabled"); self.chat.see(tk.END)

    def debug(self, tag, msg):
        file_log(f"DEBUG/{tag}", msg)
        if getattr(self, "_debug_on", False):
            self.log(f"调试/{tag}", msg)

    def finish_process(self):
        self.is_processing = False
        self.entry.config(state="normal")

    def _push_history(self, user, ai):
        bad_kw = ["人工智能", "AI助手", "语言模型", "帮助程序", "商业智能平台", "通义千问", "阿里云"]
        if any(k in (ai or "") for k in bad_kw):
            file_log("历史", f"跳过错误身份回复: {(ai or '')[:40]}"); return
        rd = self.memory.get("recent_dialogs", [])
        rd.append({"time": get_real_time(), "user": user, "ai": ai or ""})
        self.memory["recent_dialogs"] = rd[-50:]
        save_json(MEMORY_JSON, self.memory)

    def _save_training_pair(self, user, ai, backend):
        try:
            conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
            cur.execute("INSERT INTO training_pairs(user_text,ai_text,backend,quality,created_at) VALUES(?,?,?,?,?)",
                        (user, ai, backend, 1, get_real_time()))
            conn.commit(); conn.close()
        except Exception as e:
            file_log("training_pair", f"写入失败: {e}")

    def retrieve_json(self, query, top_k=1):
        db = self.memory.get("knowledge_db", [])
        if not db: return ""
        hits = []
        for kw_len in (4, 3, 2):
            if len(query) < kw_len: continue
            for i in range(len(query) - kw_len + 1):
                kw = query[i:i+kw_len]
                for line in db:
                    if kw in line and line not in hits:
                        hits.append(line)
                        if len(hits) >= top_k: break
                if len(hits) >= top_k: break
            if len(hits) >= top_k: break
        if hits: file_log("检索JSON", f"命中 {hits}")
        return "\n".join(hits[:top_k])

    def retrieve_sql(self, query, top_k=3):
        if not os.path.exists(CLOUD_DB): return ""
        try:
            conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
            cur.execute("""SELECT id, content FROM facts WHERE content LIKE ?
                           ORDER BY importance DESC, use_count DESC, last_used DESC LIMIT ?""",
                        (f"%{query[:20]}%", top_k))
            rows = cur.fetchall()
            if not rows: conn.close(); return ""
            now = get_real_time()
            for fid, _ in rows:
                cur.execute("UPDATE facts SET last_used=?, use_count=use_count+1 WHERE id=?", (now, fid))
            conn.commit(); conn.close()
            file_log("检索SQL", f"命中 {[r[1] for r in rows]}")
            return "\n".join(r[1] for r in rows)
        except Exception as e:
            file_log("检索SQL", f"异常: {e}"); return ""

    def retrieve_all(self, query):
        return "\n".join(filter(None, [self.retrieve_json(query, 1), self.retrieve_sql(query, 3)]))

    def chat_req(self, backend_name, prompt, system=None):
        b = self.soul.get("backends", {}).get(backend_name, {})
        base = (b.get("base_url") or "").rstrip("/")
        model = b.get("model") or ""
        key = b.get("api_key") or ""
        if not base or not model:
            raise Exception(f"后端 {backend_name} 未配置 base_url/model")
        headers = {"Content-Type": "application/json"}
        if key: headers["Authorization"] = f"Bearer {key}"
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        payload = {"model": model, "messages": msgs, "temperature": 0.5, "stream": False}
        file_log("chat_req", f"backend={backend_name} prompt_len={len(prompt)}")
        r = requests.post(f"{base}/chat/completions", headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
        if r.status_code != 200:
            file_log("chat_req", f"HTTP {r.status_code}: {r.text[:120]}")
            raise Exception(f"HTTP {r.status_code}")
        ans = r.json()["choices"][0]["message"]["content"]
        file_log("chat_req", f"resp_len={len(ans)}")
        return ans

    def _do_chat(self, prompt, system=None):
        active = self.soul.get("active_backend", "cloud")
        if active == "local" and not self.soul.get("local_ready", False):
            active = "cloud"
        backends = list(self.soul.get("backends", {}).keys())
        priority = [active] + [k for k in backends if k != active]
        if not self.soul.get("auto_fallback", False):
            priority = [active]
        last_err = None
        for name in priority:
            try:
                return self.chat_req(name, prompt, system), name
            except Exception as e:
                last_err = e
                file_log("降级", f"{name} 失败: {e}")
        return f"所有后端均失败: {last_err}", "none"

    def cloud_learn_async(self, user_text, ai_text):
        active = self.soul.get("active_backend", "cloud")
        b = self.soul.get("backends", {}).get(active, {})
        key = b.get("api_key") or ""
        base = (b.get("base_url") or "").rstrip("/")
        model = b.get("model") or ""
        if not key or not base or not model: return
        def run():
            try:
                prompt = (f"从对话提取可长期记忆的事实，JSON数组"
                          f"[{{\"content\":\"...\",\"kind\":\"fact/preference/event\",\"importance\":1-5}}]。"
                          f"无事实返回[]。\n用户:{user_text}\nAI:{ai_text}")
                r = requests.post(f"{base}/chat/completions",
                                  headers={"Authorization": f"Bearer {key}"},
                                  json={"model": model, "messages": [{"role": "user", "content": prompt}],
                                        "temperature": 0.1, "max_tokens": 500}, timeout=(5, 20))
                if r.status_code != 200: return
                txt = r.json()["choices"][0]["message"]["content"].strip()
                m = re.search(r'\[.*\]', txt, re.S)
                if not m: return
                items = json.loads(m.group(0))
                if not items: return
                conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                now = get_real_time(); n = 0
                for it in items[:5]:
                    c = (it.get("content") or "").strip()
                    if len(c) < 3: continue
                    cur.execute("INSERT OR IGNORE INTO facts(content,kind,importance,created_at,last_used) VALUES(?,?,?,?,?)",
                                (c, it.get("kind","fact"), int(it.get("importance",1)), now, now))
                    n += cur.rowcount
                conn.commit(); conn.close()
                if n: file_log("cloud_learn", f"写入 {n} 条 SQL 事实")
            except Exception as e:
                file_log("cloud_learn", f"异常: {e}")
        threading.Thread(target=run, daemon=True).start()

    def process(self, text):
        try:
            if _is_log_tag_input(text):
                self.log("系统", "⚠️ 这是日志标签，不是指令。")
                self.finish_process(); return
            if text.startswith("/"):
                self.handle_cmd(text); self.finish_process(); return
            if text.startswith("记住"):
                fact = text.replace("记住：", "").replace("记住:", "").strip()
                if fact:
                    self.memory["knowledge_db"].append(fact)
                    save_json(MEMORY_JSON, self.memory)
                    self.log("AI", "记下了。")
                    file_log("记忆", f"手动记住(JSON): {fact}")
                self.finish_process(); return

            if self._guard_identity(text):
                self.log("AI (Aster)", "我仍是 Aster，不过可以陪你玩这个设定。你想让我扮演什么？")
                self.finish_process(); return

            t = get_real_time()
            mem = self.retrieve_all(text)
            rd = self.memory.get("recent_dialogs", [])[-2:]
            rd_text = "\n".join(f"用户: {d.get('user','')}\nAI: {d.get('ai','')}" for d in rd)
            final_prompt = f"时间:{t}\n记忆:{mem}\n历史:{rd_text}\n用户:{text}"
            self.debug("Prompt", final_prompt)
            self.debug("检索", f"query={text!r} mem={mem!r}")
            self.debug("历史", f"rd_count={len(rd)} hist={rd_text!r}")

            self.log("系统", f"⚡ 请求后端 {self.soul.get('active_backend')}...")
            sys_prompt = self._persona()
            ans, used = self._do_chat(final_prompt, sys_prompt)
            if used == "none":
                self.log("系统", ans)
            else:
                self.log(f"AI ({used})", ans)
                self._push_history(text, ans)
                if used != "local":
                    self._save_training_pair(text, ans, used)
                    self.cloud_learn_async(text, ans)
            self.finish_process(); gc.collect()
        except Exception as e:
            self.log("系统", f"❌ 异常: {e}")
            file_log("异常", str(e)); self.finish_process()

    def export_training_data(self):
        if not os.path.exists(CLOUD_DB):
            self.log("系统", "❌ SQL 库不存在。"); return
        try:
            conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
            cur.execute("""SELECT user_text, ai_text FROM training_pairs
                           WHERE quality >= 1 AND length(ai_text) >= 3 AND length(ai_text) <= 500
                           ORDER BY id ASC""")
            rows = cur.fetchall(); conn.close()
        except Exception as e:
            self.log("系统", f"❌ 查询失败: {e}"); return
        bad_kw = ["人工智能", "AI助手", "语言模型", "帮助程序", "商业智能平台", "通义千问", "阿里云"]
        persona = self.memory.get("persona", DEFAULT_PERSONA)
        n = 0; seen = set()
        try:
            with open(TRAIN_JSONL, "w", encoding="utf-8") as f:
                for u, a in rows:
                    if any(k in a for k in bad_kw): continue
                    if u.strip() in seen: continue
                    seen.add(u.strip())
                    obj = {"messages": [
                        {"role": "system", "content": persona},
                        {"role": "user", "content": u},
                        {"role": "assistant", "content": a}
                    ]}
                    f.write(json.dumps(obj, ensure_ascii=False) + "\n")
                    n += 1
        except Exception as e:
            self.log("系统", f"❌ 写入失败: {e}"); return
        hint = "（建议 ≥500 条再训练）" if n < 500 else ""
        self.log("系统", f"✅ 已导出 {n} 条到 {TRAIN_JSONL} {hint}")

    def training_stats(self):
        if not os.path.exists(CLOUD_DB):
            self.log("系统", "训练数据: 0 条"); return
        try:
            conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM training_pairs"); total = cur.fetchone()[0]
            cur.execute("SELECT backend, COUNT(*) FROM training_pairs GROUP BY backend"); by_b = cur.fetchall()
            cur.execute("SELECT COUNT(DISTINCT user_text) FROM training_pairs"); uniq = cur.fetchone()[0]
            conn.close()
        except Exception as e:
            self.log("系统", f"❌ 统计失败: {e}"); return
        bk = "\n".join(f"  {b}: {c}" for b, c in by_b) if by_b else "  空"
        self.log("系统", f"📊 训练数据统计\n总计: {total} 条 | 去重后: {uniq} 条\n按后端:\n{bk}")

    # ================= 面板 =================
    def open_cmd_panel(self):
        def build(p):
            lb = tk.Listbox(p, font=("宋体", 11)); lb.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
            def refresh():
                lb.delete(0, tk.END)
                cc = self.soul.get("custom_commands", {})
                lb.insert(tk.END, "── 内置指令 ──")
                for k in BUILTIN_COMMANDS.keys():
                    if k in cc: lb.insert(tk.END, f"{k}  ->  {cc[k]}")
                lb.insert(tk.END, "── 自定义指令 ──")
                for k, v in cc.items():
                    if k not in BUILTIN_COMMANDS:
                        lb.insert(tk.END, f"{k}  ->  {v}")
            def on_edit(e):
                sel = lb.curselection()
                if not sel or getattr(self, "_dlg_cmd_busy", False): return
                line = lb.get(sel[0])
                if line.startswith("──"): return
                self._dlg_cmd_busy = True
                try:
                    old = line.split("  ->  ")[0]
                    cur = self.soul.get("custom_commands", {})
                    nc = simpledialog.askstring("修改", "指令名:", initialvalue=old, parent=p)
                    nd = simpledialog.askstring("修改", "描述/转发:", initialvalue=cur.get(old, ""), parent=p)
                    if nc and nd is not None:
                        c2 = dict(self.soul.get("custom_commands", {}))
                        if nc != old: c2.pop(old, None)
                        c2[nc] = nd; self.soul["custom_commands"] = c2
                        save_json(SOUL_JSON, self.soul); refresh()
                finally: self._dlg_cmd_busy = False
            def add():
                if getattr(self, "_dlg_cmd_busy", False): return
                self._dlg_cmd_busy = True
                try:
                    nc = simpledialog.askstring("新增", "指令名:", parent=p)
                    nd = simpledialog.askstring("新增", "描述/转发:", parent=p)
                    if nc and nd is not None:
                        c = dict(self.soul.get("custom_commands", {}))
                        c[nc] = nd; self.soul["custom_commands"] = c
                        save_json(SOUL_JSON, self.soul); refresh()
                finally: self._dlg_cmd_busy = False
            def rem():
                sel = lb.curselection()
                if not sel: return
                line = lb.get(sel[0])
                if line.startswith("──"): return
                k = line.split("  ->  ")[0]
                if k in BUILTIN_COMMANDS:
                    if not messagebox.askyesno("确认", f"{k} 是内置指令，删除后需重启恢复。继续？"): return
                c = dict(self.soul.get("custom_commands", {}))
                c.pop(k, None)
                self.soul["custom_commands"] = c
                save_json(SOUL_JSON, self.soul); refresh()
            lb.bind("<Double-Button-1>", on_edit); refresh()
            f = tk.Frame(p); f.pack(pady=10)
            tk.Button(f, text="➕ 新增", command=add, bg="#c8e6c9").pack(side=tk.LEFT, padx=6)
            tk.Button(f, text="❌ 删除", command=rem, bg="#ffcdd2").pack(side=tk.LEFT, padx=6)
            tk.Button(f, text="📚 JSON 记忆", command=self.open_json_mem_panel, bg="#e8f5e9").pack(side=tk.LEFT, padx=6)
            tk.Button(f, text="🗄️ SQL 记忆", command=self.open_sql_panel, bg="#e3f2fd").pack(side=tk.LEFT, padx=6)
        self._singleton_window("_win_cmd", "指令字典", "640x500", build)

    def open_json_mem_panel(self):
        def build(p):
            lb = tk.Listbox(p, font=("宋体", 11)); lb.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
            def refresh():
                lb.delete(0, tk.END)
                for x in self.memory.get("knowledge_db", []): lb.insert(tk.END, x)
            def on_edit(e):
                sel = lb.curselection()
                if not sel or getattr(self, "_dlg_json_busy", False): return
                self._dlg_json_busy = True
                try:
                    old = lb.get(sel[0])
                    nv = simpledialog.askstring("修改记忆", "内容：", initialvalue=old, parent=p)
                    if nv and nv.strip():
                        self.memory["knowledge_db"][self.memory["knowledge_db"].index(old)] = nv.strip()
                        save_json(MEMORY_JSON, self.memory); refresh()
                finally: self._dlg_json_busy = False
            def add():
                if getattr(self, "_dlg_json_busy", False): return
                self._dlg_json_busy = True
                try:
                    nv = simpledialog.askstring("新增记忆", "内容：", parent=p)
                    if nv and nv.strip():
                        self.memory["knowledge_db"].append(nv.strip())
                        save_json(MEMORY_JSON, self.memory); refresh()
                finally: self._dlg_json_busy = False
            def rem():
                sel = lb.curselection()
                if not sel: return
                if not messagebox.askyesno("确认", "删除这条 JSON 记忆？"): return
                old = lb.get(sel[0])
                try: self.memory["knowledge_db"].remove(old)
                except: pass
                save_json(MEMORY_JSON, self.memory); refresh()
            def clear_all():
                if not messagebox.askyesno("确认", "清空所有 JSON 记忆？"): return
                self.memory["knowledge_db"] = []; self.memory["vector_cache"] = {}
                save_json(MEMORY_JSON, self.memory); refresh()
            lb.bind("<Double-Button-1>", on_edit); refresh()
            f = tk.Frame(p); f.pack(pady=10)
            tk.Button(f, text="➕ 新增", command=add, bg="#c8e6c9").pack(side=tk.LEFT, padx=6)
            tk.Button(f, text="❌ 删除", command=rem, bg="#ffcdd2").pack(side=tk.LEFT, padx=6)
            tk.Button(f, text="🧹 清空", command=clear_all, bg="#ffe0b2").pack(side=tk.LEFT, padx=6)
            tk.Button(f, text="🔄 刷新", command=refresh, bg="#e0e0e0").pack(side=tk.LEFT, padx=6)
        self._singleton_window("_win_json", "JSON 记忆", "600x500", build)

    def open_sql_panel(self):
        def build(p):
            lb = tk.Listbox(p, font=("宋体", 11)); lb.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
            def _ids():
                try:
                    conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                    cur.execute("SELECT id FROM facts ORDER BY id DESC LIMIT 100")
                    ids = [r[0] for r in cur.fetchall()]; conn.close(); return ids
                except: return []
            def refresh():
                lb.delete(0, tk.END)
                if not os.path.exists(CLOUD_DB): return
                try:
                    conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                    cur.execute("SELECT content, importance, use_count FROM facts ORDER BY id DESC LIMIT 100")
                    for c, imp, uc in cur.fetchall(): lb.insert(tk.END, f"[{imp}] {c} (用过{uc}次)")
                    conn.close()
                except: pass
            def on_edit(e):
                sel = lb.curselection()
                if not sel or getattr(self, "_dlg_sql_busy", False): return
                self._dlg_sql_busy = True
                try:
                    ids = _ids()
                    if sel[0] >= len(ids): return
                    fid = ids[sel[0]]
                    conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                    cur.execute("SELECT content, importance FROM facts WHERE id=?", (fid,))
                    row = cur.fetchone(); conn.close()
                    if not row: return
                    nc = simpledialog.askstring("修改事实", "内容：", initialvalue=row[0], parent=p)
                    ni = simpledialog.askinteger("重要性", "1-5：", initialvalue=row[1], minvalue=1, maxvalue=5, parent=p)
                    if nc and ni:
                        conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                        cur.execute("UPDATE facts SET content=?, importance=? WHERE id=?", (nc.strip(), ni, fid))
                        conn.commit(); conn.close(); refresh()
                finally: self._dlg_sql_busy = False
            def add():
                if getattr(self, "_dlg_sql_busy", False): return
                self._dlg_sql_busy = True
                try:
                    c = simpledialog.askstring("新增事实", "内容：", parent=p)
                    if not c or len(c.strip()) < 2: return
                    i = simpledialog.askinteger("重要性", "1-5：", initialvalue=3, minvalue=1, maxvalue=5, parent=p)
                    if not i: return
                    conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                    now = get_real_time()
                    cur.execute("INSERT OR IGNORE INTO facts(content,kind,importance,created_at,last_used) VALUES(?,?,?,?,?)",
                                (c.strip(), "manual", i, now, now))
                    conn.commit(); conn.close(); refresh()
                finally: self._dlg_sql_busy = False
            def rem():
                sel = lb.curselection()
                if not sel: return
                ids = _ids()
                if sel[0] >= len(ids): return
                if not messagebox.askyesno("确认", "删除？"): return
                conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                cur.execute("DELETE FROM facts WHERE id=?", (ids[sel[0]],))
                conn.commit(); conn.close(); refresh()
            def clear_all():
                if not messagebox.askyesno("确认", "清空所有 SQL 事实？"): return
                conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                cur.execute("DELETE FROM facts"); conn.commit(); conn.close(); refresh()
            lb.bind("<Double-Button-1>", on_edit); refresh()
            f = tk.Frame(p); f.pack(pady=10)
            tk.Button(f, text="➕ 新增", command=add, bg="#c8e6c9").pack(side=tk.LEFT, padx=6)
            tk.Button(f, text="❌ 删除", command=rem, bg="#ffcdd2").pack(side=tk.LEFT, padx=6)
            tk.Button(f, text="🧹 清空", command=clear_all, bg="#ffe0b2").pack(side=tk.LEFT, padx=6)
            tk.Button(f, text="🔄 刷新", command=refresh, bg="#e0e0e0").pack(side=tk.LEFT, padx=6)
        self._singleton_window("_win_sql", "SQL 记忆", "620x500", build)

    def open_set_panel(self):
        def build(p):
            tk.Label(p, text="⚙️ 设置", font=("宋体", 12, "bold")).pack(pady=10)
            items = [
                ("🔍 搜索云端模型版本", self.open_cloud_model_panel, "#e1f5fe"),
                ("✏️ 修改人格", self.prompt_p, "#e0f7fa"),
                ("🖥️ 尝试启用本地", self.try_enable_local, "#e0e0e0"),
                ("📥 导入本地模型", self.import_local_model, "#e3f2fd"),
                ("🧪 测试候选版", self.test_candidate, "#fff9c4"),
                ("⬆️ 晋升候选版", self.promote_candidate, "#c8e6c9"),
                ("⬇️ 拒绝候选版", self.reject_candidate, "#ffcdd2"),
                ("📚 JSON 记忆面板", self.open_json_mem_panel, "#e8f5e9"),
                ("🗄️ SQL 记忆面板", self.open_sql_panel, "#e3f2fd"),
                ("📤 导出训练集", self.export_training_data, "#f3e5f5"),
                ("📊 训练统计", self.training_stats, "#f3e5f5"),
                ("🔄 重载 JSON", self.reload_json, "#fff9c4"),
                ("📜 打开 agent.log", self.open_log_file, "#f5f5f5"),
            ]
            for text, cmd, bg in items:
                tk.Button(p, text=text, command=lambda c=cmd, w=p: [w.destroy(), c()],
                          bg=bg, font=("宋体", 10), width=34, pady=4).pack(pady=3)
        self._singleton_window("_win_set", "设置", "420x640", build)

    def open_cloud_model_panel(self):
        def build(p):
            cfg = self.soul.get("backends", {}).get("cloud", {})
            tk.Label(p, text="配置云端后端", font=("宋体", 12, "bold")).pack(pady=8)

            tk.Label(p, text="Base URL（如 https://api.deepseek.com/v1）", font=("宋体", 9)).pack(anchor="w", padx=20)
            url_var = tk.StringVar(value=cfg.get("base_url", ""))
            tk.Entry(p, textvariable=url_var, font=("宋体", 10), width=50).pack(padx=20, pady=2)

            tk.Label(p, text="API Key", font=("宋体", 9)).pack(anchor="w", padx=20)
            key_var = tk.StringVar(value=cfg.get("api_key", ""))
            tk.Entry(p, textvariable=key_var, font=("宋体", 10), width=50, show="*").pack(padx=20, pady=2)

            tk.Label(p, text="可用模型版本（搜索后选择）", font=("宋体", 9)).pack(anchor="w", padx=20, pady=(8, 0))
            model_combo = ttk.Combobox(p, font=("宋体", 10), width=48, state="readonly")
            model_combo.pack(padx=20, pady=2)

            status_lb = tk.Label(p, text="", font=("宋体", 9), fg="#c62828")
            status_lb.pack(pady=4)

            def do_search():
                status_lb.config(text="⏳ 搜索中...", fg="#555")
                p.update()
                try:
                    models = fetch_models_from_backend(url_var.get().strip(), key_var.get().strip())
                    if not models:
                        status_lb.config(text="⚠️ 未返回任何模型", fg="#e65100")
                        return
                    model_combo["values"] = models
                    if cfg.get("model") in models:
                        model_combo.set(cfg["model"])
                    elif models:
                        model_combo.current(0)
                    status_lb.config(text=f"✅ 找到 {len(models)} 个版本", fg="#2e7d32")
                except Exception as e:
                    status_lb.config(text=f"❌ {e}", fg="#c62828")

            def do_save():
                m = model_combo.get()
                if not m:
                    status_lb.config(text="⚠️ 请先搜索并选择一个模型", fg="#e65100")
                    return
                b = self.soul.setdefault("backends", {}).setdefault("cloud", {})
                b["base_url"] = url_var.get().strip()
                b["api_key"] = key_var.get().strip()
                b["model"] = m
                b["note"] = "云端"
                self.soul["active_backend"] = "cloud"
                save_json(SOUL_JSON, self.soul)
                self.backend_var.set("cloud")
                self._rebuild_backend_radios(self.root.winfo_children()[0])
                self.log("系统", f"✅ 云端已配置：{m}")
                p.destroy()

            tk.Button(p, text="🔍 搜索可用版本", command=do_search,
                      bg="#e1f5fe", font=("宋体", 10), width=20).pack(pady=6)
            tk.Button(p, text="💾 保存并使用", command=do_save,
                      bg="#c8e6c9", font=("宋体", 10), width=20).pack(pady=2)

        self._singleton_window("_win_cloud", "云端模型配置", "520x400", build)

    def _singleton_window(self, key, title, geom, builder):
        win = getattr(self, key, None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.deiconify(); win.lift(); win.focus_force(); return win
            except tk.TclError: pass
            setattr(self, key, None)
        win = tk.Toplevel(self.root); win.title(title); win.geometry(geom); win.transient(self.root)
        def _on_close():
            setattr(self, key, None); win.destroy()
        win.protocol("WM_DELETE_WINDOW", _on_close)
        setattr(self, key, win); builder(win); return win

    def prompt_p(self):
        cur = self.memory.get("persona", DEFAULT_PERSONA)
        val = simpledialog.askstring("修改人格", "persona：", initialvalue=cur, parent=self.root)
        if val is not None and val.strip():
            self.memory["persona"] = val.strip()
            save_json(MEMORY_JSON, self.memory)
            self.log("系统", "⚙️ 人格已写入，正在编译...")
            threading.Thread(target=lambda: self.log("系统", "✅ 生效。" if self.compile_modelfile() else "❌ 失败。"), daemon=True).start()

    def prompt_backend_key(self):
        # 保留兼容：直接改云端 Key
        cfg = self.soul.get("backends", {}).get("cloud", {})
        cur = cfg.get("api_key", "")
        val = simpledialog.askstring("API Key", "云端 API Key：", initialvalue=cur, parent=self.root)
        if val is None: return
        self.soul["backends"]["cloud"]["api_key"] = val.strip()
        save_json(SOUL_JSON, self.soul)
        self.log("系统", "🔑 云端 Key 已更新。")

    def clear_cloud_key(self):
        cfg = self.soul.get("backends", {}).get("cloud", {})
        if not cfg.get("api_key"):
            self.log("系统", "ℹ️ 云端当前没有 Key，无需注销。")
            return
        if not messagebox.askyesno("确认注销", "抹除云端 API Key？\n（Base URL 和模型选择会保留，下次对话需重新配置 Key）"):
            return
        cfg["api_key"] = ""
        self.soul["backends"]["cloud"] = cfg
        save_json(SOUL_JSON, self.soul)
        self.log("系统", "🔒 云端 Key 已抹除。如需继续使用云端，请到设置 → 搜索云端模型版本 重新填写。")

    def open_log_file(self): _open_path(LOG_PATH)

    def reload_json(self):
        old_persona = self.memory.get("persona", "")
        self.soul = load_json(SOUL_JSON, DEFAULT_SOUL)
        self.memory = load_json(MEMORY_JSON, DEFAULT_MEMORY)
        if self.memory.get("persona", "") != old_persona:
            self.log("系统", "🔄 persona 变了，重编译...")
            threading.Thread(target=lambda: self.log("系统", "✅ 重载完成。" if self.compile_modelfile() else "❌ 失败。"), daemon=True).start()
        else:
            self.log("系统", "✅ JSON 已重载（无变化）。")
        self._rebuild_backend_radios(self.root.winfo_children()[0])

    def handle_cmd(self, cmd):
        parts = cmd.split("：", 1) if "：" in cmd else cmd.split(":", 1)
        main = parts[0].strip()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if main == "/诊断":
            persona = self.memory.get("persona", "")
            identity_ok = bool(persona) and ("Aster" in persona)
            sql_size = os.path.getsize(CLOUD_DB)//1024 if os.path.exists(CLOUD_DB) else 0
            sql_n = tp_n = 0
            if os.path.exists(CLOUD_DB):
                try:
                    conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                    cur.execute("SELECT COUNT(*) FROM facts"); sql_n = cur.fetchone()[0]
                    cur.execute("SELECT COUNT(*) FROM training_pairs"); tp_n = cur.fetchone()[0]
                    conn.close()
                except: pass
            log_lines = 0
            if os.path.exists(LOG_PATH):
                try:
                    with open(LOG_PATH, "r", encoding="utf-8", errors="ignore") as f:
                        log_lines = len(f.readlines())
                except: pass
            backends_desc = ", ".join(
                f"{k}({'✅' if (v.get('api_key') or k=='local') else '❌'})"
                for k, v in self.soul.get("backends", {}).items())
            local_status = "✅稳定" if self.soul.get("local_ready") else "⏳未生成"
            if self.soul.get("local_next_ready"): local_status += " + 🧪候选"
            cloud_cfg = self.soul.get("backends", {}).get("cloud", {})
            self.log("系统诊断",
                     f"主身份: Aster（固定）| 副身份: {self.current_sub_identity or '无'}\n"
                     f"后端: {self.soul.get('active_backend')} | 降级: {'开' if self.soul.get('auto_fallback') else '关'}\n"
                     f"云端: {cloud_cfg.get('base_url','未配置')} | 模型: {cloud_cfg.get('model','未选')}\n"
                     f"后端列表: {backends_desc}\n"
                     f"本地: {local_status} | 基座: {self.soul.get('local_base_model')}\n"
                     f"persona: {len(persona)}字 身份: {'✅' if identity_ok else '❌'}\n"
                     f"JSON记忆: {len(self.memory.get('knowledge_db', []))}条 | 近况: {len(self.memory.get('recent_dialogs', []))}条\n"
                     f"SQL事实: {sql_n}条 | 训练数据: {tp_n}条 ({sql_size}KB)\n"
                     f"日志: {log_lines}/100行\n"
                     f"时间: {get_real_time()} | NTP: {get_ntsc_time()}")
        elif main == "/查看时间":
            self.log("系统", f"⏱️ NTP: {get_ntsc_time()} | 本地: {get_real_time()}")
        elif main == "/查看记忆":
            content = "\n".join(self.memory.get("knowledge_db", []))
            self.log("系统", f"📚 JSON 本地记忆：\n\n{content if content else '空'}")
        elif main == "/记忆库":
            jf = self.memory.get("knowledge_db", [])
            sf = []
            if os.path.exists(CLOUD_DB):
                try:
                    conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                    cur.execute("SELECT content,importance,use_count FROM facts ORDER BY id DESC LIMIT 20")
                    sf = cur.fetchall(); conn.close()
                except: pass
            j = "\n".join(f"  - {x}" for x in jf[-10:]) if jf else "  空"
            s = "\n".join(f"  - [{i}] {c} (用过{u}次)" for c, i, u in sf) if sf else "  空"
            self.log("系统", f"📚 JSON（{len(jf)} 条）：\n{j}\n\n🗄️ SQL（{len(sf)} 条）：\n{s}")
        elif main == "/清空记忆":
            self.memory["knowledge_db"], self.memory["vector_cache"] = [], {}
            save_json(MEMORY_JSON, self.memory)
            self.log("系统", "🧹 JSON 记忆已清空（SQL 保留）。")
        elif main == "/重载": self.reload_json()
        elif main == "/导出训练集": self.export_training_data()
        elif main == "/训练统计": self.training_stats()
        elif main == "/启用本地": self.try_enable_local()
        elif main == "/测试候选": self.test_candidate()
        elif main == "/晋升候选": self.promote_candidate()
        elif main == "/拒绝候选": self.reject_candidate()
        elif main == "/注销Key":
            self.clear_cloud_key()
        elif main == "/记住JSON":
            if arg and len(arg) >= 2:
                self.memory["knowledge_db"].append(arg)
                save_json(MEMORY_JSON, self.memory)
                self.log("系统", f"📚 已写入 JSON：{arg}")
            else: self.log("系统", "用法：/记住JSON：内容")
        elif main == "/删除JSON":
            if arg:
                before = len(self.memory["knowledge_db"])
                self.memory["knowledge_db"] = [x for x in self.memory["knowledge_db"] if arg not in x]
                save_json(MEMORY_JSON, self.memory)
                self.log("系统", f"📚 已删除 {before-len(self.memory['knowledge_db'])} 条。")
            else: self.log("系统", "用法：/删除JSON：关键词")
        elif main == "/记住SQL":
            if arg and len(arg) >= 2:
                try:
                    conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                    now = get_real_time()
                    cur.execute("INSERT OR IGNORE INTO facts(content,kind,importance,created_at,last_used) VALUES(?,?,?,?,?)",
                                (arg, "manual", 3, now, now))
                    conn.commit(); conn.close()
                    self.log("系统", f"🗄️ 已写入 SQL：{arg}")
                except Exception as e: self.log("系统", f"⚠️ {e}")
            else: self.log("系统", "用法：/记住SQL：内容")
        elif main == "/删除SQL":
            if arg:
                try:
                    conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                    cur.execute("DELETE FROM facts WHERE content LIKE ?", (f"%{arg}%",))
                    n = cur.rowcount; conn.commit(); conn.close()
                    self.log("系统", f"🗄️ 已删除 {n} 条。")
                except Exception as e: self.log("系统", f"⚠️ {e}")
            else: self.log("系统", "用法：/删除SQL：关键词")
        elif main == "/查看SQL":
            sf = []
            if os.path.exists(CLOUD_DB):
                try:
                    conn = sqlite3.connect(CLOUD_DB, timeout=5); cur = conn.cursor()
                    cur.execute("SELECT content,importance,use_count FROM facts ORDER BY id DESC LIMIT 30")
                    sf = cur.fetchall(); conn.close()
                except: pass
            s = "\n".join(f"  - [{i}] {c} (用过{u}次)" for c, i, u in sf) if sf else "  空"
            self.log("系统", f"🗄️ SQL（最近30条）：\n{s}")
        elif main == "/帮助":
            self.open_cmd_panel()
        elif main in self.soul.get("custom_commands", {}):
            desc = self.soul["custom_commands"][main]
            if desc.startswith("/"):
                self.handle_cmd(desc)
            else:
                self.log("系统", f"📖 {main}：{desc}")
        else:
            self.log("系统", "未知指令。")

if __name__ == "__main__":
    root = tk.Tk(); app = AI_Agent(root); root.mainloop()