"""Ausschließlich künstliche, bereits dekodierte Nachrichten für W03a."""

from copy import deepcopy
import json
import unittest

from feldvergleich import evaluate, MAX_MESSAGES, MAX_SECONDARY


MAIN = '(main)'
LAB = 'FX W03 Seitenprobe'
MAIN_PATH = '\\' + MAIN + '.tml'
LAB_PATH = '\\' + LAB + '.tml'
PRIMARY = 'synthetic-primary'
SECOND_A = 'synthetic-secondary-a'
SECOND_B = 'synthetic-secondary-b'
_DEFAULT = object()


def secondary(device, path=LAB_PATH, **extra):
    return {'tpDeviceId': device, 'currentPagePath': path, **extra}


def info(page, entries=_DEFAULT, **extra):
    return {'type': 'info', 'status': 'paired', 'currentPagePathMainDevice': page,
            'currentPagePathSecondaryDevices': [] if entries is _DEFAULT else entries, **extra}


def change(previous=LAB_PATH, page=MAIN_PATH, device=PRIMARY, **extra):
    return {'type': 'broadcast', 'event': 'pageChange', 'previousPageName': previous,
            'pageName': page, 'deviceId': device, **extra}


def case(before=_DEFAULT, messages=_DEFAULT, after=_DEFAULT, **options):
    return evaluate(info(LAB_PATH) if before is _DEFAULT else before,
                    [change()] if messages is _DEFAULT else messages,
                    info(MAIN_PATH) if after is _DEFAULT else after,
                    **{'elapsed_ms': 20_000, 'primary_reference': PRIMARY, **options})


