"""Changed-line provenance is required, never a verdict or proof of causality."""
import copy
import unittest
from test_structured_report import DRIVER, REPORT, fixture

FINDING = {'path':'legacy.ts','line':3,'triggerPath':'invoice.ts','triggerLine':10,'triggerKind':'added_modified',
           'causalPath':'Changed caller forwards unauthenticated input into the old unsafe writer'}

class ProvenanceTests(unittest.TestCase):
    def test_advertised_schema_couples_exact_path_line_and_kind(self):
        original = copy.deepcopy(DRIVER['FORMAT'])
        schema = DRIVER['finding_format']({'invoice.ts': [(10,12,'added_modified')],
            'legacy.ts': [(3,3,'deletion_boundary')], 'private.ts': [(1,9,'added_modified')]},
            {'invoice.ts','legacy.ts'})['schema']
        choices = schema['properties']['criticalFindings']['items']['anyOf']
        self.assertEqual(len(choices), 2)
        def advertised(path,line,kind):
            return any(path in c['properties']['triggerPath']['enum'] and
                type(line) is int and c['properties']['triggerLine']['minimum'] <= line <= c['properties']['triggerLine']['maximum'] and
                kind in c['properties']['triggerKind']['enum'] for c in choices)
        self.assertTrue(advertised('invoice.ts',10,'added_modified'))
        self.assertTrue(advertised('legacy.ts',3,'deletion_boundary'))
        for args in [('legacy.ts',3,'added_modified'),('invoice.ts',3,'added_modified'),
                     ('invoice.ts',15,'added_modified'),('private.ts',1,'added_modified')]:
            self.assertFalse(advertised(*args))
        self.assertEqual(DRIVER['FORMAT'],original)
        self.assertEqual(DRIVER['finding_format']({},set())['schema']['properties']['criticalFindings']['maxItems'],0)

    def test_schema_generation_never_drops_findings_or_bypasses_independent_gate(self):
        DRIVER['finding_format']({'invoice.ts':[(10,12,'added_modified')]},{'invoice.ts'})
        # Even a caller ignoring the advertised schema still fails independently.
        invalid = dict(FINDING, triggerPath='legacy.ts', triggerLine=3)
        for findings in [[invalid], [FINDING, invalid], [invalid, FINDING]]:
            with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_trigger_unchanged'):
                self.check(findings,len(findings))
        self.check([FINDING])

    def check(self, findings, count=1, changes=None, observed=None):
        return DRIVER['check_findings'](findings,count, changes or {'invoice.ts':[(10,12,'added_modified')]},
            observed or {'legacy.ts':{3},'invoice.ts':{10,11,12,15}}, {'legacy.ts','invoice.ts'})

    def test_unchanged_legacy_alone_cannot_be_introduced_critical(self):
        finding = dict(FINDING,triggerPath='legacy.ts',triggerLine=3)
        with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_trigger_unchanged'):
            self.check([finding])
        # A real changed caller exposing an inspected old flaw still blocks.
        self.check([FINDING])

    def test_touched_file_unchanged_line_is_not_a_trigger(self):
        with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_trigger_unchanged'):
            self.check([dict(FINDING,triggerLine=15)])

    def test_missing_cause_uninspected_location_and_count_fail_closed(self):
        for findings,count,code in [([],1,'count'),([FINDING],0,'count'),
            ([dict(FINDING,causalPath=' ')],1,'cause_missing'),
            ([dict(FINDING,line=4)],1,'uninspected'),
            ([dict(FINDING,triggerLine=True)],1,'location')]:
            with self.subTest(code=code), self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_'+code):
                self.check(findings,count)
        self.check([],0)

    def test_actual_zero_context_diff_ranges_handle_offsets_and_deletions(self):
        diff='''diff --git a/legacy.ts b/legacy.ts
--- a/legacy.ts
+++ b/legacy.ts
@@ -3,2 +3,0 @@
-old
-old
@@ -10 +8,2 @@
-old
+new
+new
\\ No newline at end of file
'''
        self.assertEqual(DRIVER['changed_ranges'](diff),{'legacy.ts':[(3,3,'deletion_boundary'),(8,9,'added_modified')]})
        # --no-renames deliberately represents a rename as delete + add; only new path is eligible.
        diff='''diff --git a/old.ts b/old.ts
--- a/old.ts
+++ /dev/null
@@ -1 +0,0 @@
-old
diff --git a/new.ts b/new.ts
--- /dev/null
+++ b/new.ts
@@ -0,0 +1 @@
+new
'''
        self.assertEqual(DRIVER['changed_ranges'](diff),{'new.ts':[(1,1,'added_modified')]})

    def test_added_header_lookalike_cannot_reassign_later_hunks(self):
        diff = "diff --git a/real.ts b/real.ts\n--- a/real.ts\n+++ b/real.ts\n@@ -0,0 +1 @@\n+++ b/forged.ts\n@@ -9,0 +11 @@\n+new\n"
        self.assertEqual(DRIVER['changed_ranges'](diff), {'real.ts':[(1,1,'added_modified'),(11,11,'added_modified')]})

    def test_native_invoice_addition_does_not_change_legacy_scope(self):
        changes=DRIVER['changed_ranges']('''diff --git a/legacy.ts b/legacy.ts
--- a/legacy.ts
+++ b/legacy.ts
@@ -9,0 +10,3 @@
+register invoice with native encryption
+write native invoice
+handle invoice
''')
        self.assertNotIn(3, [n for a,b,kind in changes['legacy.ts'] for n in range(a,b+1)])
        with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_trigger_unchanged'):
            self.check([dict(FINDING,triggerPath='legacy.ts',triggerLine=3)],changes=changes)

    def test_report_cannot_cite_different_locations_from_manifest(self):
        with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_report_mismatch'):
            DRIVER['check_findings']([FINDING],1,{'invoice.ts':[(10,12,'added_modified')]},
                {'legacy.ts':{3},'invoice.ts':{10}}, {'legacy.ts','invoice.ts'},
                'legacy.ts:3 omits the claimed changed trigger')

    def test_citation_tokens_reject_numeric_prefix_and_path_suffix(self):
        findings=[dict(FINDING, path='invoice.ts',line=10)]
        for report in ('invoice.ts:100','invoice.ts:101','prefix/invoice.ts:10',
                       'otherinvoice.ts:10','invoice.ts:10suffix'):
            with self.subTest(report=report), self.assertRaisesRegex(
                    DRIVER['EvidenceFailure'],'structured_finding_report_mismatch'):
                DRIVER['check_findings'](findings,1,{'invoice.ts':[(10,12,'added_modified')]},
                    {'invoice.ts':{10}}, {'invoice.ts'},report)
        for report in ('`invoice.ts:10`','invoice.ts:10-12','(invoice.ts:10)'):
            DRIVER['check_findings'](findings,1,{'invoice.ts':[(10,12,'added_modified')]},
                {'invoice.ts':{10}}, {'invoice.ts'},report)
        bracket='apps/[id]/a.ts'
        escaped=dict(FINDING,path=bracket,line=1,triggerPath=bracket,triggerLine=1)
        DRIVER['check_findings']([escaped],1,{bracket:[(1,1,'added_modified')]},
            {bracket:{1}}, {bracket},'`apps/[id]/a.ts:1`')
        with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_report_mismatch'):
            DRIVER['check_findings']([escaped],1,{bracket:[(1,1,'added_modified')]},
                {bracket:{1}}, {bracket},'apps/id/a.ts:1')
        one=dict(FINDING,path='invoice.ts',line=1,triggerLine=1)
        for report in ('invoice.ts:10','invoice.ts:100'):
            with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_report_mismatch'):
                DRIVER['check_findings']([one],1,{'invoice.ts':[(1,1,'added_modified')]},
                    {'invoice.ts':{1}}, {'invoice.ts'},report)

    def test_deleting_authorization_guard_is_a_valid_blocking_change(self):
        for start in (0,1):
            changes=DRIVER['changed_ranges'](f'diff --git a/sample.txt b/sample.txt\n--- a/sample.txt\n+++ b/sample.txt\n@@ -1 +{start},0 @@\n-authorize();\n')
            data=fixture(REPORT[:-1]+'1')
            finding=data[-1]['info']['structured']['criticalFindings'][0]
            finding.update(triggerKind='deletion_boundary',causalPath='Deleted authorization leaves current handler unguarded')
            result=DRIVER['checked'](data,'s','p','m',{'sample.txt'},{'sample.txt'},changes=changes)
            self.assertIn('**Critical Issues**: 1',result)
            # A verified deletion boundary must not masquerade as an added line.
            finding['triggerKind']='added_modified'
            with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_trigger_unchanged'):
                DRIVER['checked'](data,'s','p','m',{'sample.txt'},{'sample.txt'},changes=changes)

    def test_whole_deleted_file_and_arbitrary_adjacent_line_are_not_invented(self):
        diff='diff --git a/legacy.ts b/legacy.ts\n--- a/legacy.ts\n+++ /dev/null\n@@ -1 +0,0 @@\n-old\n'
        self.assertEqual(DRIVER['changed_ranges'](diff),{})
        with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_location'):
            DRIVER['check_findings']([FINDING],1,{}, {}, {'invoice.ts'})
        with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_trigger_unchanged'):
            self.check([dict(FINDING,triggerLine=11,triggerKind='deletion_boundary')],
                changes={'invoice.ts':[(10,10,'deletion_boundary')]})

    def test_verified_critical_and_complete_fail_zero_remain_failures(self):
        for count in (0,1):
            data=fixture(REPORT[:-1]+str(count))
            result=DRIVER['checked'](data,'s','p','m',{'sample.txt'},{'sample.txt'},changes={'sample.txt':[(1,1,'added_modified')]})
            self.assertIn('**Status**: FAIL',result)
        data=fixture(REPORT[:-1]+'1')
        data[-1]['info']['structured']['criticalFindings']=[]
        with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_count'):
            DRIVER['checked'](data,'s','p','m',{'sample.txt'},{'sample.txt'})

if __name__=='__main__': unittest.main()
