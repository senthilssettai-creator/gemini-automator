import shlex, subprocess, json, time
from pathlib import Path
from input_backends import InputBackend
from jsonschema import validate, ValidationError
import json as _json

PLAN_SCHEMA_PATH = Path(__file__).parent / "plan_schema.json"

class ActionExecutor:
    def __init__(self, config):
        self.cfg = config
        self.backend = InputBackend.select_backend(config.get('input_backend','auto'))
        self.whitelist = set(config.get('whitelisted_shell_commands',[]))
        self.confirm_shell = bool(config.get('confirm_before_shell', True))
        # load schema
        with open(PLAN_SCHEMA_PATH, 'r') as fh:
            self.plan_schema = _json.load(fh)

    def validate_plan(self, plan):
        try:
            validate(instance=plan, schema=self.plan_schema)
            return True, None
        except ValidationError as e:
            return False, str(e)

    def execute_plan(self, plan, require_confirm=True):
        ok, err = self.validate_plan(plan)
        if not ok:
            raise ValueError(f'Plan validation failed: {err}')
        for action in plan:
            try:
                self.execute_action(action, require_confirm=require_confirm)
            except Exception as e:
                print('Action failed:', e)

    def execute_action(self, action, require_confirm=True):
        typ = action.get('type')
        args = action.get('args',{}) or {}
        print(f'Executing action {typ} {args}')
        if typ == 'keypress':
            key = args.get('key')
            self.backend.keypress(key)
        elif typ == 'type':
            text = args.get('text','')
            self.backend.type_text(text)
        elif typ == 'mouse_move':
            x = int(args.get('x',0)); y = int(args.get('y',0))
            self.backend.move_mouse(x,y)
        elif typ == 'open_url':
            url = args.get('url')
            subprocess.Popen(['xdg-open', url])
        elif typ == 'run_shell':
            cmd = args.get('cmd')
            if not cmd: raise ValueError('No cmd provided')
            base = shlex.split(cmd)[0]
            if base not in self.whitelist:
                if self.confirm_shell and require_confirm:
                    ans = input(f'Command "{cmd}" not whitelisted. Confirm run? (yes/[no]) ')
                    if ans.strip().lower() not in ('y','yes'):
                        print('Skipped shell command.')
                        return
                elif self.confirm_shell and not require_confirm:
                    pass
                else:
                    raise PermissionError('Shell command not whitelisted')
            subprocess.Popen(cmd, shell=True)
        else:
            raise ValueError('Unknown action type ' + str(typ))
