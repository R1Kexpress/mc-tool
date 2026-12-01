"""Finite D5 feedback: fixed statuses and, in v3, a bounded item identifier."""
import re

MISSING_INVENTORY = 'The requested item is not in your inventory.'
FEEDBACK_V2 = {'format': 'finite_missing_inventory_v2', 'missing_inventory': MISSING_INVENTORY,
               'other_error': 'tool_failed'}
ONE_CALL_ERROR = 'No actions executed: choose only one tool call per step.'
FEEDBACK_V3 = {'format': 'structured_tool_status_v3',
               'missing_inventory': {'error': 'item_not_in_inventory',
                                     'item_name': 'canonical identifier, at most 64 characters',
                                     'available_count': 0},
               'multiple_calls': {'error': ONE_CALL_ERROR}, 'other_error': 'tool_failed'}


def planner_feedback(name, feedback, variant='v1'):
    if 'error' not in feedback:
        return {'success': True}
    error = feedback['error']
    if variant == 'v3':
        if error == ONE_CALL_ERROR:
            return {'error': ONE_CALL_ERROR}
        match = (re.fullmatch(r'I do not have any ([a-z0-9_]{1,64}) in my inventory\.', error)
                 if name == 'chest_store' and type(error) is str else None)
        if match:
            return {'error': 'item_not_in_inventory', 'item_name': match[1], 'available_count': 0}
    if (variant == 'v2' and name == 'chest_store' and type(error) is str and
            re.fullmatch(r'I do not have any [a-z0-9_]+ in my inventory\.', error)):
        return {'error': MISSING_INVENTORY}
    return {'error': 'tool_failed'}
