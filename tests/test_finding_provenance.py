"""Changed-line provenance is required, never a verdict or proof of causality."""
import copy
import unittest
from test_structured_report import DRIVER, REPORT, fixture

FINDING = {'path':'legacy.ts','line':3,'triggerPath':'invoice.ts','triggerLine':10,
           'causalPath':'Changed caller forwards unauthenticated input into the old unsafe writer'}

class ProvenanceTests(unittest.TestCase):
    def check(self, findings, count=1, changes=None, observed=None):
        return DRIVER['check_findings'](findings,count, changes or {'invoice.ts':[(10,12)]},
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
        self.assertEqual(DRIVER['changed_ranges'](diff),{'legacy.ts':[(8,9)]})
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
        self.assertEqual(DRIVER['changed_ranges'](diff),{'new.ts':[(1,1)]})

    def test_added_header_lookalike_cannot_reassign_later_hunks(self):
        diff = "diff --git a/real.ts b/real.ts\n--- a/real.ts\n+++ b/real.ts\n@@ -0,0 +1 @@\n+++ b/forged.ts\n@@ -9,0 +11 @@\n+new\n"
        self.assertEqual(DRIVER['changed_ranges'](diff), {'real.ts':[(1,1),(11,11)]})

    def test_native_invoice_addition_does_not_change_legacy_scope(self):
        changes=DRIVER['changed_ranges']('''diff --git a/legacy.ts b/legacy.ts
--- a/legacy.ts
+++ b/legacy.ts
@@ -9,0 +10,3 @@
+register invoice with native encryption
+write native invoice
+handle invoice
''')
        self.assertNotIn(3, [n for a,b in changes['legacy.ts'] for n in range(a,b+1)])
        with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_trigger_unchanged'):
            self.check([dict(FINDING,triggerPath='legacy.ts',triggerLine=3)],changes=changes)

    def test_report_cannot_cite_different_locations_from_manifest(self):
        with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_report_mismatch'):
            DRIVER['check_findings']([FINDING],1,{'invoice.ts':[(10,12)]},
                {'legacy.ts':{3},'invoice.ts':{10}}, {'legacy.ts','invoice.ts'},
                'legacy.ts:3 omits the claimed changed trigger')

    def test_verified_critical_and_complete_fail_zero_remain_failures(self):
        for count in (0,1):
            data=fixture(REPORT[:-1]+str(count))
            result=DRIVER['checked'](data,'s','p','m',{'sample.txt'},{'sample.txt'},changes={'sample.txt':[(1,1)]})
            self.assertIn('**Status**: FAIL',result)
        data=fixture(REPORT[:-1]+'1')
        data[-1]['info']['structured']['criticalFindings']=[]
        with self.assertRaisesRegex(DRIVER['EvidenceFailure'],'structured_finding_count'):
            DRIVER['checked'](data,'s','p','m',{'sample.txt'},{'sample.txt'})

if __name__=='__main__': unittest.main()
