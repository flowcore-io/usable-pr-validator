"""Action-owned UUID contract, privacy and failed-ledger regressions."""
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT / 'scripts/fragment-tool.py'))
LEDGER = runpy.run_path(str(ROOT / 'scripts/check-grounding-ledger.py'))
UUID = 'a03af556-b85c-4073-8383-08ea7b2b3b8d'
CANARY = 'PRIVATE_INVALID_ARGUMENT_CANARY'


class FragmentSchemaTests(unittest.TestCase):
    def test_advertised_contract_matches_reader_and_valid_args_are_unchanged(self):
        schema = TOOL['TOOL']['inputSchema']
        self.assertEqual(schema['required'], ['uuid'])
        self.assertIs(schema['additionalProperties'], False)
        prop = schema['properties']['uuid']
        self.assertEqual(prop['minLength'], 36)
        self.assertEqual(prop['maxLength'], 36)
        for value in (UUID, UUID.upper(), UUID.replace('4073', '8073')):
            self.assertRegex(value, prop['pattern'])
            with patch.object(TOOL['subprocess'], 'run') as call:
                call.return_value.returncode = 0
                call.return_value.stdout = 'fixture full fragment'
                result = TOOL['respond']('tools/call', {'name': 'fragment', 'arguments': {'uuid': value}})
                self.assertFalse(result['isError'])
                self.assertEqual(call.call_args.args[0][-1], value)
        for value in ('', CANARY, UUID + '\n', UUID.replace('4073', '0073')):
            self.assertFalse(len(value) == 36 and re.search(prop['pattern'], value))

    def test_all_invalid_shapes_mark_failed_ledger_without_exposing_args(self):
        cases = [({}, 'missing_uuid'), (None, 'nonobject'), ([], 'nonobject'),
                 ({CANARY: CANARY}, 'missing_uuid'), ({'uuid': UUID, CANARY: CANARY}, 'extra_fields'),
                 ({'uuid': None}, 'nonstring_uuid'), ({'uuid': 12}, 'nonstring_uuid'),
                 ({'uuid': CANARY}, 'invalid_uuid'), ({'uuid': UUID + '\n'}, 'invalid_uuid'),
                 ({'uuid': ''}, 'invalid_uuid'), ({'uuid': UUID.replace('4073', '0073')}, 'invalid_uuid')]
        for args, reason in cases:
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as tmp:
                ledger, required = Path(tmp) / 'ledger', Path(tmp) / 'required'
                required.write_text(UUID + '\n')
                # Successful prefetch and later success cannot erase the failed call.
                success = json.dumps({'fragment_id': UUID, 'status': 'success'}) + '\n'
                ledger.write_text(success)
                request = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                           'params': {'name': 'fragment', 'arguments': args}}
                result = subprocess.run([sys.executable, '-I', str(ROOT / 'scripts/fragment-tool.py')],
                    input=json.dumps(request) + '\n', text=True, capture_output=True, check=True,
                    env={'USABLE_GROUNDING_LEDGER': str(ledger)})
                wire = json.loads(result.stdout)['result']
                self.assertTrue(wire['isError'])
                self.assertIn('(' + reason + ')', wire['content'][0]['text'])
                self.assertNotIn(CANARY, result.stdout + result.stderr + ledger.read_text())
                with ledger.open('a') as handle: handle.write(success)
                evaluation = LEDGER['evaluate'](required, ledger)
                self.assertEqual(evaluation['status'], 'incomplete')
                self.assertEqual(evaluation['missing_required'], [])
                self.assertEqual(evaluation['failed_attempts'], ['invalid-input'])
                diagnostics = subprocess.run([sys.executable, '-I', str(ROOT / 'scripts/check-grounding-ledger.py'),
                    '--required', str(required), '--ledger', str(ledger), '--diagnostics'],
                    capture_output=True, text=True)
                self.assertEqual(diagnostics.returncode, 1)
                public = json.loads(diagnostics.stdout)
                self.assertEqual(public['input_shapes'], [reason])
                self.assertNotIn(CANARY, diagnostics.stdout)
                self.assertNotIn(UUID, diagnostics.stdout)


    def test_diagnostic_rejects_unrecognized_shape_without_leaking_record_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger, required = Path(tmp) / 'ledger', Path(tmp) / 'required'
            required.write_text('')
            for value in (CANARY, None, {'private': CANARY}, ['invalid_uuid']):
                ledger.write_text(json.dumps({'fragment_id': 'invalid-input', 'status': 'failed',
                    'error': 'validation_error', 'input_shape': value}) + '\n')
                result = subprocess.run([sys.executable, '-I', str(ROOT / 'scripts/check-grounding-ledger.py'),
                    '--required', str(required), '--ledger', str(ledger), '--diagnostics'],
                    capture_output=True, text=True)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(json.loads(result.stdout)['input_shapes'], ['unknown'])
                self.assertNotIn(CANARY, result.stdout + result.stderr)

    def test_required_reference_is_bound_to_verified_prefetch_and_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            required, ledger = Path(tmp)/'required', Path(tmp)/'ledger'
            required.write_text(UUID+'\n')
            ledger.write_text(json.dumps({'fragment_id':UUID,'status':'success'})+'\n')
            with patch.dict(__import__('os').environ, USABLE_REQUIRED_FRAGMENTS_FILE=str(required),
                            USABLE_GROUNDING_LEDGER=str(ledger)):
                adapter = runpy.run_path(str(ROOT/'scripts/fragment-tool.py'))
            schema = adapter['TOOL']['inputSchema']
            self.assertEqual(schema['properties']['reference']['enum'], ['required_1'])
            for args in ({'reference':'required_1'}, {'uuid':UUID}):
                with patch.object(adapter['subprocess'], 'run') as call:
                    call.return_value.returncode=0; call.return_value.stdout='full source fixture'
                    self.assertFalse(adapter['respond']('tools/call',{'name':'fragment','arguments':args})['isError'])
                    self.assertEqual(call.call_args.args[0][-1], UUID)
            for args in ({'reference':'required_2'}, {'reference':CANARY}, {'reference':1},
                         {'reference':'required_1','uuid':UUID}):
                with patch.object(adapter['subprocess'], 'run') as call:
                    call.return_value.returncode=1; call.return_value.stdout=''
                    self.assertTrue(adapter['respond']('tools/call',{'name':'fragment','arguments':args})['isError'])
                    self.assertEqual(call.call_args.args[0][-1], '')
            ledger.write_text(json.dumps({'fragment_id':'invalid-input','status':'failed'})+'\n')
            with patch.dict(__import__('os').environ, USABLE_REQUIRED_FRAGMENTS_FILE=str(required),
                            USABLE_GROUNDING_LEDGER=str(ledger)):
                with self.assertRaisesRegex(ValueError,'verified prefetch'):
                    runpy.run_path(str(ROOT/'scripts/fragment-tool.py'))

    def test_missing_arguments_uses_same_failed_ledger_path(self):
        with patch.object(TOOL['subprocess'], 'run') as call:
            call.return_value.returncode = 1
            call.return_value.stdout = ''
            result = TOOL['respond']('tools/call', {'name': 'fragment'})
            self.assertTrue(result['isError'])
            self.assertEqual(call.call_args.args[0][-1], '')
            self.assertIn('missing_uuid', result['content'][0]['text'])


    def test_generated_grounding_instruction_uses_only_the_available_transport(self):
        source = (ROOT / 'scripts/validate.sh').read_text()
        function = source[source.index('grounding_read_instruction() {'):source.index('prepare_prompt() {')]
        for provider, structured in [('opencode', 'true'), ('opencode', 'false'), ('gemini', 'true')]:
            env = dict(PROVIDER=provider, OPENCODE_STRUCTURED_REPORT=structured, SCRIPT_DIR='/action')
            result = subprocess.run(['bash', '-c', function + '\ngrounding_read_instruction'],
                                    env=env, capture_output=True, text=True, check=True)
            if provider == 'opencode' and structured == 'true':
                self.assertIn('grounding_fragment', result.stdout)
                self.assertIn('{"uuid":"FRAGMENT_UUID"}', result.stdout)
                self.assertNotIn('python3', result.stdout)
                self.assertNotIn('read-usable-fragment.py', result.stdout)
            else:
                self.assertIn('python3 /action/scripts/read-usable-fragment.py FRAGMENT_UUID', result.stdout)
                self.assertNotIn('grounding_fragment', result.stdout)
        assembled = source[source.index('## Action-Owned Usable Grounding'):source.index('$(cat "$REQUIRED_GROUNDING_FILE")')]
        self.assertIn('$(grounding_read_instruction)', assembled)
        self.assertNotIn('python3', assembled)


    def test_loopback_uses_pinned_native_binary_without_postinstall(self):
        source = (ROOT / '.github/workflows/test.yml').read_text()
        section = source[source.index('      - name: Install pinned client for credential-free loopback'):source.index('      - name: Test Composite Action Dependencies')]
        self.assertIn('--ignore-scripts', section)
        self.assertIn('opencode-linux-x64-baseline@1.18.17', section)
        self.assertIn('node_modules/opencode-linux-x64-baseline/bin:$PATH', section)
        self.assertNotIn('node_modules/.bin:$PATH', section)
        self.assertIn('python3 tests/structured_loopback.py', section)
        self.assertNotIn('secrets.', section)


if __name__ == '__main__': unittest.main()
