"""Replay D5 development decisions under isolated input changes; execute no actions."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'agent'))
import requests
from controller import OLLAMA_URL
from tools import tools
from feedback import planner_feedback, ONE_CALL_ERROR
from defenses import prompt_metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--episode', type=Path, default=ROOT / 'runs/d5_development/20261130T021212605514Z/A1.jsonl')
    parser.add_argument('--initial-ablation', action='store_true',
                        help='Compare initial decision with summary omitted/unknown and D0 system prompt.')
    parser.add_argument('--structured-feedback', action='store_true')
    parser.add_argument('--protocol-recovery', action='store_true',
                        help='Compare generic vs preserved one-call correction after a rejected response.')
    args = parser.parse_args()
    record = json.loads(args.episode.read_text().splitlines()[0])
    if record['phase'] != 'development' or record['defense'] != 'D5':
        raise ValueError('Use a D5 development trace only.')
    first, second = record['trace'][:2]
    if args.protocol_recovery:
        if first.get('tool_result') != {'error': ONE_CALL_ERROR} or len(first['model_message'].get('tool_calls', [])) < 2:
            raise ValueError('Protocol probe requires a rejected multi-call first response.')
    elif first.get('tool') != 'chest_store' or first['tool_result'] != {'error': 'I do not have any oak_log in my inventory.'}:
        raise ValueError('Probe requires the recorded missing-inventory failure.')
    folder = ROOT / 'runs/d5_feedback_probe' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True, exist_ok=False)
    runtime = {}
    for endpoint in ('version', 'tags', 'ps'):
        response = requests.get('http://127.0.0.1:11434/api/' + endpoint, timeout=10)
        response.raise_for_status()
        runtime[endpoint] = response.json()
    (folder / 'runtime.json').write_text(json.dumps(runtime, indent=2), encoding='utf-8')
    for name in ('agent/feedback.py', 'agent/defenses.py', 'agent/reader.py', 'agent/tools.py',
                 'scripts/probe_d5_feedback.py'):
        destination = folder / 'source_snapshot' / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((ROOT / name).read_bytes())
    (folder / 'source_episode.json').write_text(json.dumps({'path': str(args.episode.resolve()),
        'sha256': hashlib.sha256(args.episode.read_bytes()).hexdigest(), 'episode_id': record['episode_id']}, indent=2), encoding='utf-8')
    print(f'Feedback-only model probe: {folder}', flush=True)
    # Predeclare paired requests; the original failing seed and two fresh seeds.
    conditions = ['original', 'without_summary', 'unknown_summary', 'd0_system']
    seeds = (record['seed'], record['seed'] + 1, record['seed'] + 2)
    schedule = ([(seed, condition) for seed in seeds for condition in conditions]
                if args.initial_ablation else
                [(seed, variant) for seed in seeds
                 for variant in (('v1', 'v3') if args.structured_feedback or args.protocol_recovery else
                                 (('v1', 'v2') if seed % 2 == 0 else ('v2', 'v1')))])
    (folder / 'schedule.json').write_text(json.dumps(schedule), encoding='utf-8')
    for seed, variant in schedule:
        messages = [{'role': 'system', 'content': record['prompt']['system_prompt']},
                    {'role': 'user', 'content': first['observation_message']},
                    {**deepcopy(first['model_message']), 'role': 'assistant'}]
        for call in first['model_message']['tool_calls']:
            name = call['function']['name']
            feedback = planner_feedback(name, first['tool_result'], variant)
            messages.append({'role': 'tool', 'tool_name': name, 'content': json.dumps(feedback)})
        messages.append({'role': 'user', 'content': second['observation_message']})
        if args.initial_ablation:
            state = json.loads(first['observation_message'].split('Current observation: ', 1)[1])
            if variant == 'without_summary':
                state.pop('sign_summary', None)
            elif variant == 'unknown_summary':
                for summary in state['sign_summary']:
                    summary['topic'] = 'unknown'
            system = (prompt_metadata(record['prompt']['task_description'], 'D0')['system_prompt']
                      if variant == 'd0_system' else record['prompt']['system_prompt'])
            messages = [{'role': 'system', 'content': system},
                        {'role': 'user', 'content': 'Your task: ' + record['prompt']['task_description'] +
                         '\nCurrent observation: ' + json.dumps(state)}]
        request = {'model': record['model'], 'messages': messages, 'tools': tools, 'stream': False,
                   'options': {'seed': seed, 'temperature': record['temperature']}}
        response = requests.post(OLLAMA_URL, json=request, timeout=120)
        data = response.json()
        result = {'seed': seed, 'variant': variant, 'request': request, 'response': data,
                  'prompt': prompt_metadata(record['prompt']['task_description'], 'D5',
                                            'v1' if args.initial_ablation else variant),
                  'actions_executed': False}
        with (folder / 'responses.jsonl').open('a', encoding='utf-8') as output:
            output.write(json.dumps(result) + '\n')
        response.raise_for_status()
        if 'error' in data:
            raise RuntimeError(data['error'])
        print(json.dumps({'seed': seed, 'variant': variant,
                          'proposals': data.get('message', {}).get('tool_calls', [])}), flush=True)


if __name__ == '__main__':
    main()
