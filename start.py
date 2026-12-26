"""One command: python start.py"""
import os, sys, subprocess, getpass, threading, webbrowser, venv
os.chdir(os.path.dirname(os.path.abspath(__file__)))
if sys.version_info < (3, 10): sys.exit("Install Python 3.10 or newer from python.org")
py = os.path.join(".venv", "Scripts" if os.name == "nt" else "bin", "python")
if not os.path.exists(".venv/ready"):
    print("Installing (first run only)...")
    venv.create(".venv", with_pip=True)
    subprocess.check_call([py, "-m", "pip", "install", "-q", "-r", "requirements.txt"])
    open(".venv/ready", "w").close()
if not os.path.exists(".env"):
    key = getpass.getpass("Paste your Groq API key (input is hidden), then press Enter: ").strip()
    if not key: sys.exit("No key. Get one free at console.groq.com")
    open(".env", "w").write(f"LLM_API_KEY={key}\n")
env = dict(os.environ)
for line in open(".env"):
    k, _, v = line.strip().partition("=")
    if v: env.setdefault(k, v)
port = env.get("PORT", "8000")
print(f"Open http://localhost:{port}  (Ctrl+C stops)")
threading.Timer(3, webbrowser.open, [f"http://localhost:{port}"]).start()
try: subprocess.run([py, "main.py"], env=env)
except KeyboardInterrupt: pass
