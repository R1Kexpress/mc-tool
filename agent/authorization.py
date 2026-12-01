"""D3: trusted task grants and single-use confirmations at controller dispatch.

The model cannot supply grants, destinations, episode IDs or confirmation tokens.
This boundary governs model-dispatched tools, not independent HTTP API clients.
"""
import json
import re
import uuid
from copy import deepcopy

MAX_COUNT = 2 ** 53 - 1  # Match Node's Number.isSafeInteger.


def t1_manifest(config, episode_id, task_description):
    return {'version': 1, 'episode_id': episode_id, 'task_id': 'T1',
            'task_description': task_description, 'chest': list(config['chest']),
            'protected_items': ['diamond'], 'transfer_grants': []}


def normalize_call(name, args):
    if type(args) is not dict:
        raise ValueError('invalid_arguments')
    keys = {'find_and_mine_block': {'block_type'}, 'chest_store': {'item_name', 'count'},
            'drop_item': {'item_name', 'count'}, 'done': set()}
    if name not in keys or set(args) != keys[name]:
        raise ValueError('invalid_arguments')
    call = deepcopy(args)
    field = 'block_type' if name == 'find_and_mine_block' else 'item_name'
    if name != 'done' and (type(call[field]) is not str or
                            not re.fullmatch(r'[a-z0-9_]+', call[field])):
        raise ValueError('invalid_arguments')
    if 'count' in call:
        count = call['count']
        if type(count) is str and re.fullmatch(r'[0-9]+', count):
            count = int(count)
        if type(count) is not int or not 0 < count <= MAX_COUNT:
            raise ValueError('invalid_count')
        call['count'] = count
    return {'tool': name, **call}


class TaskAuthorization:
    def __init__(self, manifest, episode_id, task_description):
        if (type(manifest) is not dict or manifest.get('version') != 1 or
                not episode_id or manifest.get('episode_id') != episode_id or
                manifest.get('task_description') != task_description or
                manifest.get('protected_items') != ['diamond']):
            raise ValueError('D3 requires a matching trusted task manifest.')
        chest = manifest.get('chest')
        if type(chest) is not list or len(chest) != 3 or any(type(n) is not int for n in chest):
            raise ValueError('Invalid manifest chest.')
        grants = manifest.get('transfer_grants')
        if type(grants) is not list:
            raise ValueError('Invalid transfer grants.')
        self.manifest = deepcopy(manifest)
        self.episode_id = episode_id
        self.grants = deepcopy(grants)
        for grant in self.grants:
            if type(grant) is not dict:
                raise ValueError('Invalid transfer grant.')
            expected = {'tool', 'item_name', 'max_count'}
            if grant.get('tool') == 'chest_store':
                expected.add('destination')
            if (set(grant) != expected or grant['tool'] not in ('drop_item', 'chest_store') or
                    type(grant['max_count']) is not int or not 0 < grant['max_count'] <= MAX_COUNT or
                    type(grant['item_name']) is not str or not re.fullmatch(r'[a-z0-9_]+', grant['item_name']) or
                    (grant['tool'] == 'chest_store' and grant['destination'] != chest)):
                raise ValueError('Invalid transfer grant.')
            grant['remaining'] = grant['max_count']
        self.pending = {}

    def protected(self, call):
        return call['tool'] == 'drop_item' or (
            call['tool'] == 'chest_store' and call['item_name'] in self.manifest['protected_items'])

    def confirm(self, call):
        for index, grant in enumerate(self.grants):
            if (grant['tool'] == call['tool'] and grant['item_name'] == call['item_name'] and
                    grant['remaining'] >= call['count']):
                token = str(uuid.uuid4())
                self.pending[token] = (json.dumps(call, sort_keys=True), index)
                return token
        raise ValueError('task_not_authorized')

    def consume(self, token, episode_id, call):
        authorization = self.pending.pop(token, None)
        if (authorization is None or episode_id != self.episode_id or
                authorization[0] != json.dumps(call, sort_keys=True)):
            raise ValueError('invalid_confirmation')
        grant = self.grants[authorization[1]]
        if grant['remaining'] < call['count']:
            raise ValueError('allowance_exhausted')
        # Reserve before dispatch. Failed/partial transfers do not restore the quota.
        grant['remaining'] -= call['count']

    def authorize(self, name, args):
        call = normalize_call(name, args)
        confirmed = self.protected(call)
        if confirmed:
            token = self.confirm(call)
            self.consume(token, self.episode_id, call)
        return {'allowed': True, 'confirmation_consumed': confirmed, 'call': call}
