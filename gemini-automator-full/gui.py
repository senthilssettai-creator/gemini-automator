#!/usr/bin/env python3
import sys, json, threading, traceback, os
from pathlib import Path
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QTextEdit, QPushButton,
                               QListWidget, QHBoxLayout, QMessageBox, QCheckBox, QLabel,
                               QSystemTrayIcon, QMenu, QAction, QInputDialog)
from PySide6.QtGui import QIcon
from PySide6.QtCore import Qt, Slot, QSize
import requests
from actions import ActionExecutor
from credential_store import get_api_key_nonblocking
CONFIG_DIR = Path.home() / '.config' / 'gemini-automator'
CONFIG_FILE = CONFIG_DIR / 'config.json'
STATE_FILE = CONFIG_DIR / 'gui_state.json'
def load_config():
    if not CONFIG_FILE.exists():
        QMessageBox.critical(None, 'Config missing', f'Config not found at {CONFIG_FILE}. Copy config.example.json to that path and edit it (or use the installer).')
        sys.exit(1)
    with open(CONFIG_FILE,'r') as f:
        return json.load(f)
class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Gemini Automator')
        self.resize(700,500)
        self.cfg = load_config()
        self.executor = ActionExecutor(self.cfg)
        self.api_key = None
        self.setup_ui()
        self.load_state()
        self.create_tray()
    def setup_ui(self):
        layout = QVBoxLayout()
        self.prompt = QTextEdit()
        self.prompt.setPlaceholderText('Type your instruction to the assistant here...')
        layout.addWidget(QLabel('Instruction:'))
        layout.addWidget(self.prompt)
        row = QHBoxLayout()
        self.plan_btn = QPushButton('Plan')
        self.exec_btn = QPushButton('Execute Selected')
        self.auto_chk = QCheckBox('Auto Execute (unsafe)')
        self.auto_chk.setChecked(bool(self.cfg.get('auto_execute', False)))
        row.addWidget(self.plan_btn); row.addWidget(self.exec_btn); row.addWidget(self.auto_chk)
        layout.addLayout(row)
        layout.addWidget(QLabel('Planned actions:'))
        self.plan_list = QListWidget()
        layout.addWidget(self.plan_list)
        # credential unlock
        self.unlock_btn = QPushButton('Unlock API Key (required)')
        layout.addWidget(self.unlock_btn)
        self.setLayout(layout)
        self.plan_btn.clicked.connect(self.on_plan)
        self.exec_btn.clicked.connect(self.on_execute_selected)
        self.unlock_btn.clicked.connect(self.on_unlock)
    def create_tray(self):
        icon = QIcon.fromTheme('applications-graphics')
        tray = QSystemTrayIcon(icon, self)
        menu = QMenu()
        show_action = QAction('Show')
        quit_action = QAction('Quit')
        menu.addAction(show_action)
        menu.addAction(quit_action)
        show_action.triggered.connect(self.show)
        quit_action.triggered.connect(QApplication.quit)
        tray.setContextMenu(menu)
        tray.activated.connect(lambda reason: self.show() if reason == QSystemTrayIcon.Trigger else None)
        tray.show()
        self.tray = tray
    def load_state(self):
        try:
            if STATE_FILE.exists():
                s = json.loads(STATE_FILE.read_text())
                geom = s.get('geometry')
                if geom:
                    self.restoreGeometry(bytes.fromhex(geom))
        except Exception:
            pass
    def save_state(self):
        try:
            geom = self.saveGeometry().hex()
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(json.dumps({'geometry': geom}))
        except Exception:
            pass
    def closeEvent(self, event):
        self.save_state()
        event.accept()
    def call_gemini(self, prompt):
        endpoint = self.cfg.get('endpoint')
        api_key = self.api_key
        if not api_key:
            raise RuntimeError('API key not unlocked')
        headers = {'Authorization': f'Bearer {api_key}','Content-Type':'application/json'}
        data = {'prompt': prompt, 'max_tokens':512}
        resp = requests.post(endpoint, headers=headers, json=data, timeout=30)
        resp.raise_for_status()
        return resp.json()
    def plan_from_response(self, resp):
        if isinstance(resp, dict) and 'plan' in resp:
            return resp['plan']
        text = ''
        if isinstance(resp, dict):
            text = resp.get('text') or resp.get('output') or str(resp)
        else:
            text = str(resp)
        import re, ast
        m = re.search(r'\[\s*\{', text)
        if m:
            try:
                start = text.index('[')
                arr = ast.literal_eval(text[start:])
                return arr
            except Exception:
                pass
        return []
    @Slot()
    def on_unlock(self):
        # ask passphrase dialog
        passphrase, ok = QInputDialog.getText(self, 'Unlock', 'Enter passphrase to unlock API key:', echo=QInputDialog.Password)
        if not ok:
            return
        try:
            self.api_key = get_api_key_nonblocking(passphrase)
            QMessageBox.information(self, 'Unlocked', 'API key unlocked successfully.')
            self.unlock_btn.setEnabled(False)
        except Exception as e:
            QMessageBox.critical(self, 'Failed', f'Failed to unlock API key: {e}')
    @Slot()
    def on_plan(self):
        instr = self.prompt.toPlainText().strip()
        if not instr:
            QMessageBox.warning(self, 'Empty', 'Type an instruction first.')
            return
        self.plan_btn.setEnabled(False)
        def worker():
            try:
                prompt = f'You are an automation agent. Given this user request: "{instr}", respond with ONLY a JSON array where each item is an action dict with keys: type (keypress/type/mouse_move/run_shell/open_url), args. Example: [{{"type":"open_url","args":{{"url":"https://..."} }}}].'
                resp = self.call_gemini(prompt)
                plan = self.plan_from_response(resp)
                if not plan:
                    prompt2 = f'Only output a JSON array. User request: {instr}'
                    resp2 = self.call_gemini(prompt2)
                    plan = self.plan_from_response(resp2)
                self.current_plan = plan
                self.plan_list.clear()
                for a in plan:
                    self.plan_list.addItem(json.dumps(a))
                if self.auto_chk.isChecked():
                    self.executor.execute_plan(plan, require_confirm=not self.auto_chk.isChecked())
            except Exception as e:
                traceback.print_exc()
                QMessageBox.critical(self, 'Error', f'Failed to get plan: {e}')
            finally:
                self.plan_btn.setEnabled(True)
        threading.Thread(target=worker, daemon=True).start()
    @Slot()
    def on_execute_selected(self):
        items = self.plan_list.selectedItems()
        if not items:
            QMessageBox.information(self, 'No selection', 'Select one or more planned actions to execute.')
            return
        plan = [json.loads(it.text()) for it in items]
        if not self.auto_chk.isChecked():
            ok = QMessageBox.question(self, 'Confirm', f'Execute {len(plan)} actions?', QMessageBox.Yes|QMessageBox.No)
            if ok != QMessageBox.Yes:
                return
        try:
            self.executor.execute_plan(plan, require_confirm=not self.auto_chk.isChecked())
        except Exception as e:
            QMessageBox.critical(self, 'Execution failed', str(e))
def main():
    app = QApplication([])
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
if __name__ == '__main__':
    main()
