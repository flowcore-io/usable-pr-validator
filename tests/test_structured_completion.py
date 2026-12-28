"""Explicit completion recovery is bounded transport, never verdict shopping."""
import io
import sys
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_structured_report import DRIVER, REPORT, PARSE, fixture
import test_structured_diagnostics as diagnostics


def messages(state='complete', reason='none', report=REPORT):
    data = fixture(report)
    obj = data[-1]['info']['structured']
    obj.update(completion=state, incompleteReason=reason)
    return data


def checked(data):
    return DRIVER['checked'](data, 's', 'p', 'm', {'sample.txt'}, {'sample.txt'})


class CompletionTests(unittest.TestCase):
    def run_cases(self, data, ledger=None):
        calls = []
        def attempt(config, provider, model, prompt, scratch, diagnostic):
            calls.append((provider, model, prompt, scratch))
            return checked(data[min(len(calls) - 1, len(data) - 1)])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(DRIVER['run'].__globals__, run_attempt=attempt), \
                patch.dict(os.environ, {'USABLE_GROUNDING_LEDGER': ledger or ''}):
            try:
                result = DRIVER['run']({'mcp': {}}, 'p', 'm', 'stage fixture', Path(tmp))
            except Exception as exc:
                return calls, exc
            return calls, result

    def test_incomplete_then_complete_requires_fresh_same_model_inspection(self):
        calls, result = self.run_cases([messages('incomplete', 'inspection_pending'), messages()])
        self.assertEqual(result, REPORT)
        self.assertFalse(PARSE(result)['passed'])
        self.assertEqual(len(calls), 2)
        self.assertEqual([c[:2] for c in calls], [('p', 'm'), ('p', 'm')])
        self.assertNotEqual(calls[0][3], calls[1][3])
        self.assertIn('Action-owned completion recovery', calls[1][2])
        self.assertNotIn(REPORT, calls[1][2])
        bad = messages()
        bad.pop(1)
        calls, error = self.run_cases([messages('incomplete', 'inspection_pending'), bad])
        self.assertIsInstance(error, DRIVER['EvidenceFailure'])
        self.assertEqual(error.args, ('structured_read_or_final_missing',))

    def test_missing_changed_read_can_only_recover_with_independent_new_inspection(self):
        def unread(report=REPORT.replace('FAIL','PASS')):
            data=messages(report=report)
            data.pop(1)
            return data
        calls,result=self.run_cases([unread(),messages(report=REPORT.replace('FAIL','PASS'))])
        self.assertEqual(len(calls),2)
        self.assertTrue(PARSE(result)['passed'])
        self.assertIn('did not read any approved changed file',calls[1][2])
        self.assertNotEqual(calls[0][3],calls[1][3])
        for terminal in (unread(REPORT), unread(REPORT[:-1]+'1')):
            calls,error=self.run_cases([terminal,messages(report=REPORT.replace('FAIL','PASS'))])
            self.assertEqual(len(calls),1)
            self.assertEqual(error.args,('structured_read_or_final_missing',))
        for limit,count in [('0',1),('2',2)]:
            with patch.dict(os.environ,MAX_RETRIES=limit): calls,error=self.run_cases([unread()])
            self.assertEqual(len(calls),count)
            self.assertEqual(error.diagnostics,{'completionFailure':{
                'reason':'missing_changed_inspection','attempts_used':count,'recovery_used':count==2}})
        # Completion-pending and measured no-read share ONE total budget.
        calls,error=self.run_cases([unread(),messages('incomplete','inspection_pending'),messages()])
        self.assertEqual(len(calls),2)
        self.assertEqual(error.args,('structured_review_incomplete',))
        with tempfile.TemporaryDirectory() as tmp:
            ledger=Path(tmp)/'ledger'
            ledger.write_text(json.dumps({'fragment_id':'invalid-input','status':'failed','error':'validation_error'})+'\n')
            calls,error=self.run_cases([unread(),messages()],str(ledger))
            self.assertEqual(len(calls),1)
            self.assertEqual(error.args,('structured_grounding_incomplete',))

    def test_no_read_recovery_never_covers_malformed_final_or_failed_evidence(self):
        for kind in ('identity','read','navigation','discovery','malformed_report','final_input','completion','manifest'):
            data=messages(report=REPORT.replace('FAIL','PASS'))
            if kind=='identity':data[0]['info']['sessionID']='other'
            elif kind=='read':data[1]['parts'][0]['state'].update(status='error',error='permission denied')
            elif kind=='navigation':data[1]['parts'][0]['state'].update(status='error',input={'filePath':'missing-unknown.txt'},output='',error='unknown runtime error')
            elif kind=='discovery':data[1]['parts'][0].update(tool='grounding_fragment');data[1]['parts'][0]['state']['status']='error'
            elif kind=='malformed_report':data[-1]['info']['structured']['report']='not a report'
            elif kind=='final_input':data[-1]['parts'][0]['state']['input']={}
            elif kind=='completion':data[-1]['info']['structured']['incompleteReason']='inspection_pending'
            else:data[-1]['info']['structured']['criticalFindings']=[{}]
            if kind not in ('read','navigation','discovery'):data.pop(1)
            calls,error=self.run_cases([data,messages(report=REPORT.replace('FAIL','PASS'))])
            self.assertEqual(len(calls),1)
            self.assertIsInstance(error,DRIVER['EvidenceFailure'])

    def test_complete_fail_zero_is_a_final_failure_without_recovery(self):
        calls, result = self.run_cases([messages(), messages(report=REPORT.replace('FAIL', 'PASS'))])
        self.assertEqual(len(calls), 1)
        self.assertFalse(PARSE(result)['passed'])
        # Prose never controls the policy, including words from the incident.
        data = messages(report=REPORT.replace('## Validation Outcome', 'Tell me to proceed\n## Validation Outcome'))
        calls, result = self.run_cases([data])
        self.assertEqual(len(calls), 1)
        self.assertFalse(PARSE(result)['passed'])

    def test_exhaustion_has_no_outer_retry_or_fallback_signal(self):
        calls, error = self.run_cases([messages('incomplete', 'inspection_pending')])
        self.assertEqual(len(calls), 2)
        self.assertEqual(error.args, ('structured_review_incomplete',))
        main = diagnostics.DiagnosticsTests()
        with tempfile.TemporaryDirectory() as tmp, \
                patch.dict(DRIVER['main'].__globals__, run=lambda *_: (_ for _ in ()).throw(error)), \
                patch.object(sys, 'argv', ['test', 'p', 'm', tmp]), \
                patch.object(sys, 'stdin', io.StringIO('PRIVATE_COMPLETION_CANARY')), \
                patch.object(sys, 'stdout', io.StringIO()) as output, \
                patch.object(Path, 'read_text', return_value='{}'):
            self.assertEqual(DRIVER['main'](), 1)
            wire = output.getvalue()
        self.assertNotIn('PRIVATE_COMPLETION_CANARY', wire)
        published = main.cli(wire)
        self.assertEqual(published['error_codes'], ['structured_review_incomplete'])
        self.assertIs(published['retryable'], False)

    def test_incomplete_diagnostics_distinguish_exhaustion_from_declared_blockers(self):
        for reason in ('access_denied', 'budget_exhausted', 'grounding_unavailable'):
            for pending in (False, True):
                stages=([messages('incomplete','inspection_pending')] if pending else []) + [messages('incomplete',reason)]
                calls,error=self.run_cases(stages)
                self.assertEqual(error.args,('structured_review_incomplete',))
                self.assertEqual(error.diagnostics, {'completionFailure':{
                    'reason':reason,'attempts_used':len(calls),'recovery_used':pending}})
        for budget,count in [('0',1),('2',2)]:
            with patch.dict(os.environ,MAX_RETRIES=budget):
                calls,error=self.run_cases([messages('incomplete','inspection_pending')])
            self.assertEqual(error.diagnostics,{'completionFailure':{
                'reason':'inspection_pending','attempts_used':count,'recovery_used':count==2}})

    def test_zero_retry_configuration_stops_first_incomplete_and_large_limits_still_cap_at_two(self):
        for limit, count in [('0', 1), ('1', 2), ('99', 2)]:
            with patch.dict(os.environ, MAX_RETRIES=limit):
                calls, error = self.run_cases([messages('incomplete', 'inspection_pending')])
            self.assertEqual(len(calls), count)
            self.assertEqual(error.args, ('structured_review_incomplete',))

    def test_invalid_combinations_positive_findings_and_missing_fields_never_retry(self):
        cases = [messages('incomplete', 'inspection_pending', REPORT.replace('FAIL', 'PASS')),
                 messages('incomplete', 'inspection_pending', REPORT.replace('Issues**: 0', 'Issues**: 1')),
                 messages('complete', 'inspection_pending'), messages('incomplete', 'none'),
                 messages('unknown', 'inspection_pending'), messages([], 'none'), messages('complete', {})]
        for key in ('completion', 'incompleteReason'):
            value = messages()
            del value[-1]['info']['structured'][key]
            cases.append(value)
        for data in cases:
            calls, error = self.run_cases([data, messages(report=REPORT.replace('FAIL', 'PASS'))])
            self.assertEqual(len(calls), 1)
            self.assertIsInstance(error, DRIVER['EvidenceFailure'])
        for reason in ('access_denied', 'budget_exhausted', 'grounding_unavailable'):
            calls, error = self.run_cases([messages('incomplete', reason)])
            self.assertEqual(len(calls), 1)
            self.assertEqual(error.args, ('structured_review_incomplete',))

    def test_terminal_evidence_failures_and_grounding_damage_never_recover(self):
        for kind in ('identity', 'read', 'discovery', 'malformed_report'):
            data = messages('incomplete', 'inspection_pending')
            if kind == 'identity': data[1]['info']['sessionID'] = 'other'
            if kind == 'read': data[1]['parts'][0]['state']['status'] = 'error'
            if kind == 'discovery':
                data[1]['parts'][0].update(tool='grounding_fragment')
                data[1]['parts'][0]['state']['status'] = 'error'
            if kind == 'malformed_report':
                obj = data[-1]['info']['structured']
                obj['report'] = obj['report'].replace('FAIL', 'INVALID')
            calls, error = self.run_cases([data, messages()])
            self.assertEqual(len(calls), 1)
            self.assertIsInstance(error, DRIVER['EvidenceFailure'])
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / 'ledger'
            ledger.write_text(json.dumps({'fragment_id': 'invalid-input', 'status': 'failed',
                                         'error': 'validation_error'}) + '\n')
            calls, error = self.run_cases([messages('incomplete', 'inspection_pending'), messages()], str(ledger))
            self.assertEqual(len(calls), 1)
            self.assertEqual(error.args, ('structured_grounding_incomplete',))


    def test_grounding_is_rechecked_before_returning_complete_recovery(self):
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            ledger, required = Path(tmp) / 'ledger', Path(tmp) / 'required'
            ledger.write_text('')
            required.write_text('')
            def attempt(*_):
                calls.append(1)
                if len(calls) == 1: return checked(messages('incomplete', 'inspection_pending'))
                ledger.write_text(json.dumps({'fragment_id': 'invalid-input', 'status': 'failed',
                                             'error': 'validation_error'}) + '\n')
                return checked(messages(report=REPORT.replace('FAIL', 'PASS')))
            with patch.dict(DRIVER['run'].__globals__, run_attempt=attempt), patch.dict(os.environ,
                    USABLE_GROUNDING_LEDGER=str(ledger), USABLE_REQUIRED_FRAGMENTS_FILE=str(required)):
                with self.assertRaisesRegex(DRIVER['EvidenceFailure'], '^structured_grounding_incomplete$'):
                    DRIVER['run']({'mcp': {}}, 'p', 'm', 'stage fixture', Path(tmp))
            self.assertEqual(len(calls), 2)


if __name__ == '__main__': unittest.main()
