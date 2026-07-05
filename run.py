#!/usr/bin/env python3
"""
Launcher script for the Cross-Asset Macro Relative Value & FX Hedging Strategy.
Starts the FastAPI backend server and launches the frontend dashboard in the default browser.
"""

import sys
import os
import subprocess
import time
import webbrowser
import socket

def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('127.0.0.1', port)) == 0

def main():
    print("="*80)
    print("  USDINR CROSS-ASSET MACRO RELATIVE VALUE & FX HEDGING STRATEGY")
    print("  Initializing Institutional-Grade Quant & Trading Desk Simulator...")
    print("="*80)
    
    # 1. Check Python version and imports
    print("[*] Verifying runtime dependencies...")
    try:
        import fastapi
        import uvicorn
        import numpy
        import scipy
        print("[+] All dependencies satisfied.")
    except ImportError as e:
        print(f"[-] Missing dependency: {e.name}")
        print("[*] Installing missing dependencies from requirements.txt...")
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)
            print("[+] Installation successful.")
        except Exception as install_err:
            print(f"[-] Installation failed: {install_err}")
            sys.exit(1)

    # 2. Start the FastAPI server
    port = 8000
    if is_port_in_use(port):
        print(f"[!] Port {port} is already in use. Attempting to run, but if it fails, please free port {port}.")

    print(f"[*] Starting FastAPI backend server on http://localhost:{port} ...")
    print("[*] Serving API endpoints and glassmorphic frontend interface.")
    print("[*] Press Ctrl+C to terminate the application.")
    print("-"*80)
    
    # Launch browser after a short delay to let uvicorn initialize
    def launch_browser():
        time.sleep(1.5)
        url = f"http://localhost:{port}/index.html"
        print(f"[+] Opening frontend dashboard in web browser: {url}")
        webbrowser.open(url)

    import threading
    browser_thread = threading.Thread(target=launch_browser)
    browser_thread.daemon = True
    browser_thread.start()

    # Run uvicorn server (blocking)
    try:
        import uvicorn
        uvicorn.run(
            "backend.main:app",
            host="127.0.0.1",
            port=port,
            reload=True,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\n[+] Server shut down cleanly. Goodbye.")
    except Exception as server_err:
        print(f"[-] Server failed to start: {server_err}")

if __name__ == "__main__":
    main()
