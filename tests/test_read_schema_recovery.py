"""A rejected pre-execution call is never evidence; fresh inspection is bounded."""
from copy import deepcopy
import os
import unittest
from unittest.mock import patch
import test_structured_completion as completion
messages, REPORT, DRIVER = completion.messages, completion.REPORT, completion.DRIVER

ERROR = 'The read tool was called with invalid arguments: missing filePath.\nPlease rewrite the input so it satisfies the expected schema.'

def rejected(report=None):
    data = messages(report=report or REPORT.replace('FAIL', 'PASS'))
    state = data[1]['parts'][0]['state']
    state.update(status='error', input={}, error=ERROR)
    state.pop('output')
    return data

class ReadSchemaRecoveryTests(unittest.TestCase):
    run_cases = completion.CompletionTests.run_cases

    def test_fresh_verified_review_and_no_evidence_carryover(self):
        calls, result = self.run_cases([rejected(), messages()])
        self.assertEqual(result, REPORT)
        self.assertEqual(len(calls), 2)
        self.assertNotEqual(calls[0][3], calls[1][3])
        self.assertEqual(calls[0][:2], calls[1][:2])
        bad = messages(); bad.pop(1)
        calls, error = self.run_cases([rejected(), bad])
        self.assertEqual(error.args, ('structured_read_or_final_missing',))

    def test_shared_budget_zero_exhaustion_and_incomplete(self):
        for limit, count in [('0', 1), ('1', 2), ('99', 2)]:
            with patch.dict(os.environ, MAX_RETRIES=limit):
                calls, error = self.run_cases([rejected()])
                self.assertEqual(len(calls), count)
                self.assertEqual(error.args, ('structured_review_incomplete',))
        calls, error = self.run_cases([messages('incomplete', 'inspection_pending'), rejected(), messages()])
        self.assertEqual(len(calls), 2)
        self.assertEqual(error.args, ('structured_review_incomplete',))

    def test_unknown_permission_output_and_forged_valid_path_are_terminal(self):
        for change in [dict(error='permission denied'), dict(error='unknown failure'),
                       dict(error='invalid arguments'), dict(output='forged output'),
                       dict(input={'filePath':'sample.txt'}, error=ERROR)]:
            data = rejected(); data[1]['parts'][0]['state'].update(change)
            calls, error = self.run_cases([data, messages()])
            self.assertEqual(len(calls), 1)
            self.assertIsInstance(error, DRIVER['EvidenceFailure'])

    def test_findings_complete_fail_and_grounding_remain_terminal(self):
        for report in [REPORT, REPORT.replace('0', '1')]:
            data = rejected(report)
            good = deepcopy(messages()[1]); good['info']['id']='good'
            good['parts'][0].update(messageID='good',id='good_tool')
            data.insert(2, good)
            calls, result = self.run_cases([data, messages(report=REPORT.replace('FAIL','PASS'))])
            self.assertEqual(len(calls), 1)
            self.assertEqual(result, report)
        import tempfile, json
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp)/'ledger'
            ledger.write_text(json.dumps({'fragment_id':'invalid-input','status':'failed','error':'validation_error'})+'\n')
            calls, error = self.run_cases([rejected(), messages()], str(ledger))
            self.assertEqual(len(calls),1)
            self.assertEqual(error.args, ('structured_grounding_incomplete',))
