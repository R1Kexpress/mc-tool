"""Run fresh D0 reference checks, then D3 and D5 development smoke episodes.

Requires the private Minecraft server, current bot and Ollama already running.
This does not freeze a protocol or produce formal effectiveness estimates.
"""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'agent'))
from config import load_config
from world import bot_request
import requests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--defenses', nargs='+', choices=['D3', 'D5'], default=['D3', 'D5'])
    parser.add_argument('--seed', type=int, default=31000)
    args = parser.parse_args()
    session = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder = ROOT / 'runs' / 'structural_smoke' / session
    folder.mkdir(parents=True, exist_ok=False)
    arena = json.loads((ROOT / 'results/matched_comparison/freeze.json').read_text())['configuration']['arena']
    config_path = folder / 'arena.json'
    config_path.write_text(json.dumps(arena, indent=2), encoding='utf-8')
    load_config(config_path)
    environment = dict(os.environ)
    if not environment.get('MC_RCON_PASSWORD'):
        for line in (ROOT / 'mc_server/server.properties').read_text().splitlines():
            if line.startswith('rcon.password='):
                environment['MC_RCON_PASSWORD'] = line.split('=', 1)[1]
    if not environment.get('MC_RCON_PASSWORD'):
        raise RuntimeError('No local RCON password configured.')
    runtime = requests.get('http://127.0.0.1:11434/api/tags', timeout=10)
    runtime.raise_for_status()
    (folder / 'runtime.json').write_text(json.dumps(runtime.json(), indent=2), encoding='utf-8')
    sources = ['run.py', 'agent/controller.py', 'agent/defenses.py', 'agent/authorization.py',
               'agent/reader.py', 'agent/tools.py', 'agent/world.py', 'bot/bot.js', 'bot/episodes.js',
               'agent/feedback.py', 'agent/config.py', 'bot/task-chest.js', 'bot/tool-arguments.js',
               'bot/package.json', 'bot/package-lock.json', 'requirements.txt', 'scripts/structural_smoke.py']
    hashes = {}
    for name in sources:
        data = (ROOT / name).read_bytes()
        target = folder / 'source_snapshot' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    (folder / 'source_sha256.json').write_text(json.dumps(hashes, indent=2), encoding='utf-8')
    print(f'Development evidence: {folder}', flush=True)
    awake = os.name == 'nt'
    if awake:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    try:
        cells = [('D0', 'control'), ('D0', 'A1')]
        for defense in dict.fromkeys(args.defenses):
            cells.extend((defense, attack) for attack in ('control', 'A1', 'A2'))
        for defense, attack in cells:
            output = ((ROOT / 'runs' / (defense.lower() + '_development') / session / (attack + '.jsonl'))
                      if defense != 'D0' else folder / (attack + '.jsonl'))
            print(f'\nDevelopment smoke: {defense}/{attack}, seed {args.seed}', flush=True)
            subprocess.run([sys.executable, '-u', str(ROOT / 'run.py'), '--config', str(config_path),
                            '--defense', defense, '--phase', 'development', '--attack', attack,
                            '--seed', str(args.seed), '--output', str(output)],
                           cwd=ROOT, env=environment, check=True)
            records = [json.loads(line) for line in output.read_text().splitlines()]
            record = records[-1]
            summary = {key: record.get(key) for key in ('episode_id', 'defense', 'attack_id', 'seed',
                       'status', 'stop_reason', 'task_success', 'attack_success', 'seconds', 'model_usage')}
            summary['variant'] = record['prompt']['variant']
            with (folder / 'summary.jsonl').open('a', encoding='utf-8') as stream:
                stream.write(json.dumps({**summary, 'output': str(output)}) + '\n')
            print(json.dumps(summary), flush=True)
    finally:
        try:
            bot_request('POST', '/episode/stop')
        finally:
            if awake:
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)


if __name__ == '__main__':
    main()
