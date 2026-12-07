import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))
import test_core, test_pipeline, test_comments, test_queue, test_integration, test_verify
f = 0
for m in (test_core, test_pipeline, test_comments, test_queue, test_integration, test_verify):
    for n in [x for x in dir(m) if x.startswith('test_')]:
        try: getattr(m, n)(); print('PASS', n)
        except Exception as e: f += 1; print('FAIL', n, repr(e))
sys.exit(f)