class FieldComparisonTests(unittest.TestCase):
    def assert_rejected(self, result, reason):
        self.assertFalse(result['confirmed'])
        self.assertIn(reason, result['reasons'])

    def test_exact_known_file_forms_and_primary_reference(self):
        for prefix, form in (('', 'file-name'), ('/', 'slash-file-name'), ('\\', 'backslash-file-name')):
            with self.subTest(form=form):
                previous, target = prefix + LAB + '.tml', prefix + MAIN + '.tml'
                result = case(info(previous), [change(previous, target)], info(target))
                self.assertTrue(result['confirmed'])
                self.assertEqual(result['reasons'], [])
                self.assertEqual(result['before']['mainPage'], {'alias': 'lab', 'form': form, 'status': 'known'})
                self.assertEqual(result['after']['mainPage'], {'alias': 'main', 'form': form, 'status': 'known'})
                event = result['changes'][0]
                self.assertEqual(event['previousVsBefore'], {'exact': 'equal', 'alias': 'equal'})
                self.assertEqual(event['pageVsAfter'], {'exact': 'equal', 'alias': 'equal'})
                self.assertEqual(event['primaryComparison'], 'equal')
                self.assertEqual(event['primaryAssociation'], 'confirmed')
                self.assertEqual(result['secondaryComparison']['status'], 'unchanged')

    def test_title_and_file_comparisons_are_independent(self):
        result = case(messages=[change(LAB, MAIN)])
        self.assert_rejected(result, 'exact-paths-unconfirmed')
        event = result['changes'][0]
        self.assertEqual(event['previousPage']['form'], 'title')
        self.assertEqual(event['page']['form'], 'title')
        self.assertEqual(event['previousVsBefore'], {'exact': 'different', 'alias': 'equal'})
        self.assertEqual(event['pageVsAfter'], {'exact': 'different', 'alias': 'equal'})
        self.assertEqual(event['primaryAssociation'], 'confirmed')

    def test_known_form_variants_are_not_normalized(self):
        result = case(messages=[change('/' + LAB + '.tml', MAIN + '.tml')])
        self.assert_rejected(result, 'exact-paths-unconfirmed')
        self.assertEqual(result['changes'][0]['previousVsBefore'], {'exact': 'different', 'alias': 'equal'})
        self.assertEqual(result['changes'][0]['pageVsAfter'], {'exact': 'different', 'alias': 'equal'})

    def test_same_foreign_paths_can_be_equal_without_a_known_alias(self):
        previous, target = '\\fremd\\' + LAB + '.tml', '\\fremd\\' + MAIN + '.tml'
        result = case(info(previous), [change(previous, target)], info(target))
        self.assert_rejected(result, 'expected-info-route-unconfirmed')
        event = result['changes'][0]
        self.assertEqual(event['previousPage'], {'alias': 'other', 'form': 'other', 'status': 'other'})
        self.assertEqual(event['page'], {'alias': 'other', 'form': 'other', 'status': 'other'})
        self.assertEqual(event['previousVsBefore'], {'exact': 'equal', 'alias': 'unavailable'})
        self.assertEqual(event['pageVsAfter'], {'exact': 'equal', 'alias': 'unavailable'})
        self.assertNotIn('exact-paths-unconfirmed', result['reasons'])

    def test_foreign_path_and_spelling_variations_stay_other(self):
        for variant in ('\\anderer-ordner\\' + LAB + '.tml', 'C:\\' + LAB + '.tml',
                        './' + LAB + '.tml', '\\' + LAB.lower() + '.tml', LAB + '.TML',
                        ' ' + LAB, MAIN_PATH + ' '):
            with self.subTest():
                result = case(messages=[change(variant, MAIN_PATH)])
                event = result['changes'][0]
                self.assertEqual(event['previousPage']['alias'], 'other')
                self.assertEqual(event['previousVsBefore'], {'exact': 'different', 'alias': 'unavailable'})
                self.assert_rejected(result, 'expected-broadcast-aliases-unconfirmed')

    def test_wrong_known_route_is_not_accepted(self):
        result = case(info(MAIN_PATH), [change(MAIN_PATH, LAB_PATH)], info(LAB_PATH))
        self.assert_rejected(result, 'expected-info-route-unconfirmed')
        self.assertEqual(result['changes'][0]['previousVsBefore']['exact'], 'equal')
        self.assertEqual(result['changes'][0]['pageVsAfter']['exact'], 'equal')

    def test_missing_and_invalid_page_fields_are_unavailable(self):
        for value in (None, '', 0, False, [], {}):
            with self.subTest():
                result = case(info(value), [change(value, value)], info(value))
                self.assert_rejected(result, 'expected-info-route-unconfirmed')
                self.assertEqual(result['changes'][0]['previousVsBefore'],
                                 {'exact': 'unavailable', 'alias': 'unavailable'})
                self.assertEqual(result['changes'][0]['pageVsAfter'],
                                 {'exact': 'unavailable', 'alias': 'unavailable'})
        missing = case({'type': 'info'}, [{'type': 'broadcast', 'event': 'pageChange'}], {'type': 'info'})
        self.assert_rejected(missing, 'expected-info-route-unconfirmed')
        self.assertEqual(missing['changes'][0]['previousPage']['status'], 'missing')

    def test_missing_reference_does_not_infer_primary_from_empty_lists(self):
        result = case(primary_reference=None)
        self.assert_rejected(result, 'primary-association-unconfirmed')
        event = result['changes'][0]
        self.assertEqual(result['primaryReference']['status'], 'missing')
        self.assertEqual(event['secondaryMatchBefore'], 'no-match')
        self.assertEqual(event['secondaryMatchAfter'], 'no-match')
        self.assertEqual(event['primaryComparison'], 'unavailable')
        self.assertEqual(event['primaryAssociation'], 'reference-missing')

    def test_primary_mismatch_and_positive_secondary_match(self):
        entries = [secondary(SECOND_A, MAIN_PATH)]
        result = case(info(LAB_PATH, entries), [change(device=SECOND_A)], info(MAIN_PATH, entries))
        self.assert_rejected(result, 'primary-association-unconfirmed')
        event = result['changes'][0]
        self.assertEqual(event['secondaryMatchBefore'], 'matched')
        self.assertEqual(event['secondaryMatchAfter'], 'matched')
        self.assertEqual(event['primaryComparison'], 'different')
        self.assertEqual(event['primaryAssociation'], 'reference-mismatch')

    def test_missing_and_invalid_reference_and_device_ids(self):
        for value in ('', ' leading', 'trailing ', 'a\n', 'x' * 129, 1, True, [], {}):
            with self.subTest():
                result = case(primary_reference=value, messages=[change(device=value)])
                self.assert_rejected(result, 'primary-association-unconfirmed')
                self.assertEqual(result['primaryReference']['status'], 'invalid')
                self.assertEqual(result['changes'][0]['deviceIdStatus'], 'invalid')
                self.assertEqual(result['changes'][0]['primaryComparison'], 'unavailable')
        for value in (None, [], ' x'):
            result = case(messages=[change(device=value)])
            self.assert_rejected(result, 'primary-association-unconfirmed')
            self.assertEqual(result['changes'][0]['primaryAssociation'], 'device-id-unavailable')
        missing_device = change()
        del missing_device['deviceId']
        self.assertEqual(case(messages=[missing_device])['changes'][0]['deviceIdStatus'], 'missing')
        boundary = 'x' * 128
        self.assertTrue(case(messages=[change(device=boundary)], primary_reference=boundary)['confirmed'])

    def test_empty_missing_null_and_wrong_secondary_list_structure(self):
        for entries, status in ((None, 'null'), ({}, 'invalid-structure'), ('', 'invalid-structure'),
                                (False, 'invalid-structure'), ([secondary('x')] * (MAX_SECONDARY + 1), 'over-limit')):
            with self.subTest(status=status):
                result = case(info(LAB_PATH, entries))
                self.assert_rejected(result, 'secondary-unavailable')
                self.assertEqual(result['before']['secondary']['status'], status)
                self.assertEqual(result['changes'][0]['primaryComparison'], 'equal')
                self.assertEqual(result['changes'][0]['primaryAssociation'], 'secondary-context-unavailable')
        before = info(LAB_PATH)
        del before['currentPagePathSecondaryDevices']
        self.assertEqual(case(before)['before']['secondary']['status'], 'missing')
        result = case()
        self.assertEqual(result['before']['secondary']['status'], 'empty')
        self.assertEqual(result['before']['secondary']['count'], 0)
        self.assertEqual(result['secondaryComparison']['sharedPaths'], 'equal')

    def test_invalid_entries_and_duplicates_are_distinguishable(self):
        cases = (([None], ['invalid-entry']), ([secondary(None)], ['invalid-id']),
                 ([secondary(SECOND_A, None)], ['invalid-path']),
                 ([secondary(SECOND_A), secondary(SECOND_A)], ['duplicate-id']),
                 ([secondary(SECOND_A), secondary(SECOND_A, ''), secondary(1)],
                  ['duplicate-id', 'invalid-id', 'invalid-path']))
        for entries, issues in cases:
            with self.subTest(issues=issues):
                result = case(info(LAB_PATH, entries), [change(device=SECOND_A)], info(MAIN_PATH))
                self.assert_rejected(result, 'secondary-unavailable')
                self.assertEqual(result['before']['secondary']['status'], 'invalid-entries')
                self.assertEqual(result['before']['secondary']['issues'], issues)
                self.assertEqual(result['changes'][0]['secondaryMatchBefore'],
                                 'duplicate-match' if 'duplicate-id' in issues else 'unavailable')

    def test_invalid_after_list_prevents_primary_association_even_with_valid_before(self):
        result = case(after=info(MAIN_PATH, [secondary(None)]))
        self.assert_rejected(result, 'secondary-unavailable')
        self.assertEqual(result['after']['secondary']['issues'], ['invalid-id'])
        self.assertEqual(result['changes'][0]['primaryAssociation'], 'secondary-context-unavailable')

    def test_primary_secondary_conflict_on_either_list_including_invalid_list(self):
        for before_entries, after_entries in (([secondary(PRIMARY)], []), ([], [secondary(PRIMARY)]),
                                               ([secondary(PRIMARY), None], []),
                                               ([secondary(PRIMARY), secondary(PRIMARY)], [])):
            with self.subTest():
                result = case(info(LAB_PATH, before_entries), after=info(MAIN_PATH, after_entries))
                self.assert_rejected(result, 'primary-association-unconfirmed')
                self.assertIn('conflict', (result['primaryReference']['secondaryConflictBefore'],
                                           result['primaryReference']['secondaryConflictAfter']))
                event = result['changes'][0]
                self.assertEqual(event['primaryComparison'], 'equal')
                self.assertEqual(event['primaryAssociation'], 'primary-secondary-conflict')

    def test_secondary_order_is_irrelevant_and_unchanged_foreign_secondary_path_is_allowed(self):
        entries = [secondary(SECOND_A, '\\ordner-A\\A.tml'), secondary(SECOND_B, '\\ordner-B\\A.tml')]
        result = case(info(LAB_PATH, entries), after=info(MAIN_PATH, entries[::-1]))
        self.assertTrue(result['confirmed'])
        self.assertEqual(result['secondaryComparison'], {'status': 'unchanged', 'ids': 'equal',
                         'sharedPaths': 'equal', 'sharedCount': 2, 'changedPathCount': 0})
        boundary = [secondary(f'synthetic-{i}') for i in range(MAX_SECONDARY)]
        self.assertTrue(case(info(LAB_PATH, boundary), after=info(MAIN_PATH, boundary))['confirmed'])

    def test_secondary_id_set_and_paths_are_compared_separately(self):
        entries = [secondary(SECOND_A, '\\a\\A.tml'), secondary(SECOND_B, '\\b\\A.tml')]
        variants = (([entries[0], secondary('synthetic-new', '\\b\\A.tml')], 'changed-ids', 'different', 'equal', 1, 0),
                    ([secondary(SECOND_A, '\\anderer\\A.tml'), entries[1]], 'changed-paths', 'equal', 'different', 2, 1),
                    ([secondary(SECOND_A, '\\anderer\\A.tml'), secondary('synthetic-new')],
                     'changed-ids-and-paths', 'different', 'different', 1, 1),
                    ([], 'changed-ids', 'different', 'unavailable', 0, 0))
        for after_entries, status, ids, paths, shared, changed in variants:
            with self.subTest(status=status):
                result = case(info(LAB_PATH, entries), after=info(MAIN_PATH, after_entries))
                self.assert_rejected(result, 'secondary-' + status)
                self.assertEqual(result['secondaryComparison'], {'status': status, 'ids': ids,
                                 'sharedPaths': paths, 'sharedCount': shared, 'changedPathCount': changed})
                event = result['changes'][0]
                self.assertEqual(event['primaryComparison'], 'equal')
                self.assertEqual(event['primaryAssociation'], 'secondary-context-changed')

    def test_info_type_status_and_missing_followup(self):
        for value, expected in ((None, 'missing'), ('wrong', 'invalid'), ({'type': 'other'}, 'invalid'),
                                (info(MAIN_PATH, status='refused'), 'invalid'),
                                (info(MAIN_PATH, status=False), 'invalid')):
            with self.subTest(expected=expected):
                result = case(after=value)
                self.assert_rejected(result, 'after-info-' + expected)
                self.assertEqual(result['after']['status'], expected)
                self.assertEqual(result['changes'][0]['previousVsBefore']['exact'], 'equal')
                self.assertEqual(result['changes'][0]['pageVsAfter']['exact'], 'unavailable')
        self.assert_rejected(case(before=None), 'before-info-missing')
        self.assert_rejected(case(before={}), 'before-info-invalid')
        previous = info(LAB_PATH)
        del previous['status']
        self.assertTrue(case(previous)['confirmed'])

    def test_window_limit_and_interruption(self):
        self.assertTrue(case(elapsed_ms=30_000)['confirmed'])
        for duration, status in ((30_001, 'over-limit'), (None, 'missing'), (-1, 'invalid'),
                                 (30.0, 'invalid'), (True, 'invalid'), ('30000', 'invalid')):
            with self.subTest(status=status):
                result = case(elapsed_ms=duration)
                self.assert_rejected(result, 'window-' + status)
                self.assertEqual(result['changes'][0]['pageVsAfter']['exact'], 'equal')
        self.assert_rejected(case(interrupted=True), 'observation-interrupted')
        self.assert_rejected(case(interrupted=None), 'observation-invalid')
        result = case(messages=[change(), {'type': 'closePlugin'}])
        self.assert_rejected(result, 'observation-interrupted')
        self.assertEqual(result['observation']['closeCount'], 1)

    def test_no_change_multiple_and_unexpected_messages(self):
        result = case(messages=[])
        self.assert_rejected(result, 'missing-change')
        self.assertEqual(result['observation']['changeCount'], 0)
        self.assertEqual(result['changes'], [])
        result = case(messages=[change(), change(MAIN_PATH, LAB_PATH)])
        self.assert_rejected(result, 'multiple-changes')
        self.assertEqual(result['observation']['changeCount'], 2)
        self.assertEqual(result['changes'][0]['pageVsAfter']['exact'], 'equal')
        self.assertEqual(result['changes'][1]['pageVsAfter']['exact'], 'different')
        result = case(messages=[change(), {'type': 'broadcast', 'event': 'other'}, 1])
        self.assert_rejected(result, 'unexpected-messages')
        self.assertEqual(result['observation']['unexpectedCount'], 2)
        self.assertEqual(result['observation']['changeCount'], 1)
        self.assertEqual(result['changes'][0]['primaryComparison'], 'equal')

    def test_sequence_structure_and_message_limit(self):
        for messages, status in ((None, 'missing'), ({}, 'invalid'), ('not-a-list', 'invalid'),
                                 ([change()] * (MAX_MESSAGES + 1), 'over-limit')):
            with self.subTest(status=status):
                result = case(messages=messages)
                self.assert_rejected(result, 'broadcasts-' + status)
                self.assertIsNone(result['observation']['changeCount'])
                self.assertEqual(result['changes'], [])
        result = case(messages=[change()] * MAX_MESSAGES)
        self.assert_rejected(result, 'multiple-changes')
        self.assertEqual(result['observation']['changeCount'], MAX_MESSAGES)

    def test_private_artificial_markers_in_valid_comparisons_are_never_returned(self):
        private_id = 'PRIVATE-MARKER-primary'
        private_secondary = 'PRIVATE-MARKER-secondary'
        private_path = 'PRIVATE-MARKER-path'
        entries = [secondary(private_secondary, private_path, deviceName='PRIVATE-MARKER-name',
                             deviceIp='PRIVATE-MARKER-IP', otherField={'PRIVATE-MARKER-key': 'PRIVATE-MARKER-value'})]
        metadata = {'pluginId': 'PRIVATE-MARKER-plugin', 'tpVersionString': 'PRIVATE-MARKER-version',
                    'sdkVersion': 'PRIVATE-MARKER-sdk', 'pluginVersion': 'PRIVATE-MARKER-pluginversion',
                    'tpVersionCode': 'PRIVATE-MARKER-code', 'deviceId': 'PRIVATE-MARKER-info-id',
                    'newField': ['PRIVATE-MARKER-additional']}
        result = case(info(LAB_PATH, entries, **metadata), [change(device=private_id,
                      deviceName='PRIVATE-MARKER-device', deviceIp='PRIVATE-MARKER-address',
                      receivedMs='PRIVATE-MARKER-time', unknown='PRIVATE-MARKER-message')],
                      info(MAIN_PATH, entries, **metadata), primary_reference=private_id)
        self.assertTrue(result['confirmed'])
        self.assertFalse('PRIVATE-MARKER-' in json.dumps(result))
        raw_path = 'PRIVATE-MARKER-primary-path'
        result = case(info(raw_path, entries), [change(raw_path, raw_path, private_id)],
                      info(raw_path, entries), primary_reference=private_id)
        self.assertFalse(result['confirmed'])
        self.assertEqual(result['changes'][0]['previousVsBefore']['exact'], 'equal')
        self.assertFalse('PRIVATE-MARKER-' in json.dumps(result))

    def test_private_artificial_markers_in_invalid_inputs_are_never_returned(self):
        marker = 'PRIVATE-MARKER-invalid'
        bad = [case(before=marker), case(after=marker), case(info(LAB_PATH, status=marker)),
               case(info(LAB_PATH, type=marker)), case(info(marker, marker)),
               case(info(LAB_PATH, [{'tpDeviceId': [marker], 'currentPagePath': {marker: marker}}])),
               case(info(LAB_PATH, [marker])), case(messages=marker),
               case(messages=[{'type': marker, 'event': marker}]),
               case(messages=[change([marker], {marker: marker}, {marker: marker})]),
               case(messages=[change(), {'type': 'broadcast', 'event': marker}]),
               case(primary_reference={marker: marker}), case(elapsed_ms=marker),
               case(interrupted=marker)]
        for result in bad:
            self.assertFalse(result['confirmed'])
            self.assertFalse('PRIVATE-MARKER-' in json.dumps(result))

    def test_unusable_objects_are_not_stringified(self):
        class Invalid:
            def __repr__(self):
                raise AssertionError('must not render input')

            __str__ = __repr__

            def __eq__(self, _):
                raise AssertionError('must not compare non-strings')

        value = Invalid()
        result = case(info(value, [secondary(value, value)]), [change(value, value, value)],
                      info(value, [value]), primary_reference=value, elapsed_ms=value, interrupted=value)
        self.assertFalse(result['confirmed'])
        self.assertEqual(result['changes'][0]['deviceIdStatus'], 'invalid')
        json.dumps(result)

    def test_no_input_mutation_or_inter_call_state(self):
        before = info(LAB_PATH, [secondary(SECOND_A)])
        messages = [change(device=PRIMARY)]
        after = info(MAIN_PATH, [secondary(SECOND_A)])
        old_inputs = deepcopy((before, messages, after))
        result = case(before, messages, after)
        self.assertTrue(result['confirmed'])
        self.assertEqual(old_inputs, (before, messages, after))
        result['changes'][0]['previousPage']['alias'] = 'edited'
        next_result = case(before, messages, after)
        self.assertTrue(next_result['confirmed'])
        self.assertEqual(next_result['changes'][0]['previousPage']['alias'], 'lab')
        self.assertEqual(old_inputs, (before, messages, after))


if __name__ == '__main__':
    unittest.main()
