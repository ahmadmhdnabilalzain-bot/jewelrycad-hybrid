"""Per-function RSS (start, peak, end) of job.step_finish on a job's work meshes (#312).

    uv run python analysis/finish_job/memprof.py <engine_dir> <job_dir> <spec_key> <out.json>

<engine_dir> picks the code (the repo's engine/ or a copy of an older one); the rest are run_step.py's arguments.
A 50 ms sampler thread reads VmRSS; each wrapped function prints its own peak, indented by call depth."""
import sys, threading, time, functools, json
sys.path.insert(0, sys.argv.pop(1))
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))

def rss():
    for l in open('/proc/self/status'):
        if l.startswith('VmRSS'):
            return int(l.split()[1]) / 2**20
peak = [0.0]
def sampler():
    while True:
        peak[0] = max(peak[0], rss()); time.sleep(0.05)
threading.Thread(target=sampler, daemon=True).start()
import finish, job, castability
depth = [0]
def wrap(mod, name):
    f = getattr(mod, name)
    @functools.wraps(f)
    def g(*a, **k):
        r0 = rss(); outer = peak[0]; peak[0] = r0; t = time.time(); depth[0] += 1
        try:
            return f(*a, **k)
        finally:
            depth[0] -= 1
            p = peak[0]
            print(f"{'  '*depth[0]}{mod.__name__}.{name}: start {r0:.2f} peak {p:.2f} end {rss():.2f} GB  {time.time()-t:.0f}s", flush=True)
            peak[0] = max(outer, p)
    setattr(mod, name, g)
for n in ['apply', 'refine_local', 'subdivide_to', 'protect_mask', 'wall_thickness', 'polish', 'guidance_normals', 'bilateral',
          'sharpen', 'unsharp', 'feature_faces', 'regularise', 'restore_volume', 'exact_mirror', 'castability', 'vertex_update']:
    wrap(finish, n)
for n in ['on_skin', 'bore_radius', '_manifold']:
    wrap(job, n)
import run_step
run_step.main(*sys.argv[1:])
print('PEAK', peak[0])
