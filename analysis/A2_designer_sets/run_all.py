import glob, subprocess, sys, concurrent.futures as cf
D = "C:/Users/Opera/Downloads/Designer STL/"
names = ["1 KOCAN*.stl", "50.stl", "51.stl", "91.stl", "TAKIM 6.stl", "TAKIM 6 R.stl"]
files = [f for n in names for f in glob.glob(D + n)]
out = "analysis/A2_designer_sets/measure"
def run(f):
    r = subprocess.run([sys.executable, "tools/measure_stl.py", f, out], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return f, r.returncode, r.stdout[-1500:], r.stderr[-1500:]
with cf.ThreadPoolExecutor(3) as ex:
    for f, rc, o, e in ex.map(run, files):
        print("=====", f, rc); print(o); print(e)
